from fastapi import APIRouter, Depends, HTTPException, Form, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from typing import Optional
import re
import uuid
import random
import os
from datetime import date, datetime, timezone

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.time import local_day_timestamp_utc, today_local
from app.core.validation import normalize_phone
from app.models.member import Member, MemberStatus
from app.models.member_photo import MemberPhoto
from app.models.subscription import Freeze, FreezeStatus, Subscription
from app.schemas.member import MemberUpdate, MemberResponse
from app.core.config import settings
from app.services.hardware_sync_service import hardware_sync_service
from app.services.image_service import process_and_save_member_photo

router = APIRouter(prefix="/members", tags=["Members"])

MAX_PHOTO_BYTES = 10 * 1024 * 1024
DEVICE_USER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def _validate_device_user_id(value: str) -> str:
    """Hikvision employeeNo is a stable string of at most 32 characters."""
    cleaned = (value or "").strip()
    if not DEVICE_USER_ID_PATTERN.fullmatch(cleaned):
        raise HTTPException(
            status_code=400,
            detail="Qurilma ID 1-32 belgidan iborat bo'lishi va faqat harf, raqam, _ yoki - dan tashkil topishi kerak",
        )
    return cleaned


async def _read_photo(photo: UploadFile) -> bytes:
    if photo.size is not None and photo.size > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="Rasm hajmi 10 MB dan oshmasligi kerak")
    raw_bytes = await photo.read()
    if len(raw_bytes) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="Rasm hajmi 10 MB dan oshmasligi kerak")
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Rasm fayli bo'sh")
    return raw_bytes


async def _generate_device_user_id(db: AsyncSession) -> str:
    """Generate a unique numeric employee number for the Hikvision terminal."""
    for _ in range(100):
        candidate = str(random.randint(10000, 99999))
        exists = await db.execute(select(Member.id).where(Member.device_user_id == candidate))
        if not exists.scalar_one_or_none():
            return candidate
    # Extremely unlikely fallback for very large gyms
    return str(random.randint(100000, 999999))


