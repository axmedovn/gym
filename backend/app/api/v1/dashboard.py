from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from datetime import date, timedelta
from typing import Optional
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.time import TASHKENT_TZ, ensure_utc, iso_utc, local_day_bounds_utc, today_local
from app.models.member import Member, MemberStatus
from app.models.log import AccessLog, Direction
from app.models.subscription import Subscription
from sqlalchemy.orm import selectinload

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

# The live feed is an attendance feed; subscription/member/tariff audit rows
# must not crowd out turnstile events before the row limit is applied.
_ACCESS_EVENT_TYPES = (
    "FACE_VERIFIED",
    "MANUAL_BUTTON",
    "DENIED_EXPIRED",
    "DENIED_UNKNOWN",
    "AUTO_CHECKOUT",
    "MANUAL_CHECKOUT",
)


@router.get("/stats")
async def get_dashboard_stats(db: AsyncSession = Depends(get_db), _: str = Depends(get_current_user_id)):
    today = today_local()
    today_start, tomorrow_start = local_day_bounds_utc(today)
    seven_days_start, _ = local_day_bounds_utc(today - timedelta(days=6))
    week_end = today + timedelta(days=6)

    # 1. Member stats
    m_res = await db.execute(
        select(Member.status, func.count(Member.id))
        .where(Member.is_deleted == False)
        .group_by(Member.status)
    )
    m_counts = {status: count for status, count in m_res.all()}
    total_members = sum(m_counts.values())
    active_members = m_counts.get(MemberStatus.ACTIVE, 0)
    frozen_members = m_counts.get(MemberStatus.FROZEN, 0)
    expired_members = m_counts.get(MemberStatus.EXPIRED, 0)
    blocked_members = m_counts.get(MemberStatus.BLOCKED, 0)

    # 2. Today's logs (Tashkent calendar day)
    today_in_res = await db.execute(
        select(func.count(AccessLog.id)).where(
            AccessLog.timestamp >= today_start,
            AccessLog.timestamp < tomorrow_start,
            AccessLog.event_type == "FACE_VERIFIED",
            AccessLog.direction == Direction.IN,
        )
    )
    today_in = today_in_res.scalar_one()

    today_manual_res = await db.execute(
        select(func.count(AccessLog.id)).where(
            AccessLog.timestamp >= today_start,
            AccessLog.timestamp < tomorrow_start,
            AccessLog.event_type == "MANUAL_BUTTON",
        )
    )
    today_manual = today_manual_res.scalar_one()

    # 3. Recent 7 turnstile events
    recent_logs_q = (
        select(AccessLog)
        .options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty))
        .where(AccessLog.event_type.in_(_ACCESS_EVENT_TYPES))
        .order_by(AccessLog.timestamp.desc())
        .limit(7)
    )
    recent_logs_res = await db.execute(recent_logs_q)
    recent_logs = []
    for log in recent_logs_res.scalars().all():
        member_name = None
        if log.member:
            member_name = log.member.full_name + (" (O'chirilgan)" if log.member.is_deleted else "")
        recent_logs.append({
            "id": log.id,
            "event_type": log.event_type,
            "timestamp": iso_utc(log.timestamp),
            "member_name": member_name,
            "admin_name": log.admin_on_duty.full_name if log.admin_on_duty else None,
            "snapshot_url": log.snapshot_url,
        })

    # 4. Last 7 local days check-ins
    chart_q = select(AccessLog.timestamp).where(
        AccessLog.timestamp >= seven_days_start,
        AccessLog.timestamp < tomorrow_start,
        AccessLog.event_type == "FACE_VERIFIED",
        AccessLog.direction == Direction.IN,
    )
    chart_res = await db.execute(chart_q)
    daily_counts = {
        (today - timedelta(days=offset)).isoformat(): 0
        for offset in range(6, -1, -1)
    }
    for ts in chart_res.scalars().all():
        local_ts = ensure_utc(ts).astimezone(TASHKENT_TZ)
        key = local_ts.date().isoformat()
        if key in daily_counts:
            daily_counts[key] += 1

    daily_data = [{"date": key, "checkIns": value} for key, value in sorted(daily_counts.items())]

    # 5. Expiring members (next 7 days, limit 5)
    exp_q = (
        select(Subscription)
        .options(selectinload(Subscription.member))
        .where(
            Subscription.is_active == True,
            Subscription.is_deleted == False,
            Subscription.start_date <= today,
            Subscription.end_date >= today,
            Subscription.end_date <= week_end,
        )
    )
    exp_res = await db.execute(exp_q)
    expiring = []
    seen_members: set[str] = set()
    for sub in exp_res.scalars().all():
        if sub.member and not sub.member.is_deleted and sub.member.id not in seen_members:
            seen_members.add(sub.member.id)
            expiring.append({
                "id": sub.member.id,
                "full_name": sub.member.full_name,
                "phone": sub.member.phone,
                "daysLeft": (sub.end_date - today).days,
            })
    expiring.sort(key=lambda x: x["daysLeft"])

    return {
        "stats": {
            "total": total_members,
            "active": active_members,
            "frozen": frozen_members,
            "expired": expired_members,
            "blocked": blocked_members,
            "todayIn": today_in,
            "todayManual": today_manual,
            "todayTotal": today_in + today_manual,
        },
        "recent_logs": recent_logs,
        "daily_data": daily_data,
        "expiring": expiring[:5],
    }


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """Shift a (year, month) pair without pulling in a date library."""
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


