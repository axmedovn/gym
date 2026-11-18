import asyncio
import hashlib
import hmac
import os
import time
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Request, Depends, BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.config import settings
from app.core.security import get_current_user_id
from app.core.time import ensure_utc, iso_utc, today_local
from app.models.log import AccessLog, EventType, Direction
from app.models.member import Member, MemberStatus
from app.models.subscription import Subscription
from app.models.tariff import Tariff
from app.services.telegram_service import telegram_service
from app.services.hardware_sync_service import hardware_sync_service
from app.api.v1.websocket import manager as ws_manager
import json
import xml.etree.ElementTree as ET
import aiofiles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/hardware", tags=["Hardware"])

# Some firmware models retry the same HTTP notification until they receive an
# ACK they like.  The same scan must not be processed twice (a delayed retry
# would otherwise be misread as the opposite direction).
_recent_event_keys: dict[str, float] = {}
_EVENT_DEDUP_TTL_SECONDS = 3600
# Some firmware sends no event ID or timestamp at all and just retries the
# whole request until it gets a response it likes.  Fall back to a short
# payload-hash window so a retry cannot be read as the opposite direction.
_PAYLOAD_DEDUP_TTL_SECONDS = 20
# A single physical scan can produce more than one AccessControllerEvent
# (face-auth event plus a door event).  Those follow-up events usually carry
# no direction, so inferring one from occupancy would turn the second event of
# the same scan into a spurious OUT/IN.  Ignore direction-less events that
# arrive immediately after another face event.
_SAME_SCAN_INFERENCE_SECONDS = 5
# Attendance changes (occupancy, visit deduction, subscription deactivation)
# are read-modify-write operations.  Two near-simultaneous events for the same
# member must see each other's committed state, otherwise both can pass the
# duplicate check and deduct two visits.  The app runs a single event loop, so
# an in-process lock is sufficient; a multi-worker deployment needs a DB lock.
_face_event_lock = asyncio.Lock()


def _event_dedup_key(event_data: dict) -> Optional[str]:
    raw_time = (
        event_data.get("eventID")
        or event_data.get("serialNo")
        or event_data.get("dateTime")
        or event_data.get("time")
    )
    employee_no = (
        event_data.get("employeeNoString")
        or event_data.get("employeeNo")
        or ""
    )
    subtype = event_data.get("subEventType") or event_data.get("eventType") or ""
    if not raw_time:
        return None
    return f"{employee_no}|{subtype}|{raw_time}"


