from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.models.subscription import Subscription, Freeze, FreezeStatus
from app.models.member import Member, MemberStatus
from app.models.tariff import Tariff, TariffType
from app.schemas.subscription import SubscriptionCreate, FreezeCreate
from app.services.hardware_sync_service import hardware_sync_service
from app.core.time import (
    inclusive_days,
    local_day_timestamp_utc,
    today_local,
)
import uuid


async def _current_access_subscription(db: AsyncSession, member_id: str, today) -> Subscription | None:
    """Return the active subscription that grants access today, if any."""
    result = await db.execute(
        select(Subscription)
        .where(
            Subscription.member_id == member_id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Subscription.start_date <= today,
            Subscription.end_date >= today,
        )
        .order_by(Subscription.end_date.desc())
    )
    return next(
        (sub for sub in result.scalars().all()
         if sub.remaining_visits is None or sub.remaining_visits > 0),
        None,
    )


async def _has_current_freeze(db: AsyncSession, member_id: str, today) -> bool:
    result = await db.execute(
        select(Freeze.id)
        .join(Subscription, Freeze.subscription_id == Subscription.id)
        .where(
            Subscription.member_id == member_id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Subscription.start_date <= today,
            Freeze.status == FreezeStatus.ACTIVE,
            Freeze.start_date <= today,
            Freeze.end_date >= today,
        )
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


async def extend_subscription_end(db: AsyncSession, sub: Subscription, days: int) -> None:
    """Extend a subscription and shift any queued subscriptions after it.

    Without shifting, a queued subscription would start inside the extended
    period, overlapping paid time and effectively granting extra days.
    """
    if days <= 0:
        return
    old_end = sub.end_date
    sub.end_date = old_end + timedelta(days=days)
    queued_res = await db.execute(
        select(Subscription)
        .where(
            Subscription.member_id == sub.member_id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Subscription.id != sub.id,
            Subscription.start_date > old_end,
        )
        .order_by(Subscription.start_date)
    )
    for later in queued_res.scalars().all():
        later.start_date = later.start_date + timedelta(days=days)
        later.end_date = later.end_date + timedelta(days=days)


async def refresh_member_access(db: AsyncSession, member_id: str, *, sync_device: bool = True) -> Member | None:
    """Recalculate a member's status from today's subscriptions and freezes."""
    member = await db.get(Member, member_id)
    if not member or member.is_deleted or member.status == MemberStatus.BLOCKED:
        return member

    today = today_local()
    has_freeze = await _has_current_freeze(db, member_id, today)
    access_sub = None if has_freeze else await _current_access_subscription(db, member_id, today)

    if has_freeze:
        member.status = MemberStatus.FROZEN
    else:
        member.status = MemberStatus.ACTIVE if access_sub else MemberStatus.EXPIRED
    member.updated_at = datetime.now(timezone.utc)
    await db.flush()

    if sync_device:
        await _sync_member_device(db, member, access_sub)
    return member


async def _sync_member_device(db: AsyncSession, member: Member, access_sub: Subscription | None) -> None:
    if not member.device_user_id:
        return
    if member.status == MemberStatus.ACTIVE and access_sub:
        payload = {"user_type": "normal", "end_time": f"{access_sub.end_date}T23:59:59"}
    else:
        payload = {"user_type": "close"}
    await hardware_sync_service.enqueue_task(
        db=db,
        action="SET_USER_TYPE",
        device_user_id=member.device_user_id,
        payload=payload,
    )


async def create_subscription(
    db: AsyncSession,
    data: SubscriptionCreate,
    admin_id: str | None = None,
) -> Subscription:
    member = await db.get(Member, data.member_id)
    if not member or member.is_deleted:
        raise ValueError("Mijoz topilmadi")

    tariff = await db.get(Tariff, data.tariff_id)
    if not tariff:
        raise ValueError("Tariff not found")
    if not tariff.is_active:
        raise ValueError("Bu tarif faol emas")

    # Calculate actual paid amount at purchase time (financial integrity).
    p_full = float(tariff.price)
    discount = float(getattr(data, "discount_percent", 0.0) or 0.0)
    paid_amount = round(p_full * (1 - discount / 100), 2)
    payment_method = getattr(data, "payment_method", "CASH") or "CASH"

    today = today_local()
    payment_day = data.payment_date
    if payment_day is None:
        # Recording an old subscription should land in the month it was used,
        # not in today's revenue.  Normal/current purchases stay today.
        payment_day = data.start_date if data.start_date < today else today
    if payment_day > today:
        raise ValueError("To'lov sanasi kelajakda bo'lishi mumkin emas")
    # For a past day keep the current clock time (receipts show a time of day);
    # for today leave the model's default (exact now) untouched.
    created_at = (
        local_day_timestamp_utc(payment_day) if payment_day != today else None
    )

    requested_end = data.start_date + timedelta(days=max(1, tariff.duration_days) - 1)

    # Backfilling an already-finished period must not queue behind a current
    # subscription or reactivate an expired member.  Store it as history.
    if requested_end < today:
        overlap_res = await db.execute(
            select(Subscription.id).where(
                Subscription.member_id == data.member_id,
                Subscription.is_deleted == False,
                Subscription.start_date <= requested_end,
                Subscription.end_date >= data.start_date,
            ).limit(1)
        )
        if overlap_res.scalar_one_or_none():
            raise ValueError("Bu davr boshqa obuna bilan ustma-ust tushadi")
        historical = Subscription(
            id=str(uuid.uuid4()),
            member_id=data.member_id,
            tariff_id=data.tariff_id,
            start_date=data.start_date,
            end_date=requested_end,
            remaining_visits=tariff.visit_limit if tariff.type == TariffType.LIMITED_VISITS else None,
            is_active=False,
            discount_percent=discount,
            paid_amount=paid_amount,
            payment_method=payment_method,
            created_by_admin_id=admin_id,
        )
        if created_at is not None:
            historical.created_at = created_at
        db.add(historical)
        await db.commit()
        return historical

    # Subscription queuing — don't destroy remaining days on an existing sub.
    result = await db.execute(
        select(Subscription).where(
            and_(
                Subscription.member_id == data.member_id,
                Subscription.is_active == True,
                Subscription.is_deleted == False,
            )
        )
    )
    existing_subs = result.scalars().all()

    # Find the latest end_date among subscriptions that still grant access.
    # A subscription ending today is still valid today (dates are inclusive),
    # so the new one must start tomorrow instead of overlapping the last day.
    usable_subs = [
        old_sub for old_sub in existing_subs
        if old_sub.end_date >= today
        and (old_sub.remaining_visits is None or old_sub.remaining_visits > 0)
    ]
    latest_end = max((old_sub.end_date for old_sub in usable_subs), default=None)

    if latest_end is not None:
        # Member has remaining days — queue the new subscription after them.
        actual_start = max(data.start_date, latest_end + timedelta(days=1))
        # Do NOT deactivate old subs (they still have valid time).
    else:
        # Old subs already expired or have no visits left — replace them.
        actual_start = data.start_date
        for old_sub in existing_subs:
            old_sub.is_active = False

    # Dates are inclusive: a 30-day tariff starting today ends on day 30.
    end_date = actual_start + timedelta(days=max(1, tariff.duration_days) - 1)

    sub = Subscription(
        id=str(uuid.uuid4()),
        member_id=data.member_id,
        tariff_id=data.tariff_id,
        start_date=actual_start,
        end_date=end_date,
        remaining_visits=tariff.visit_limit if tariff.type == TariffType.LIMITED_VISITS else None,
        is_active=True,
        discount_percent=discount,
        paid_amount=paid_amount,
        payment_method=payment_method,
        created_by_admin_id=admin_id,
    )
    if created_at is not None:
        sub.created_at = created_at
    db.add(sub)
    await db.flush()

    # Paying for a subscription must not silently bypass a manual block or an
    # active freeze.  Otherwise the member becomes active only when access is
    # actually valid today (a future subscription stays queued).
    access_sub = await _current_access_subscription(db, data.member_id, today)
    has_freeze = await _has_current_freeze(db, data.member_id, today)
    if member.status not in (MemberStatus.BLOCKED, MemberStatus.FROZEN):
        member.status = MemberStatus.ACTIVE if access_sub and not has_freeze else MemberStatus.EXPIRED
    member.updated_at = datetime.now(timezone.utc)

    await db.commit()

    await _sync_member_device(db, member, access_sub)
    return sub


async def freeze_subscription(
    db: AsyncSession,
    subscription_id: str,
    data: FreezeCreate,
) -> Freeze:
    sub = await db.get(Subscription, subscription_id)
    if not sub or sub.is_deleted:
        raise ValueError("Subscription not found")
    if not sub.is_active:
        raise ValueError("Faqat faol obunani muzlatish mumkin")
    if sub.end_date < today_local():
        raise ValueError("Obuna muddati allaqachon tugagan")

    member = await db.get(Member, sub.member_id)
    if member and member.status == MemberStatus.BLOCKED:
        raise ValueError("Bloklangan mijozni muzlatish mumkin emas")

    today = today_local()
    if data.end_date < today:
        raise ValueError("Muzlatish tugash sanasi o'tgan bo'lishi mumkin emas")
    if data.start_date < sub.start_date:
        raise ValueError("Muzlatish obuna boshlanishidan oldin bo'lishi mumkin emas")
    if data.start_date > sub.end_date:
        raise ValueError("Muzlatish obuna muddati ichida bo'lishi kerak")

    overlap_res = await db.execute(
        select(Freeze.id).where(
            Freeze.subscription_id == subscription_id,
            Freeze.status == FreezeStatus.ACTIVE,
            Freeze.start_date <= data.end_date,
            Freeze.end_date >= data.start_date,
        ).limit(1)
    )
    if overlap_res.scalar_one_or_none():
        raise ValueError("Bu davr uchun muzlatish allaqachon mavjud")

    days = inclusive_days(data.start_date, data.end_date)
    freeze = Freeze(
        id=str(uuid.uuid4()),
        subscription_id=subscription_id,
        start_date=data.start_date,
        end_date=data.end_date,
        days_count=days,
        status=FreezeStatus.ACTIVE,
    )
    db.add(freeze)

    # Future freezes are scheduled: the member keeps access until the first
    # frozen day.  The scheduler activates them when that day arrives.
    if member and data.start_date <= today <= data.end_date:
        member.status = MemberStatus.FROZEN
        member.updated_at = datetime.now(timezone.utc)
        await _sync_member_device(db, member, None)

    await db.commit()
    return freeze


async def unfreeze_subscription(
    db: AsyncSession,
    freeze_id: str,
) -> Freeze:
    result = await db.execute(select(Freeze).where(Freeze.id == freeze_id))
    freeze = result.scalar_one_or_none()
    if not freeze:
        raise ValueError("Freeze not found")
    if freeze.status != FreezeStatus.ACTIVE:
        raise ValueError("Bu muzlatish allaqachon yakunlangan")

    today = today_local()
    if today <= freeze.start_date:
        # Future freeze, or one that only started today: no full day has been
        # lost, so the subscription must not be extended.
        actual_days = 0
    else:
        # Only fully elapsed frozen days are compensated.  Today is usable
        # again after an early unfreeze, so it is not counted.
        frozen_until = min(today - timedelta(days=1), freeze.end_date)
        actual_days = inclusive_days(freeze.start_date, frozen_until)
        if actual_days and freeze.end_date > frozen_until:
            freeze.end_date = frozen_until
    freeze.status = FreezeStatus.COMPLETED
    freeze.days_count = actual_days

    sub = await db.get(Subscription, freeze.subscription_id)
    if sub and actual_days:
        await extend_subscription_end(db, sub, actual_days)

    # Flush first: with autoflush=False the refresh query below would otherwise
    # still see this freeze as ACTIVE and keep the member frozen.
    await db.flush()
    if sub:
        await refresh_member_access(db, sub.member_id)

    await db.commit()
    return freeze


async def add_visits_to_subscription(
    db: AsyncSession,
    subscription_id: str,
    visits: int,
    admin_id: str,
    note: str = None,
) -> Subscription:
    from app.models.log import AccessLog, EventType, Direction

    sub = await db.get(Subscription, subscription_id)
    if not sub or sub.is_deleted:
        raise ValueError("Subscription not found")

    if sub.remaining_visits is None:
        raise ValueError("This is an unlimited visits subscription.")
    if sub.end_date < today_local():
        raise ValueError("Obuna muddati tugagan — avval muddatni uzaytiring")

    today = today_local()
    sub.remaining_visits += visits

    # If it was inactive because it hit 0 visits, and it's still before the end
    # date, reactivate it.  Flush first so the access refresh sees the new state
    # (sessions use autoflush=False).
    if not sub.is_active and sub.remaining_visits > 0 and sub.end_date >= today:
        sub.is_active = True

    await db.flush()
    await refresh_member_access(db, sub.member_id)

    # Log this action in the access log so it shows up in Audit Log.
    log_entry = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type=EventType.MANUAL_VISIT_ADD.value,
        member_id=sub.member_id,
        admin_on_duty_id=admin_id,
        note=f"Added {visits} visits manually. {note or ''}".strip(),
    )
    db.add(log_entry)

    await db.commit()
    return sub