# A visit is a successful entry: face entry or a manual turnstile opening.
# Exits also use FACE_VERIFIED, so the direction check is mandatory.
_ENTRY_EVENT_FILTER = or_(
    and_(AccessLog.event_type == "FACE_VERIFIED", AccessLog.direction == Direction.IN),
    AccessLog.event_type == "MANUAL_BUTTON",
)


@router.get("/activity")
async def get_dashboard_activity(
    year: Optional[int] = None,
    month: Optional[int] = None,
    day: Optional[date] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    """Server-side chart aggregates.

    The dashboard renders a 12-month chart plus arbitrary past months/days.
    Fetching a fixed number of recent logs cuts history off for busy gyms, so
    these buckets are computed in SQL/Python over exact date ranges instead.
    """
    today = today_local()
    target_year = year if year is not None else today.year
    target_month = month if month is not None else today.month
    if not (2000 <= target_year <= 2100) or not (1 <= target_month <= 12):
        raise HTTPException(status_code=400, detail="Noto'g'ri yil yoki oy")

    # Last 12 calendar months, anchored to Tashkent "today".
    window_start_year, window_start_month = _shift_month(today.year, today.month, -11)
    window_start, _ = local_day_bounds_utc(date(window_start_year, window_start_month, 1))
    _, window_end = local_day_bounds_utc(today)

    monthly_rows = (await db.execute(
        select(AccessLog.timestamp).where(
            AccessLog.timestamp >= window_start,
            AccessLog.timestamp < window_end,
            _ENTRY_EVENT_FILTER,
        )
    )).scalars().all()
    monthly_counts: dict[tuple[int, int], int] = {}
    for ts in monthly_rows:
        local_ts = ensure_utc(ts).astimezone(TASHKENT_TZ)
        key = (local_ts.year, local_ts.month)
        monthly_counts[key] = monthly_counts.get(key, 0) + 1

    new_member_rows = (await db.execute(
        select(Member.created_at).where(
            Member.created_at >= window_start,
            Member.created_at < window_end,
            Member.is_deleted == False,
        )
    )).scalars().all()
    new_member_counts: dict[tuple[int, int], int] = {}
    for ts in new_member_rows:
        local_ts = ensure_utc(ts).astimezone(TASHKENT_TZ)
        key = (local_ts.year, local_ts.month)
        new_member_counts[key] = new_member_counts.get(key, 0) + 1

    monthly = []
    for offset in range(-11, 1):
        y, m = _shift_month(today.year, today.month, offset)
        monthly.append({
            "year": y,
            "month": m,
            "checkIns": monthly_counts.get((y, m), 0),
            "newMembers": new_member_counts.get((y, m), 0),
        })

    # Daily counts for the requested month.
    month_start = date(target_year, target_month, 1)
    next_year, next_month = _shift_month(target_year, target_month, 1)
    next_month_start = date(next_year, next_month, 1)
    daily_start, _ = local_day_bounds_utc(month_start)
    _, daily_end = local_day_bounds_utc(next_month_start)
    daily_rows = (await db.execute(
        select(AccessLog.timestamp).where(
            AccessLog.timestamp >= daily_start,
            AccessLog.timestamp < daily_end,
            _ENTRY_EVENT_FILTER,
        )
    )).scalars().all()
    days_in_month = (next_month_start - month_start).days
    daily_counts = [0] * days_in_month
    for ts in daily_rows:
        local_ts = ensure_utc(ts).astimezone(TASHKENT_TZ)
        index = local_ts.day - 1
        if 0 <= index < days_in_month:
            daily_counts[index] += 1

    # Hourly counts for the requested day (defaults to today in Tashkent).
    target_day = day or today
    hourly_start, hourly_end = local_day_bounds_utc(target_day)
    hourly_rows = (await db.execute(
        select(AccessLog.timestamp).where(
            AccessLog.timestamp >= hourly_start,
            AccessLog.timestamp < hourly_end,
            _ENTRY_EVENT_FILTER,
        )
    )).scalars().all()
    hourly_counts = [0] * 24
    for ts in hourly_rows:
        local_ts = ensure_utc(ts).astimezone(TASHKENT_TZ)
        hourly_counts[local_ts.hour] += 1

    return {
        "monthly": monthly,
        "daily": {
            "year": target_year,
            "month": target_month,
            "counts": daily_counts,
        },
        "hourly": {
            "date": target_day.isoformat(),
            "counts": hourly_counts,
        },
    }