def _payload_dedup_key(event_data: dict) -> Optional[str]:
    try:
        raw = json.dumps(event_data, sort_keys=True, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return None
    return "payload:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _is_duplicate_event(key: Optional[str], ttl: float) -> bool:
    if not key:
        return False
    now = time.monotonic()
    cutoff = now - max(_EVENT_DEDUP_TTL_SECONDS, ttl)
    if len(_recent_event_keys) > 2000:
        for old_key, seen_at in list(_recent_event_keys.items()):
            if seen_at < cutoff:
                _recent_event_keys.pop(old_key, None)
    previous = _recent_event_keys.get(key)
    if previous is not None and now - previous <= ttl:
        return True
    _recent_event_keys[key] = now
    return False


async def _save_snapshot(image_data: bytes, sub_dir: str = "") -> str:
    # Snapshot folders are named by the local business day, matching retention.
    date_str = today_local().isoformat()
    snap_dir = os.path.join(settings.SNAPSHOT_DIR, date_str, sub_dir)
    os.makedirs(snap_dir, exist_ok=True)
    filename = f"{uuid.uuid4()}.jpg"
    path = os.path.join(snap_dir, filename)
    async with aiofiles.open(path, "wb") as f:
        await f.write(image_data)
    return path


def _snapshot_url(snapshot_path: Optional[str]) -> Optional[str]:
    """Map a filesystem path under STATIC_DIR to its public /static URL."""
    if not snapshot_path:
        return None
    try:
        relative = os.path.relpath(snapshot_path, settings.STATIC_DIR)
    except ValueError:
        relative = snapshot_path
    return "/static/" + relative.replace("\\", "/").lstrip("./")


def _parse_direction(raw: str) -> Direction:
    """Parse the direction field sent by Hikvision.

    Some firmware versions send ``in``/``out``, others ``entry``/``exit``.
    Substring matching is deliberately avoided ("point" contains "in").
    """
    value = (raw or "").strip().lower()
    if value in {"in", "entry", "enter"}:
        return Direction.IN
    if value in {"out", "exit", "leave"}:
        return Direction.OUT
    return Direction.UNKNOWN


def _flatten_event(value, target: Optional[dict] = None) -> dict:
    """Flatten nested Hikvision JSON events.

    Newer firmware can push a JSON body where the useful fields live inside an
    ``AccessControllerEvent`` object.  The flat lookup used below would miss
    them without this step.
    """
    if target is None:
        target = {}
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                _flatten_event(item, target)
            else:
                target[key] = item
    elif isinstance(value, list):
        for item in value:
            _flatten_event(item, target)
    return target


def _parse_event_text(text: str) -> dict:
    """Parse an XML or JSON event payload and return a flat dictionary."""
    text = (text or "").strip()
    # Strip a UTF-8/UTF-16 BOM some firmware prepends to the XML declaration.
    text = text.lstrip("\ufeff").strip()
    if not text:
        return {}
    if text.startswith("<"):
        try:
            root = ET.fromstring(text)
            data: dict = {}
            for child in root.iter():
                if child is root:
                    continue
                data[child.tag.split("}")[-1]] = (child.text or "").strip()
            return data
        except ET.ParseError:
            return {}
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        return {}
    return _flatten_event(parsed) if isinstance(parsed, (dict, list)) else {}


async def _process_face_event(
    db: AsyncSession,
    employee_no: str,
    direction: Direction,
    device_id: str,
    snapshot_path: Optional[str],
):
    """Process a face-verified event."""
    async with _face_event_lock:
        return await _process_face_event_unlocked(
            db, employee_no, direction, device_id, snapshot_path
        )


async def _process_face_event_unlocked(
    db: AsyncSession,
    employee_no: str,
    direction: Direction,
    device_id: str,
    snapshot_path: Optional[str],
):
    from datetime import timedelta
    result = await db.execute(select(Member).where(Member.device_user_id == employee_no))
    member = result.scalar_one_or_none()

    event_type = EventType.DENIED_UNKNOWN
    member_id = None
    snapshot_url = _snapshot_url(snapshot_path)
    deactivate_device = False

    if member:
        member_id = member.id
        now_utc = datetime.now(timezone.utc)

        cooldown_cutoff = now_utc - timedelta(seconds=30)
        recent_result = await db.execute(
            select(AccessLog.direction, AccessLog.timestamp)
            .where(
                AccessLog.member_id == member.id,
                AccessLog.event_type == EventType.FACE_VERIFIED.value,
            )
            .order_by(AccessLog.timestamp.desc())
            .limit(1)
        )
        last_scan = recent_result.first()
        last_direction = last_scan[0] if last_scan is not None else None
        last_time = ensure_utc(last_scan[1]) if last_scan is not None else None

        # Some terminals omit the direction.  Fall back to the member's current
        # occupancy state instead of treating every unknown scan as an entry
        # (which would deduct a visit and leave the member inside the gym).
        if direction == Direction.UNKNOWN:
            if (
                last_time is not None
                and (now_utc - last_time).total_seconds() <= _SAME_SCAN_INFERENCE_SECONDS
            ):
                # Most likely the second event of the scan that was just
                # processed.  Guessing a direction now would flip occupancy.
                logger.info(
                    "Ignoring direction-less follow-up event for employeeNo=%s",
                    employee_no,
                )
                return
            direction = Direction.OUT if member.is_inside else Direction.IN

        # Anti-passback — ignore only when the most recent scan for this member
        # already has the same direction within 30 seconds.  Checking "any
        # same-direction scan" would reject a legitimate re-entry after an
        # exit that happened less than 30 seconds earlier.
        if last_direction == direction and (last_time is None or last_time >= cooldown_cutoff):
            # Duplicate scan within cooldown — silently skip (no log, no deduction)
            return

        if direction == Direction.OUT:
            # An exit is always a successful, recorded event.  It releases the
            # occupancy slot and never consumes a visit or checks a subscription
            # (a member whose subscription just expired must still be able to leave).
            member.is_inside = False
            member.last_entry_at = None
            event_type = EventType.FACE_VERIFIED
        elif member.status in (MemberStatus.BLOCKED, MemberStatus.FROZEN):
            event_type = EventType.DENIED_EXPIRED
            # Re-assert the closed state: a failed sync task may have left the
            # terminal open for a blocked/frozen member.
            deactivate_device = bool(member.device_user_id)
        else:
            # Active subscription must cover today in Tashkent time.  A member
            # may have more than one overlapping row through manual data fixes;
            # pick the same "first with remaining visits" subscription that the
            # subscription service uses, not merely the latest one.
            today = today_local()
            sub_result = await db.execute(
                select(Subscription).where(
                    Subscription.member_id == member.id,
                    Subscription.is_active == True,
                    Subscription.is_deleted == False,
                    Subscription.start_date <= today,
                    Subscription.end_date >= today,
                ).order_by(Subscription.end_date.desc())
            )
            current_subs = sub_result.scalars().all()
            sub = next(
                (
                    candidate
                    for candidate in current_subs
                    if candidate.remaining_visits is None or candidate.remaining_visits > 0
                ),
                None,
            )
            has_visits = sub is not None

            if sub and has_visits:
                event_type = EventType.FACE_VERIFIED
                # The terminal allowed the scan because a current subscription
                # exists.  Keep the DB status in sync even if the daily
                # scheduler has not run yet after a renewal.
                member.status = MemberStatus.ACTIVE
                # Only deduct visits on ENTRY, never on exit.
                if sub.remaining_visits is not None:
                    sub.remaining_visits = max(0, sub.remaining_visits - 1)
                    if sub.remaining_visits == 0:
                        sub.is_active = False
                        member.status = MemberStatus.EXPIRED
                        # The terminal makes access decisions locally, so it must
                        # be told to stop accepting this face when visits run out.
                        deactivate_device = bool(member.device_user_id)

                # Real-Time Occupancy Tracking
                member.is_inside = True
                member.last_entry_at = now_utc
            else:
                event_type = EventType.DENIED_EXPIRED
                for candidate in current_subs:
                    if candidate.remaining_visits == 0:
                        candidate.is_active = False
                # No valid subscription covers today: close the terminal slot.
                if member.status == MemberStatus.ACTIVE:
                    member.status = MemberStatus.EXPIRED
                    deactivate_device = bool(member.device_user_id)

    log = AccessLog(
        id=str(uuid.uuid4()),
        event_type=event_type.value,
        direction=direction,
        device_id=device_id,
        member_id=member_id,
        snapshot_url=snapshot_url,
    )
    db.add(log)
    await db.commit()

    if deactivate_device and member:
        await hardware_sync_service.enqueue_task(
            db=db,
            action="SET_USER_TYPE",
            device_user_id=member.device_user_id,
            payload={"user_type": "close"},
        )

    # Calculate real-time headcount
    count_res = await db.execute(
        select(func.count(Member.id)).where(Member.is_inside == True, Member.is_deleted == False)
    )
    current_occupancy = count_res.scalar() or 0

    # Build WS payload
    member_data = None
    if member:
        today = today_local()
        sub_result2 = await db.execute(
            select(Subscription).where(
                Subscription.member_id == member.id,
                Subscription.is_active == True,
                Subscription.is_deleted == False,
                Subscription.start_date <= today,
                Subscription.end_date >= today,
            ).order_by(Subscription.end_date.desc()).limit(1)
        )
        sub2 = sub_result2.scalar_one_or_none()
        member_data = {
            "id": member.id,
            "full_name": member.full_name,
            "photo_url": member.photo_url,
            "status": member.status.value,
            "is_inside": member.is_inside,
            "end_date": sub2.end_date.isoformat() if sub2 else None,
            "remaining_visits": sub2.remaining_visits if sub2 else None,
        }

    payload = {
        "type": "access_event",
        "event_type": event_type.value,
        "direction": direction.value,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "snapshot_url": snapshot_url,
        "member": member_data,
        "log_id": log.id,
        "occupancy": {
            "current_count": current_occupancy,
            "capacity_limit": settings.GYM_CAPACITY,
        },
    }
    await ws_manager.broadcast(payload)

    # Dedicated occupancy broadcast
    if event_type == EventType.FACE_VERIFIED:
        await ws_manager.broadcast({
            "type": "occupancy_update",
            "current_count": current_occupancy,
            "action": "ENTER" if direction != Direction.OUT else "EXIT",
            "member_id": member.id if member else None,
            "member_name": member.full_name if member else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    return log


async def _process_manual_event(
    db: AsyncSession,
    device_id: str,
    snapshot_path: Optional[str],
    background_tasks: BackgroundTasks,
):
    """Process a manual button press event - highest security alert."""
    snapshot_url = _snapshot_url(snapshot_path)

    log = AccessLog(
        id=str(uuid.uuid4()),
        event_type=EventType.MANUAL_BUTTON.value,
        direction=Direction.UNKNOWN,
        device_id=device_id,
        member_id=None,
        snapshot_url=snapshot_url,
        note=None,
    )
    db.add(log)
    await db.commit()

    admin_name = "Unknown"

    now = datetime.now(timezone.utc)
    background_tasks.add_task(
        telegram_service.send_manual_open_alert,
        snapshot_path,
        admin_name,
        now,
        device_id,
    )

    payload = {
        "type": "manual_open_alert",
        "event_type": EventType.MANUAL_BUTTON.value,
        "timestamp": now.isoformat(),
        "snapshot_url": snapshot_url,
        "admin_name": admin_name,
        "log_id": log.id,
        "priority": "HIGH",
    }
    await ws_manager.broadcast(payload)
    return log


@router.post("/hikvision/events")
async def hikvision_event(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Receive Hikvision ISAPI event webhook (multipart/form-data with XML/JSON + optional JPEG)."""
    if settings.HIKVISION_WEBHOOK_SECRET:
        provided = request.headers.get("X-Webhook-Secret") or request.query_params.get("secret") or ""
        if not hmac.compare_digest(provided, settings.HIKVISION_WEBHOOK_SECRET):
            raise HTTPException(status_code=403, detail="Invalid webhook secret")

    content_type = request.headers.get("content-type", "")
    event_data: dict = {}
    image_data: Optional[bytes] = None
    device_id = request.headers.get("X-Device-ID", "hikvision-device-1")

    try:
        if "multipart" in content_type or "x-www-form-urlencoded" in content_type:
            form = await request.form()
            for key, value in form.items():
                if hasattr(value, "read"):
                    raw = await value.read()
                    part_type = (getattr(value, "content_type", "") or "").lower()
                    # Some firmware labels the JPEG part application/octet-stream.
                    is_image = (
                        part_type.startswith("image/")
                        or key.lower() in {"picture", "event_pic", "image", "faceimage"}
                        or raw.startswith(b"\xff\xd8\xff")
                    )
                    if is_image:
                        if image_data is None:
                            image_data = raw
                    else:
                        event_data.update(
                            _parse_event_text(raw.decode("utf-8", errors="ignore"))
                        )
                else:
                    text_value = str(value)
                    if text_value.lstrip("\ufeff").strip().startswith(("<", "{", "[")):
                        event_data.update(_parse_event_text(text_value))
                    else:
                        event_data[key] = value
        else:
            body = await request.body()
            event_data = _parse_event_text(body.decode("utf-8", errors="ignore"))
    except Exception as e:
        logger.error(f"Error parsing Hikvision event: {e}")

    if not isinstance(event_data, dict):
        event_data = {}
    device_id = str(event_data.get("deviceID") or event_data.get("deviceId") or device_id)[:100]

    # Devices send an "inactive" notification when some alarms end.  Access
    # scans are active events; processing the inactive duplicate would create
    # a second IN/OUT row for the same scan.
    event_state = str(event_data.get("eventState", "") or "").strip().lower()
    if event_state and event_state not in {"active", "1", "true"}:
        return {"status": "ok", "ignored": "inactive_event"}

    # Determine event subtype
    sub_event_type = str(
        event_data.get("subEventType")
        or event_data.get("eventType")
        or ""
    )
    employee_no = str(
        event_data.get("employeeNoString")
        or event_data.get("employeeNo")
        or ""
    ).strip()
    direction = _parse_direction(str(event_data.get("direction", "") or ""))
    query_direction = _parse_direction(request.query_params.get("direction", ""))
    if query_direction != Direction.UNKNOWN:
        # A dedicated exit reader (or a firmware that reports the wrong
        # direction) can be overridden by configuring the listener URL as
        # .../hikvision/events?secret=...&direction=out
        direction = query_direction

    logger.info(
        "Hikvision event: subtype=%s employee=%s direction=%s eventID=%s",
        sub_event_type or "-",
        employee_no or "-",
        direction.value,
        event_data.get("eventID") or event_data.get("serialNo") or "-",
    )

    event_key = _event_dedup_key(event_data)
    if event_key:
        duplicate = _is_duplicate_event(event_key, _EVENT_DEDUP_TTL_SECONDS)
    elif direction == Direction.UNKNOWN:
        duplicate = _is_duplicate_event(
            _payload_dedup_key(event_data),
            _PAYLOAD_DEDUP_TTL_SECONDS,
        )
    else:
        # A known direction makes a repeated scan safe: anti-passback already
        # suppresses same-direction duplicates, while IN immediately followed
        # by OUT remains a legitimate action.
        duplicate = False
    if duplicate:
        return {"status": "ok", "ignored": "duplicate_event"}

    # Save snapshot
    snapshot_path = None
    if image_data:
        if len(image_data) > 5 * 1024 * 1024:
            logger.warning("Ignoring oversized Hikvision snapshot (%s bytes)", len(image_data))
        elif not image_data.startswith(b"\xff\xd8\xff"):
            # The file is served with an image/jpeg content type; never store
            # arbitrary bytes under that name.
            logger.warning("Ignoring non-JPEG Hikvision snapshot (%s bytes)", len(image_data))
        else:
            snapshot_path = await _save_snapshot(image_data)

    # Route by event type
    # 0x4B = 75 = face match; 0x408 = 1032 = manual/remote
    try:
        sub_int = int(sub_event_type, 16) if sub_event_type.lower().startswith("0x") else int(sub_event_type)
    except (ValueError, TypeError):
        sub_int = -1

    description = " ".join(
        str(event_data.get(key, "") or "")
        for key in ("eventDescription", "eventType", "subEventType", "currentEvent")
    ).lower()
    is_manual = (
        sub_int == 1032
        or "manual" in description
        or "remote" in description
    )
    is_face = sub_int == 75 or "face" in sub_event_type.lower()
    is_failed_auth = sub_int == 76  # face verification failed

    if is_manual:
        await _process_manual_event(db, device_id, snapshot_path, background_tasks)
    elif is_failed_auth:
        # The device already denied access; recording it as a successful IN
        # would deduct a visit and corrupt occupancy.
        logger.info("Ignoring failed face authentication for employeeNo=%s", employee_no)
    elif is_face or sub_int in {38, 113} or employee_no:
        if employee_no:
            await _process_face_event(db, employee_no, direction, device_id, snapshot_path)
        else:
            logger.info(f"Access event without employeeNo, subtype: {sub_event_type}")
    else:
        logger.info(f"Unhandled event subtype: {sub_event_type}, data: {event_data}")

    return {"status": "ok"}


@router.post("/mock-event")
async def mock_event(
    background_tasks: BackgroundTasks,
    event_type: str = "face_verified",  # face_verified | manual_button | denied_expired
    employee_no: str = "1001",
    direction: str = "IN",
    _: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """Simulate a Hikvision event for development testing (auth required)."""
    if not settings.HIKVISION_MOCK_MODE:
        raise HTTPException(status_code=404, detail="Mock rejimi o'chirilgan")
    dir_enum = _parse_direction(direction)

    # Create a small mock JPEG for testing (pure-Python, no Pillow required)
    import io
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (320, 240), color=(50, 50, 80))
        draw = ImageDraw.Draw(img)
        draw.text((10, 100), f"MOCK: {event_type}", fill=(255, 255, 255))
        draw.text((10, 120), f"EmployeeNo: {employee_no}", fill=(200, 200, 200))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        mock_image = buf.getvalue()
    except ImportError:
        # Minimal valid 1x1 blue JPEG (pure bytes, no deps)
        mock_image = (
            b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c"
            b"\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c"
            b"\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\x1edL\xa0P\x00\x00\x00\x01"
            b"W\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f"
            b"\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00"
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01"
            b"\x00\x00?\x00\xf5\x0a\xff\xd9"
        )

    snapshot_path = await _save_snapshot(mock_image, "mock")

    if event_type == "manual_button":
        log = await _process_manual_event(db, "mock-device", snapshot_path, background_tasks)
    else:
        log = await _process_face_event(db, employee_no, dir_enum, "mock-device", snapshot_path)

    if log is None:
        # Anti-passback duplicate scan: intentionally ignored, no log created.
        return {"status": "ignored", "reason": "duplicate_scan", "event_type": event_type}

    return {"status": "ok", "log_id": log.id, "event_type": event_type}


@router.get("/occupancy")
async def get_occupancy(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Returns currently active members inside the gym, headcount, and capacity limit."""
    res = await db.execute(
        select(Member)
        .where(Member.is_inside == True, Member.is_deleted == False)
        .order_by(Member.last_entry_at.desc())
    )
    members_inside = res.scalars().all()
    now_utc = datetime.now(timezone.utc)

    member_ids = [m.id for m in members_inside]
    active_subs_by_member: dict[str, Subscription] = {}
    tariff_names: dict[str, str] = {}

    if member_ids:
        today = today_local()
        sub_res = await db.execute(
            select(Subscription)
            .where(
                Subscription.member_id.in_(member_ids),
                Subscription.is_active == True,
                Subscription.is_deleted == False,
                Subscription.start_date <= today,
                Subscription.end_date >= today,
            )
            .order_by(Subscription.end_date.desc())
        )
        for sub in sub_res.scalars().all():
            active_subs_by_member.setdefault(sub.member_id, sub)

        tariff_ids = {sub.tariff_id for sub in active_subs_by_member.values()}
        if tariff_ids:
            tariff_res = await db.execute(select(Tariff).where(Tariff.id.in_(tariff_ids)))
            tariff_names = {tariff.id: tariff.name for tariff in tariff_res.scalars().all()}

    items = []
    for m in members_inside:
        duration_minutes = 0
        if m.last_entry_at:
            last_entry = m.last_entry_at
            if last_entry.tzinfo is None:
                last_entry = last_entry.replace(tzinfo=timezone.utc)
            duration_minutes = max(0, int((now_utc - last_entry).total_seconds() / 60))

        sub = active_subs_by_member.get(m.id)
        tariff_name = tariff_names.get(sub.tariff_id, "Obuna") if sub else "Obuna"

        items.append({
            "id": m.id,
            "full_name": m.full_name,
            "phone": m.phone,
            "photo_url": m.photo_url,
            "device_user_id": m.device_user_id,
            "last_entry_at": iso_utc(m.last_entry_at),
            "duration_minutes": duration_minutes,
            "tariff_name": tariff_name,
        })

    return {
        "current_count": len(items),
        "capacity_limit": settings.GYM_CAPACITY,
        "members": items,
    }


@router.post("/occupancy/{member_id}/checkout")
async def force_checkout(
    member_id: str,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    """Admin manually checks out a member who forgot to scan out at turnstile."""
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")
    if not member.is_inside:
        raise HTTPException(status_code=400, detail="Mijoz allaqachon zaldan tashqarida")

    duration = 0
    now_utc = datetime.now(timezone.utc)
    if member.last_entry_at:
        # SQLite returns naive datetimes even for timezone-aware columns.
        last_entry = ensure_utc(member.last_entry_at)
        duration = max(0, int((now_utc - last_entry).total_seconds() / 60))

    member.is_inside = False
    member.last_entry_at = None

    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=now_utc,
        direction=Direction.OUT,
        event_type="MANUAL_CHECKOUT",
        member_id=member.id,
        admin_on_duty_id=admin_id,
        note=f"Qo'lda zaldan chiqarildi ({duration} daqiqa zalda bo'lgan)",
    )
    db.add(log)
    await db.commit()

    count_res = await db.execute(select(func.count(Member.id)).where(Member.is_inside == True, Member.is_deleted == False))
    current_count = count_res.scalar() or 0

    await ws_manager.broadcast({
        "type": "occupancy_update",
        "current_count": current_count,
        "action": "FORCE_CHECKOUT",
        "member_id": member.id,
        "member_name": member.full_name,
        "duration_minutes": duration,
        "timestamp": now_utc.isoformat(),
    })
    return {"status": "ok", "current_count": current_count}


@router.get("/sync/status")
async def get_sync_status(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Returns status of hardware synchronization queue."""
    from app.models.hardware_queue import HardwareSyncTask
    res_pending = await db.execute(select(func.count(HardwareSyncTask.id)).where(HardwareSyncTask.status == "PENDING"))
    res_failed = await db.execute(select(func.count(HardwareSyncTask.id)).where(HardwareSyncTask.status == "FAILED"))
    pending_count = res_pending.scalar() or 0
    failed_count = res_failed.scalar() or 0
    return {
        "pending_count": pending_count,
        "failed_count": failed_count,
        "mock_mode": settings.HIKVISION_MOCK_MODE,
        "device_host": settings.HIKVISION_HOST,
    }


@router.post("/sync/retry")
async def retry_pending_sync(_: str = Depends(get_current_user_id)):
    """Reset permanently failed tasks and immediately flush the queue."""
    from app.services.hardware_sync_service import hardware_sync_service
    reset = await hardware_sync_service.retry_failed_tasks(reset_retry_count=True)
    flushed = await hardware_sync_service.flush_pending_tasks()
    return {"status": "ok", "reset_count": reset, "synced_count": flushed}


