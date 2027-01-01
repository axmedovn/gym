"""Keep mock-mode attendance alive with realistic visits for the current day.

Without a physical turnstile connected, every new day would show 0 visits on
the dashboard and empty hourly charts.  When ``SIMULATE_VISITS`` is enabled,
this service deterministically plans at most one visit per eligible member per
Tashkent day and writes the IN event as soon as the member enters and the
matching OUT event when the session ends.

The day's visits are apportioned across a realistic hourly curve with both a
morning peak (07:00-09:00) and a stronger evening peak (17:00-20:00), with a
quiet midday.  Apportioning the whole day's attendees instead of drawing each
hour independently guarantees that the hourly chart never ends up with a
morning-only or evening-only day, while a per-day jitter keeps every day a bit
different.

Writing the IN and OUT events at their real times (instead of inserting a
finished pair later) is what makes the live dashboard, hourly chart and
journal behave like a real turnstile: the current hour fills up while the gym
is open, members who are inside stay open, and the exit appears later.

Eligibility:
* member is active (not deleted, expired, frozen or blocked);
* a non-deleted active subscription covers today and is not in an active freeze;
* limited-visit subscriptions keep at least one visit remaining so the member
  is not expired by the simulated visit;
* the planned session starts after the member/subscription creation time.

Because the plan for a given (date, member) is deterministic, repeated runs
only add events whose time has come and never duplicate existing ones.
"""
from __future__ import annotations

import logging
import random
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.v1.websocket import manager as ws_manager
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.time import TASHKENT_TZ, ensure_utc, local_day_bounds_utc
from app.models.log import AccessLog, Direction, EventType
from app.models.member import Member, MemberStatus
from app.models.subscription import FreezeStatus, Subscription
from app.models.tariff import TariffType

logger = logging.getLogger(__name__)

# Stable seed so the simulated schedule is deterministic for a given day and
# repeated runs never create duplicates.
SEED = 20261230
DEVICE_ID = "HIK-ENTRANCE-01"

# Gym opening hours 06:00-21:59.  Morning peak 07-09, quiet midday, stronger
# evening peak 17-20 (indices correspond to hours 6..21).
VISIT_HOURS = list(range(6, 22))
HOUR_WEIGHTS = [1, 6, 11, 8, 4, 2, 1, 1, 2, 3, 5, 8, 12, 15, 14, 7]


def allocate_hours(
    count: int,
    hours: list[int] | None = None,
    weights: list[float] | None = None,
) -> list[int]:
    """Apportion ``count`` visits over ``hours`` proportionally to ``weights``.

    Uses the largest-remainder method so the total is exact and the shape of
    the profile is preserved even for small daily counts.
    """
    if count <= 0:
        return []
    hours = VISIT_HOURS if hours is None else hours
    weights = HOUR_WEIGHTS if weights is None else weights
    total = sum(weights)
    if total <= 0:
        return []
    quotas = [count * w / total for w in weights]
    base = [int(q) for q in quotas]
    remainder = count - sum(base)
    order = sorted(
        range(len(quotas)),
        key=lambda i: (-(quotas[i] - base[i]), i),
    )
    for i in order[:remainder]:
        base[i] += 1
    slots: list[int] = []
    for hour, qty in zip(hours, base):
        slots.extend([hour] * qty)
    return slots


def _hours_for_day(day: date, count: int) -> list[int]:
    """Realistic, slightly different hourly profile for each calendar day."""
    rng = random.Random(f"{SEED}:hours:{day.isoformat()}")
    jittered = [w * rng.uniform(0.85, 1.15) for w in HOUR_WEIGHTS]
    slots = allocate_hours(count, VISIT_HOURS, jittered)
    rng.shuffle(slots)
    return slots


def _day_weight(day: date) -> float:
    weekday_factor = {
        0: 1.0, 1: 1.0, 2: 1.0, 3: 1.0, 4: 0.95, 5: 1.05, 6: 0.70,
    }[day.weekday()]
    month_factor = {10: 0.92, 11: 1.0, 12: 1.06, 1: 0.9, 2: 0.92}.get(day.month, 1.0)
    return weekday_factor * month_factor


def _member_factor(member_id: str) -> float:
    return 0.55 + random.Random(f"{SEED}:{member_id}").random() * 0.85


def _base_probability(tariff) -> float:
    if tariff.type == TariffType.LIMITED_VISITS:
        return 0.42
    duration = int(tariff.duration_days or 1)
    if duration <= 1:
        return 0.88
    if duration >= 365:
        return 0.46
    return 0.30


def _chance(sub: Subscription, member: Member, day: date) -> float:
    return (
        _base_probability(sub.tariff)
        * _member_factor(member.id)
        * _day_weight(day)
    )


