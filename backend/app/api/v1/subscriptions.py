from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.models.log import AccessLog, Direction
from app.models.subscription import Subscription, Freeze, FreezeStatus
from app.models.tariff import Tariff, TariffType
from app.schemas.subscription import SubscriptionCreate, SubscriptionResponse, FreezeCreate, FreezeResponse, AddVisitsCreate
from app.services.subscription_service import (
    create_subscription,
    freeze_subscription,
    unfreeze_subscription,
    add_visits_to_subscription,
    refresh_member_access,
)
from app.api.v1.websocket import manager as ws_manager
from app.core.time import local_date_of, local_day_timestamp_utc, today_local
import uuid
from datetime import datetime, timedelta, timezone

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


async def _add_log(db: AsyncSession, event_type: str, member_id: str, admin_id: str, note: str):
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type=event_type,
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note=note,
    )
    db.add(log)
    # NOTE: caller is responsible for db.commit()


def _enrich(sub: Subscription) -> SubscriptionResponse:
    res = SubscriptionResponse.model_validate(sub)
    if sub.tariff:
        res.tariff_name = sub.tariff.name
        res.tariff_price = str(sub.tariff.price)
    if sub.created_by_admin:
        res.created_by_admin_name = sub.created_by_admin.full_name
    return res


@router.get("", response_model=list[SubscriptionResponse])
async def list_all_subscriptions(db: AsyncSession = Depends(get_db), _: str = Depends(get_current_user_id)):
    q = (
        select(Subscription)
        .options(selectinload(Subscription.tariff), selectinload(Subscription.created_by_admin))
        .where(Subscription.is_deleted == False)
        .order_by(Subscription.created_at.desc())
    )
    result = await db.execute(q)
    return [_enrich(s) for s in result.scalars().all()]

@router.get("/member/{member_id}", response_model=list[SubscriptionResponse])
async def list_member_subscriptions(member_id: str, db: AsyncSession = Depends(get_db), _: str = Depends(get_current_user_id)):
    q = (
        select(Subscription)
        .options(selectinload(Subscription.tariff), selectinload(Subscription.created_by_admin))
        .where(Subscription.member_id == member_id, Subscription.is_deleted == False)
        .order_by(Subscription.created_at.desc())
    )
    result = await db.execute(q)
    return [_enrich(s) for s in result.scalars().all()]