@router.get("", response_model=list[MemberResponse])
async def list_members(
    skip: int = 0, limit: int = 10000,
    search: Optional[str] = None,
    # Enum typing makes an invalid status a 422 validation error instead of a
    # raw string comparison that silently returns nothing (or 500s on bad input).
    status: Optional[MemberStatus] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    q = select(Member).where(Member.is_deleted == False).order_by(Member.created_at.desc())
    if search:
        q = q.where((Member.full_name.ilike(f"%{search}%")) | (Member.phone.ilike(f"%{search}%")))
    if status:
        q = q.where(Member.status == status)
    result = await db.execute(q.offset(skip).limit(limit))
    return result.scalars().all()


@router.get("/{member_id}", response_model=MemberResponse)
async def get_member(member_id: str, db: AsyncSession = Depends(get_db), _: str = Depends(get_current_user_id)):
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")
    return MemberResponse.model_validate(member)


@router.post("", response_model=MemberResponse, status_code=201)
async def create_member(
    full_name: str = Form(...),
    phone: str = Form(...),
    device_user_id: Optional[str] = Form(None),
    joined_date: Optional[date] = Form(None),
    photo: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    full_name = full_name.strip()
    if not full_name:
        raise HTTPException(status_code=400, detail="Mijoz ismi bo'sh bo'lishi mumkin emas")
    today = today_local()
    if joined_date is not None and joined_date > today:
        raise HTTPException(status_code=400, detail="Qo'shilgan sana kelajakda bo'lishi mumkin emas")
    try:
        phone = normalize_phone(phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = await db.execute(select(Member).where(Member.phone == phone, Member.is_deleted == False))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Phone number already registered")

    if device_user_id:
        device_user_id = _validate_device_user_id(device_user_id)
        dup = await db.execute(select(Member.id).where(Member.device_user_id == device_user_id, Member.is_deleted == False))
        if dup.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Bu qurilma ID allaqachon band")

    member_id = str(uuid.uuid4())
    dev_uid = device_user_id or await _generate_device_user_id(db)
    photo_url = None
    saved_photo_path: Optional[str] = None
    photo_bytes: Optional[bytes] = None

    if photo:
        raw_bytes = await _read_photo(photo)
        photos_dir = os.path.join(settings.STATIC_DIR, "photos")
        try:
            photo_bytes, saved_photo_path, _ = await process_and_save_member_photo(
                raw_bytes=raw_bytes,
                member_id=member_id,
                target_dir=photos_dir,
            )
            # Stable URL: the bytes live in the database, so the name never
            # changes and the browser can cache the image aggressively.
            photo_url = f"/static/photos/{member_id}.jpg"
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    created_at = local_day_timestamp_utc(joined_date) if joined_date else None
    member = Member(
        id=member_id,
        full_name=full_name,
        phone=phone,
        photo_url=photo_url,
        device_user_id=dev_uid,
        # A new member has no subscription yet.  The terminal is provisioned
        # immediately, but access is only granted once a subscription starts.
        status=MemberStatus.EXPIRED,
        sync_status="PENDING",
    )
    if created_at is not None:
        member.created_at = created_at
        member.updated_at = created_at
    db.add(member)

    from app.models.log import AccessLog, Direction
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=created_at or datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="MEMBER_CREATED",
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note=f"Yangi mijoz qo'shildi: {full_name}",
    )
    db.add(log)

    try:
        # Flush first so the member row exists before its photo (FK).
        await db.flush()
        if photo_bytes:
            db.add(MemberPhoto(member_id=member_id, data=photo_bytes))
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if saved_photo_path:
            try:
                os.remove(saved_photo_path)
            except OSError:
                pass
        raise HTTPException(
            status_code=400,
            detail="Telefon raqami yoki qurilma ID allaqachon band",
        )

    # Outbox Pattern: Asynchronous & resilient hardware sync (never throws 502)
    # The terminal user is created closed; the validity window is replaced with
    # the real subscription end date when access is granted.
    begin = today_local().isoformat() + "T00:00:00"
    end = today_local().isoformat() + "T23:59:59"

    await hardware_sync_service.enqueue_task(
        db=db,
        action="ADD_USER",
        device_user_id=dev_uid,
        payload={"full_name": full_name, "begin_time": begin, "end_time": end},
    )

    if saved_photo_path:
        await hardware_sync_service.enqueue_task(
            db=db,
            action="ADD_FACE",
            device_user_id=dev_uid,
            image_path=saved_photo_path,
        )

    return MemberResponse.model_validate(member)


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    member_id: str,
    data: MemberUpdate,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")

    updates = data.model_dump(exclude_unset=True)
    if updates.get("phone"):
        duplicate = await db.execute(
            select(Member.id).where(
                Member.phone == updates["phone"],
                Member.id != member_id,
                Member.is_deleted == False,
            )
        )
        if duplicate.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Bu telefon raqami boshqa mijozga tegishli")
    if updates.get("full_name") is not None:
        updates["full_name"] = updates["full_name"].strip()
        if not updates["full_name"]:
            raise HTTPException(status_code=400, detail="Mijoz ismi bo'sh bo'lishi mumkin emas")

    changed_fields = [f for f, v in updates.items() if getattr(member, f) != v]
    for field, val in updates.items():
        setattr(member, field, val)
    member.updated_at = datetime.now(timezone.utc)

    if changed_fields:
        from app.models.log import AccessLog, Direction
        db.add(AccessLog(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            direction=Direction.UNKNOWN,
            event_type="MEMBER_UPDATED",
            member_id=member_id,
            admin_on_duty_id=admin_id,
            note=f"Tahrirlandi: {', '.join(changed_fields)}",
        ))

    await db.commit()

    # Keep the name shown on the terminal in sync.  This also recalculates the
    # current access state, so it never opens the terminal for an expired user.
    if "full_name" in changed_fields and member.device_user_id:
        from app.services.subscription_service import refresh_member_access
        await refresh_member_access(db, member_id)

    return MemberResponse.model_validate(member)


@router.delete("/{member_id}", status_code=204)
async def delete_member(
    member_id: str,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")
    
    if member.device_user_id:
        await hardware_sync_service.enqueue_task(
            db=db,
            action="DELETE_USER",
            device_user_id=member.device_user_id,
        )
        
    from app.models.log import AccessLog, Direction

    # Close active freezes and deactivate live subscriptions for the archived member.
    subs_result = await db.execute(
        select(Subscription).where(
            Subscription.member_id == member_id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
        )
    )
    for sub in subs_result.scalars().all():
        sub.is_active = False
        freezes_result = await db.execute(
            select(Freeze).where(Freeze.subscription_id == sub.id, Freeze.status == FreezeStatus.ACTIVE)
        )
        for frz in freezes_result.scalars().all():
            frz.status = FreezeStatus.COMPLETED
    
    member.is_deleted = True
    member.status = MemberStatus.EXPIRED
    member.is_inside = False
    member.last_entry_at = None
    member.device_user_id = None
    # Keep the archived phone unique without exceeding the column length.
    member.phone = f"del_{uuid.uuid4().hex[:24]}"
    
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="MEMBER_DELETED",
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note=f"Mijoz o'chirildi (arxivlandi): {member.full_name}",
    )
    db.add(log)
    await db.commit()


@router.post("/{member_id}/photo", status_code=200)
async def update_member_photo(
    member_id: str,
    photo: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")
        
    raw_bytes = await _read_photo(photo)
    photos_dir = os.path.join(settings.STATIC_DIR, "photos")
    try:
        optimized_bytes, save_path, _ = await process_and_save_member_photo(
            raw_bytes=raw_bytes,
            member_id=f"{member_id}_updated_{int(datetime.now().timestamp())}",
            target_dir=photos_dir,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    photo_row = await db.get(MemberPhoto, member_id)
    if photo_row:
        photo_row.data = optimized_bytes
        photo_row.mime_type = "image/jpeg"
        photo_row.updated_at = datetime.now(timezone.utc)
    else:
        db.add(MemberPhoto(member_id=member_id, data=optimized_bytes))

    # Cache-busting version: the URL changes on every upload, so the browser
    # never shows the previous face from its cache.
    version = int(datetime.now().timestamp())
    new_url = f"/static/photos/{member_id}.jpg?v={version}"
    member.photo_url = new_url
    member.updated_at = datetime.now(timezone.utc)

    if member.device_user_id:
        await hardware_sync_service.enqueue_task(
            db=db,
            action="ADD_FACE",
            device_user_id=member.device_user_id,
            image_path=save_path,
        )
            
    from app.models.log import AccessLog, Direction
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="MEMBER_UPDATED",
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note=f"Rasm yangilandi",
    )
    db.add(log)
    await db.commit()
    
    return {"result": "ok", "photo_url": new_url}


@router.post("/{member_id}/block", response_model=MemberResponse)
async def block_member(
    member_id: str,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.status == MemberStatus.BLOCKED:
        raise HTTPException(status_code=400, detail="Member is already blocked")

    member.status = MemberStatus.BLOCKED
    member.updated_at = datetime.now(timezone.utc)

    # Block on Hikvision
    if member.device_user_id:
        await hardware_sync_service.enqueue_task(
            db=db,
            action="SET_USER_TYPE",
            device_user_id=member.device_user_id,
            payload={"user_type": "close"},
        )

    from app.models.log import AccessLog, Direction
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="MEMBER_BLOCKED",
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note="Mijoz bloklandi",
    )
    db.add(log)
    await db.commit()
    return MemberResponse.model_validate(member)


@router.post("/{member_id}/unblock", response_model=MemberResponse)
async def unblock_member(
    member_id: str,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    member = await db.get(Member, member_id)
    if not member or member.is_deleted:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.status != MemberStatus.BLOCKED:
        raise HTTPException(status_code=400, detail="Member is not blocked")

    # Restore status based on today's subscription and any active freeze.
    today = today_local()
    result = await db.execute(
        select(Subscription).where(
            Subscription.member_id == member_id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Subscription.start_date <= today,
            Subscription.end_date >= today,
        ).order_by(Subscription.end_date.desc())
    )
    active_sub = next(
        (sub for sub in result.scalars().all() if sub.remaining_visits is None or sub.remaining_visits > 0),
        None,
    )

    freeze_result = await db.execute(
        select(Freeze.id).join(Subscription, Freeze.subscription_id == Subscription.id).where(
            Subscription.member_id == member_id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Freeze.status == FreezeStatus.ACTIVE,
            Freeze.start_date <= today,
            Freeze.end_date >= today,
        ).limit(1)
    )
    has_active_freeze = freeze_result.scalar_one_or_none() is not None

    if has_active_freeze:
        # A member who was blocked during a freeze becomes frozen again, not active.
        member.status = MemberStatus.FROZEN
    elif active_sub:
        member.status = MemberStatus.ACTIVE
    else:
        member.status = MemberStatus.EXPIRED
    member.updated_at = datetime.now(timezone.utc)

    # Restore terminal access only when the member can actually enter today.
    if member.device_user_id:
        if member.status == MemberStatus.ACTIVE and active_sub and not has_active_freeze:
            payload = {"user_type": "normal", "end_time": f"{active_sub.end_date}T23:59:59"}
        else:
            payload = {"user_type": "close"}
        await hardware_sync_service.enqueue_task(
            db=db,
            action="SET_USER_TYPE",
            device_user_id=member.device_user_id,
            payload=payload,
        )

    from app.models.log import AccessLog, Direction
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="MEMBER_UNBLOCKED",
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note=f"Mijoz blokdan chiqarildi (holat: {member.status.value})",
    )
    db.add(log)
    await db.commit()
    return MemberResponse.model_validate(member)