def _is_attending(member: Member, sub: Subscription, day: date) -> bool:
    """Deterministic attendance roll (stable per member and day)."""
    rng = random.Random(f"{SEED}:{day.isoformat()}:{member.id}")
    return rng.random() < _chance(sub, member, day)


def _session_details(member_id: str, day: date) -> tuple[int, int, int]:
    """Deterministic minute, second and duration for a member's session."""
    rng = random.Random(f"{SEED}:session:{day.isoformat()}:{member_id}")
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    duration = int(round(rng.triangular(35, 110, 65)))
    return minute, second, duration


def _as_local(value: datetime) -> datetime:
    return ensure_utc(value).astimezone(TASHKENT_TZ)


def _is_frozen(sub: Subscription, day: date) -> bool:
    for freeze in sub.freezes or []:
        if freeze.status != FreezeStatus.ACTIVE:
            continue
        if freeze.start_date <= day <= freeze.end_date:
            return True
    return False


def _subscription_for_day(
    member: Member,
    day: date,
    *,
    require_active: bool,
) -> Subscription | None:
    candidates = sorted(
        member.subscriptions,
        key=lambda s: (s.end_date, s.start_date),
        reverse=True,
    )
    for sub in candidates:
        if sub.is_deleted or sub.tariff is None:
            continue
        if require_active and not sub.is_active:
            continue
        if not (sub.start_date <= day <= sub.end_date):
            continue
        if _is_frozen(sub, day):
            continue
        return sub
    return None


def build_daily_plan(members: list[Member], day: date) -> list[dict]:
    """Deterministic full-day visit plan for all eligible active members.

    Includes members who already visited today so the attendee count (and
    therefore the hourly allocation) stays stable throughout the day.
    """
    attending: list[tuple[Member, Subscription]] = []
    for member in members:
        if member.status != MemberStatus.ACTIVE:
            continue
        sub = _subscription_for_day(member, day, require_active=True)
        if sub is None:
            continue
        if _is_attending(member, sub, day):
            attending.append((member, sub))

    if not attending:
        return []

    slots = _hours_for_day(day, len(attending))
    plan: list[dict] = []
    for (member, sub), hour in zip(attending, slots):
        minute, second, duration = _session_details(member.id, day)
        entry = datetime(
            day.year, day.month, day.day,
            hour, minute, second,
            tzinfo=TASHKENT_TZ,
        )
        exit_ = entry + timedelta(minutes=duration)
        if exit_.date() != day:
            continue
        created_local = max(
            _as_local(member.created_at),
            _as_local(sub.created_at),
        )
        if entry <= created_local + timedelta(minutes=5):
            continue
        plan.append({
            "member": member,
            "sub": sub,
            "entry": entry,
            "exit": exit_,
        })
    return plan


def _make_log(
    *,
    timestamp: datetime,
    direction: Direction,
    member_id: str,
) -> AccessLog:
    return AccessLog(
        id=str(uuid.uuid4()),
        timestamp=timestamp.astimezone(timezone.utc),
        direction=direction,
        device_id=DEVICE_ID,
        event_type=EventType.FACE_VERIFIED.value,
        member_id=member_id,
    )


def _ws_event(log: AccessLog, member: Member, sub: Subscription | None) -> dict:
    return {
        "type": "access_event",
        "event_type": log.event_type,
        "direction": log.direction.value,
        "timestamp": ensure_utc(log.timestamp).isoformat(),
        "snapshot_url": None,
        "member": {
            "id": member.id,
            "full_name": member.full_name,
            "photo_url": member.photo_url,
            "status": member.status.value,
            "end_date": sub.end_date.isoformat() if sub else None,
            "remaining_visits": sub.remaining_visits if sub else None,
        },
        "log_id": log.id,
    }