@router.post("", response_model=SubscriptionResponse, status_code=201)
async def add_subscription(data: SubscriptionCreate, db: AsyncSession = Depends(get_db), admin_id: str = Depends(get_current_user_id)):
    try:
        sub = await create_subscription(db, data, admin_id)
        tariff = await db.get(Tariff, sub.tariff_id)
        tariff_name = tariff.name if tariff else sub.tariff_id
        await _add_log(db, "SUBSCRIPTION_CREATED", sub.member_id, admin_id, note=f"Yangi obuna: {tariff_name}")
        
        # Load relations for response
        q = (
            select(Subscription)
            .options(selectinload(Subscription.tariff), selectinload(Subscription.created_by_admin))
            .where(Subscription.id == sub.id)
        )
        result = await db.execute(q)
        enriched = _enrich(result.scalar_one())

        # Real-time WebSocket financial broadcast
        await ws_manager.broadcast({
            "type": "subscription_created",
            "subscription_id": sub.id,
            "tariff_name": tariff_name,
            "paid_amount": float(sub.paid_amount),
            "payment_method": sub.payment_method,
            "member_id": sub.member_id,
            "created_by_admin": enriched.created_by_admin_name or "Admin",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        return enriched
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{subscription_id}", status_code=204)
async def delete_subscription(subscription_id: str, db: AsyncSession = Depends(get_db), admin_id: str = Depends(get_current_user_id)):
    sub = await db.get(Subscription, subscription_id)
    if not sub or sub.is_deleted:
        raise HTTPException(status_code=404, detail="Subscription not found")

    tariff = await db.get(Tariff, sub.tariff_id)
    tariff_name = tariff.name if tariff else sub.tariff_id
    member_id = sub.member_id
    was_active = sub.is_active

    # Soft delete — keep the record for financial audit.
    sub.is_deleted = True
    sub.deleted_at = datetime.now(timezone.utc)
    sub.deleted_by_admin_id = admin_id
    sub.is_active = False

    # An ongoing freeze belongs to this subscription; close it without
    # extending a subscription that no longer exists.
    freezes_res = await db.execute(
        select(Freeze).where(
            Freeze.subscription_id == subscription_id,
            Freeze.status == FreezeStatus.ACTIVE,
        )
    )
    for freeze in freezes_res.scalars().all():
        freeze.status = FreezeStatus.COMPLETED

    await db.flush()

    # If the deleted sub was active, recalculate access from any remaining
    # current subscription (future/queued subscriptions do not grant access).
    if was_active:
        await refresh_member_access(db, member_id)

    await _add_log(db, "SUBSCRIPTION_DELETED", member_id, admin_id, note=f"Obuna o'chirildi (arxivda saqlanadi): {tariff_name}")
    await db.commit()

    # Real-time WebSocket financial broadcast
    await ws_manager.broadcast({
        "type": "subscription_cancelled",
        "subscription_id": subscription_id,
        "member_id": member_id,
        "tariff_name": tariff_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@router.post("/{subscription_id}/freeze", response_model=FreezeResponse)
async def freeze(subscription_id: str, data: FreezeCreate, db: AsyncSession = Depends(get_db), admin_id: str = Depends(get_current_user_id)):
    try:
        sub = await db.get(Subscription, subscription_id)
        if not sub or sub.is_deleted:
            raise HTTPException(status_code=404, detail="Subscription not found")
        if not sub.is_active:
            raise HTTPException(status_code=400, detail="Faqat faol obunani muzlatish mumkin")
        if data.start_date < today_local():
            raise HTTPException(status_code=400, detail="Muzlatish o'tgan sanadan boshlanishi mumkin emas")
        # Validate: freeze end_date must not exceed subscription end_date
        if data.end_date > sub.end_date:
            raise HTTPException(status_code=400, detail=f"Muzlatish sanasi obuna tugash sanasidan ({sub.end_date}) o'tib ketmasligi kerak")
        # Non-overlapping future freezes are allowed; freeze_subscription()
        # rejects only an actually overlapping ACTIVE freeze below.
        member_id = sub.member_id
        tariff = await db.get(Tariff, sub.tariff_id) if sub else None
        tariff_name = tariff.name if tariff else ""
        frz = await freeze_subscription(db, subscription_id, data)
        await db.commit()
        await _add_log(db, "SUBSCRIPTION_FROZEN", member_id, admin_id,
                       note=f"Obuna muzlatildi: {tariff_name} ({data.start_date} - {data.end_date})")
        return FreezeResponse.model_validate(frz)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/freeze/{freeze_id}/unfreeze", response_model=FreezeResponse)
async def unfreeze(freeze_id: str, db: AsyncSession = Depends(get_db), admin_id: str = Depends(get_current_user_id)):
    try:
        frz = await unfreeze_subscription(db, freeze_id)
        await db.commit()
        sub = await db.get(Subscription, frz.subscription_id)
        member_id = sub.member_id if sub else None
        tariff = await db.get(Tariff, sub.tariff_id) if sub else None
        tariff_name = tariff.name if tariff else ""
        await _add_log(db, "SUBSCRIPTION_UNFROZEN", member_id, admin_id,
                       note=f"Muzlatish bekor qilindi: {tariff_name}")
        return FreezeResponse.model_validate(frz)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{subscription_id}/add-visits", response_model=SubscriptionResponse)
async def add_visits(subscription_id: str, data: AddVisitsCreate, db: AsyncSession = Depends(get_db), admin_id: str = Depends(get_current_user_id)):
    try:
        sub = await add_visits_to_subscription(db, subscription_id, data.visits, admin_id, data.note)
        await db.commit()
        q = (
            select(Subscription)
            .options(selectinload(Subscription.tariff), selectinload(Subscription.created_by_admin))
            .where(Subscription.id == sub.id)
        )
        result = await db.execute(q)
        enriched = _enrich(result.scalar_one())
        await ws_manager.broadcast({
            "type": "visits_added",
            "subscription_id": subscription_id,
            "visits": data.visits,
            "member_id": sub.member_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return enriched
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{subscription_id}", response_model=SubscriptionResponse)
async def update_subscription(subscription_id: str, data: SubscriptionCreate, db: AsyncSession = Depends(get_db), admin_id: str = Depends(get_current_user_id)):
    sub = await db.get(Subscription, subscription_id)
    if not sub or sub.is_deleted:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if data.member_id != sub.member_id:
        raise HTTPException(status_code=400, detail="Obunaning mijozini o'zgartirish mumkin emas")

    tariff = await db.get(Tariff, data.tariff_id)
    if not tariff:
        raise HTTPException(status_code=400, detail="Tariff not found")
    # Editing dates/payment of an existing subscription must keep working even
    # after its tariff was archived; switching to a different archived tariff
    # is still rejected.
    if not tariff.is_active and data.tariff_id != sub.tariff_id:
        raise HTTPException(status_code=400, detail="Bu tarif faol emas")

    # Freeze days that were already added to this subscription must survive an
    # edit: recomputing end_date from the tariff alone would silently remove
    # the compensation for frozen days.
    freeze_res = await db.execute(
        select(Freeze).where(
            Freeze.subscription_id == subscription_id,
            Freeze.status == FreezeStatus.COMPLETED,
        )
    )
    extended_days = sum(int(frz.days_count or 0) for frz in freeze_res.scalars().all())

    new_end = data.start_date + timedelta(
        days=max(1, tariff.duration_days) - 1 + extended_days
    )

    # An edited subscription must not overlap another active subscription of
    # the same member — overlapping paid periods make access/deduction
    # ambiguous.  Check even when the edited row is currently inactive: it may
    # be an expired/future row that this edit reactivates.
    overlap_res = await db.execute(
        select(Subscription.id).where(
            Subscription.member_id == sub.member_id,
            Subscription.id != sub.id,
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Subscription.start_date <= new_end,
            Subscription.end_date >= data.start_date,
        ).limit(1)
    )
    if overlap_res.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="Bu davr boshqa faol obuna bilan ustma-ust tushadi",
        )

    today = today_local()
    if data.payment_date is not None:
        if data.payment_date > today:
            raise HTTPException(status_code=400, detail="To'lov sanasi kelajakda bo'lishi mumkin emas")
        # Only move the payment timestamp when the receipt date actually
        # changes; otherwise keep the recorded time of day intact.
        if local_date_of(sub.created_at) != data.payment_date:
            sub.created_at = local_day_timestamp_utc(data.payment_date)

    old_tariff_id = sub.tariff_id
    sub.tariff_id = data.tariff_id
    sub.start_date = data.start_date
    sub.end_date = new_end
    # The edit form can correct the payment method; paid_amount itself is
    # intentionally preserved because it records money actually received.
    sub.payment_method = data.payment_method

    # If the tariff changed, reset the visit balance to the new tariff's limit.
    if old_tariff_id != data.tariff_id:
        if tariff.type == TariffType.LIMITED_VISITS:
            sub.remaining_visits = tariff.visit_limit
        else:
            sub.remaining_visits = None

    # Editing an expired subscription so that its new period covers today is a
    # renewal: reactivate it (unless it has no visits left).  Without this the
    # dates move but the member and terminal stay EXPIRED forever.
    if not sub.is_active and not sub.is_deleted:
        today = today_local()
        has_visits = sub.remaining_visits is None or sub.remaining_visits > 0
        if sub.start_date <= today <= sub.end_date and has_visits:
            sub.is_active = True

    await db.flush()

    # Dates may have moved; recalculate status and terminal access.
    if sub.is_active:
        await refresh_member_access(db, sub.member_id)

    await _add_log(db, "SUBSCRIPTION_UPDATED", sub.member_id, admin_id,
                   note=f"Obuna tahrirlandi: yangi tariff -> {tariff.name}")
    await db.commit()

    q = (
        select(Subscription)
        .options(selectinload(Subscription.tariff), selectinload(Subscription.created_by_admin))
        .where(Subscription.id == sub.id)
    )
    result = await db.execute(q)
    return _enrich(result.scalar_one())