async def simulate_today_visits(
    now: datetime | None = None,
    *,
    dry_run: bool = False,
) -> tuple[int, list[dict]]:
    """Write due simulated visits for today's Tashkent date.

    Returns ``(visits_added, details)`` where ``visits_added`` counts new IN
    events.  ``dry_run`` leaves the database untouched (transaction rolled
    back) and only reports what would be added.
    """
    if not settings.SIMULATE_VISITS and not dry_run:
        return 0, []

    now_utc = ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    now_local = now_utc.astimezone(TASHKENT_TZ)
    today = now_local.date()
    day_start, day_end = local_day_bounds_utc(today)

    async with AsyncSessionLocal() as db:
        all_members = (await db.execute(
            select(Member)
            .options(
                selectinload(Member.subscriptions).selectinload(Subscription.tariff),
                selectinload(Member.subscriptions).selectinload(Subscription.freezes),
            )
            .where(Member.is_deleted == False)  # noqa: E712
            .order_by(Member.created_at, Member.id)
        )).scalars().all()

        changed = False
        pending_out_count = 0
        events_to_publish: list[tuple[datetime, dict]] = []

        # 1) Close simulated visits left open by a previous run (for example
        # when the free host slept across the planned exit time or midnight).
        for member in all_members:
            if not member.is_inside:
                continue
            last_log = (await db.execute(
                select(AccessLog)
                .where(
                    AccessLog.member_id == member.id,
                    AccessLog.event_type == EventType.FACE_VERIFIED.value,
                )
                .order_by(AccessLog.timestamp.desc())
                .limit(1)
            )).scalar_one_or_none()
            if not last_log or last_log.direction != Direction.IN:
                member.is_inside = False
                member.last_entry_at = None
                changed = True
                continue
            if (last_log.device_id or "") != DEVICE_ID:
                # Real/manual open visit; hardware occupancy logic owns it.
                continue

            plan_day = _as_local(last_log.timestamp).date()
            _, _, duration = _session_details(member.id, plan_day)
            entry_utc = ensure_utc(last_log.timestamp)
            exit_utc = entry_utc + timedelta(minutes=duration)
            if exit_utc > now_utc:
                continue

            out_log = _make_log(
                timestamp=exit_utc,
                direction=Direction.OUT,
                member_id=member.id,
            )
            db.add(out_log)
            member.is_inside = False
            member.last_entry_at = None
            sub = _subscription_for_day(member, plan_day, require_active=False)
            events_to_publish.append((exit_utc, _ws_event(out_log, member, sub)))
            pending_out_count += 1
            changed = True

        # 2) Map today's existing access events so a member is never given a
        # second visit (or a duplicate after a restart/cold start).
        today_logs = (await db.execute(
            select(AccessLog).where(
                AccessLog.timestamp >= day_start,
                AccessLog.timestamp < day_end,
                AccessLog.event_type.in_([
                    EventType.FACE_VERIFIED.value,
                    "MANUAL_BUTTON",
                ]),
            )
        )).scalars().all()
        members_with_visit = {log.member_id for log in today_logs if log.member_id}

        plan = build_daily_plan(all_members, today)
        visits_added = 0
        details: list[dict] = []
        for item in plan:
            member: Member = item["member"]
            sub: Subscription = item["sub"]
            entry: datetime = item["entry"]
            exit_: datetime = item["exit"]
            if member.id in members_with_visit:
                continue
            if entry > now_local:
                continue
            # Keep at least one remaining visit so an active member is not
            # immediately expired by the simulated visit.
            if sub.remaining_visits is not None and sub.remaining_visits <= 1:
                continue

            entry_utc = entry.astimezone(timezone.utc)
            exit_utc = exit_.astimezone(timezone.utc)
            in_log = _make_log(
                timestamp=entry_utc,
                direction=Direction.IN,
                member_id=member.id,
            )
            db.add(in_log)
            member.is_inside = True
            member.last_entry_at = entry_utc
            if sub.remaining_visits is not None:
                sub.remaining_visits = max(0, sub.remaining_visits - 1)
            events_to_publish.append((entry_utc, _ws_event(in_log, member, sub)))
            visits_added += 1
            changed = True

            completed = False
            if exit_utc <= now_utc:
                # Cold start / catch-up: the session already ended while the
                # host was asleep, so write the matching exit immediately.
                out_log = _make_log(
                    timestamp=exit_utc,
                    direction=Direction.OUT,
                    member_id=member.id,
                )
                db.add(out_log)
                member.is_inside = False
                member.last_entry_at = None
                events_to_publish.append((exit_utc, _ws_event(out_log, member, sub)))
                completed = True

            details.append({
                "member_id": member.id,
                "full_name": member.full_name,
                "tariff": sub.tariff.name,
                "entry": entry.isoformat(),
                "exit": exit_.isoformat(),
                "completed": completed,
            })

        if dry_run:
            await db.rollback()
            return visits_added, details

        if not changed:
            await db.rollback()
            return 0, []

        await db.commit()

        events_to_publish.sort(key=lambda item: item[0])
        for _, payload in events_to_publish:
            try:
                await ws_manager.broadcast(payload)
            except Exception:
                logger.warning("[VISIT-SIM] WebSocket broadcast failed", exc_info=True)

        logger.info(
            "[VISIT-SIM] %s: +%s visit(s), %s exit(s) closed for open sessions",
            today.isoformat(), visits_added, pending_out_count,
        )
        return visits_added, details
