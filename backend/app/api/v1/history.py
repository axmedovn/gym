"""Business history from October 2026 onward.

Unlike the access-log journal (``/logs``), this endpoint is built from real
members, subscriptions and payments.  It lets the owner see every month's
revenue, new members, payments and active subscriptions without depending on
any hardware or turnstile events.
"""
from __future__ import annotations

import calendar
from collections import Counter
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.time import TASHKENT_TZ, ensure_utc, today_local
from app.models.member import Member
from app.models.subscription import Subscription

router = APIRouter(prefix="/history", tags=["History"])

# History starts from October 2026, as requested; if even older real data is
# ever imported, the range expands to include it automatically.
HISTORY_START = (2026, 10)

PAYMENT_METHOD_LABELS = {
    "CASH": "Naqd pul",
    "CARD": "Karta / Terminal",
    "CLICK": "Click",
    "PAYME": "Payme",
    "OTHER": "Boshqa",
}


def _month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def _parse_month(value: str) -> tuple[int, int]:
    try:
        year_s, month_s = value.split("-")
        year, month = int(year_s), int(month_s)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail="Oy formati YYYY-MM bo'lishi kerak")
    if not (2000 <= year <= 2100) or not (1 <= month <= 12):
        raise HTTPException(status_code=400, detail="Noto'g'ri oy")
    return year, month


def _local_dt(value: datetime) -> datetime:
    return ensure_utc(value).astimezone(TASHKENT_TZ)


@router.get("")
async def get_history(
    month: Optional[str] = Query(None, description="Selected month, YYYY-MM"),
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    today = today_local()
    current_key = (today.year, today.month)

    members = (await db.execute(
        select(Member)
        .where(Member.is_deleted == False)
        .order_by(Member.created_at.desc())
    )).scalars().all()

    subs = (await db.execute(
        select(Subscription)
        .options(
            selectinload(Subscription.tariff),
            selectinload(Subscription.member),
            selectinload(Subscription.created_by_admin),
        )
        .where(Subscription.is_deleted == False)
        .order_by(Subscription.created_at.desc())
    )).scalars().all()

    # Earliest month shown: October 2026 or earlier real data if present.
    start_candidates = [HISTORY_START]
    for member in members:
        if member.created_at:
            local = _local_dt(member.created_at)
            start_candidates.append((local.year, local.month))
    for sub in subs:
        if sub.created_at:
            local = _local_dt(sub.created_at)
            start_candidates.append((local.year, local.month))
    start_key = min(start_candidates)
    # Never show a range that starts after today.
    if start_key > current_key:
        start_key = current_key

    month_keys: list[tuple[int, int]] = []
    y, m = start_key
    while (y, m) <= current_key:
        month_keys.append((y, m))
        y, m = _shift_month(y, m, 1)

    selected_key = _parse_month(month) if month else current_key
    if selected_key not in month_keys:
        raise HTTPException(status_code=400, detail="Tanlangan oy mavjud emas")

    # Per-month aggregates from real created_at timestamps (Tashkent month).
    month_stats: dict[tuple[int, int], dict] = {}
    for key in month_keys:
        month_stats[key] = {
            "month": _month_key(*key),
            "revenue": 0.0,
            "payments_count": 0,
            "new_members": 0,
            "active_subscriptions": 0,
            "expiring_subscriptions": 0,
        }

    for sub in subs:
        if sub.created_at:
            local = _local_dt(sub.created_at)
            bucket = month_stats.get((local.year, local.month))
            if bucket is not None and sub.tariff:
                bucket["revenue"] = round(
                    bucket["revenue"] + float(sub.paid_amount or 0), 2
                )
                bucket["payments_count"] += 1

        for key in month_keys:
            y2, m2 = key
            first_day = date(y2, m2, 1)
            last_day = date(y2, m2, calendar.monthrange(y2, m2)[1])
            if sub.start_date <= last_day and sub.end_date >= first_day:
                month_stats[key]["active_subscriptions"] += 1
            if first_day <= sub.end_date <= last_day:
                month_stats[key]["expiring_subscriptions"] += 1

    for member in members:
        if member.created_at:
            local = _local_dt(member.created_at)
            bucket = month_stats.get((local.year, local.month))
            if bucket is not None:
                bucket["new_members"] += 1

    # First tariff ever bought by a member, used on the "new members" list.
    first_tariff_by_member: dict[str, str] = {}
    for sub in sorted(subs, key=lambda s: ensure_utc(s.created_at)):
        if sub.tariff and sub.member_id not in first_tariff_by_member:
            first_tariff_by_member[sub.member_id] = sub.tariff.name

    # Selected month detail.
    sel_y, sel_m = selected_key
    payments: list[dict] = []
    by_tariff: dict[str, dict] = {}
    by_payment_method: dict[str, dict] = {}

    for sub in subs:
        if not sub.created_at or not sub.tariff:
            continue
        local = _local_dt(sub.created_at)
        if (local.year, local.month) != selected_key:
            continue

        amount = round(float(sub.paid_amount or 0), 2)
        pm = (sub.payment_method or "CASH").upper()
        if pm not in PAYMENT_METHOD_LABELS:
            pm = "OTHER"
        member = sub.member
        member_name = member.full_name if member else "O'chirilgan mijoz"
        if member and getattr(member, "is_deleted", False):
            member_name += " (O'chirilgan)"
        admin_name = sub.created_by_admin.full_name if sub.created_by_admin else "Tizim"
        is_current = bool(
            sub.is_active
            and sub.start_date <= today <= sub.end_date
            and (sub.remaining_visits is None or sub.remaining_visits > 0)
        )
        payments.append({
            "id": sub.id,
            "receipt_no": f"INV-{local.strftime('%y%m')}-{sub.id[:6].upper()}",
            "member_id": sub.member_id,
            "member_name": member_name,
            "member_phone": member.phone if member else "—",
            "tariff_id": sub.tariff_id,
            "tariff_name": sub.tariff.name,
            "paid_amount": amount,
            "discount_percent": float(sub.discount_percent or 0),
            "payment_method": pm,
            "payment_method_label": PAYMENT_METHOD_LABELS[pm],
            "start_date": sub.start_date.isoformat(),
            "end_date": sub.end_date.isoformat(),
            "created_at": local.isoformat(),
            "is_current": is_current,
            "admin_name": admin_name,
        })

        t_bucket = by_tariff.setdefault(
            sub.tariff.name, {"name": sub.tariff.name, "count": 0, "revenue": 0.0}
        )
        t_bucket["count"] += 1
        t_bucket["revenue"] = round(t_bucket["revenue"] + amount, 2)

        pm_bucket = by_payment_method.setdefault(
            pm,
            {
                "method": pm,
                "label": PAYMENT_METHOD_LABELS[pm],
                "count": 0,
                "revenue": 0.0,
            },
        )
        pm_bucket["count"] += 1
        pm_bucket["revenue"] = round(pm_bucket["revenue"] + amount, 2)

    payments.sort(key=lambda item: item["created_at"], reverse=True)

    new_members: list[dict] = []
    for member in members:
        if not member.created_at:
            continue
        local = _local_dt(member.created_at)
        if (local.year, local.month) != selected_key:
            continue
        new_members.append({
            "id": member.id,
            "full_name": member.full_name,
            "phone": member.phone,
            "status": getattr(member.status, "value", member.status),
            "created_at": local.isoformat(),
            "tariff_name": first_tariff_by_member.get(member.id),
        })
    new_members.sort(key=lambda item: item["created_at"], reverse=True)

    status_counts = Counter(
        getattr(m.status, "value", m.status) for m in members
    )
    total_revenue = round(sum(m["revenue"] for m in month_stats.values()), 2)
    total_payments = sum(m["payments_count"] for m in month_stats.values())

    months = [month_stats[key] for key in month_keys]
    selected_stats = month_stats[selected_key]

    return {
        "start_month": _month_key(*start_key),
        "current_month": _month_key(*current_key),
        "selected_month": _month_key(*selected_key),
        "summary": {
            "total_members": len(members),
            "active_members_now": status_counts.get("ACTIVE", 0),
            "frozen_members_now": status_counts.get("FROZEN", 0),
            "expired_members_now": status_counts.get("EXPIRED", 0),
            "blocked_members_now": status_counts.get("BLOCKED", 0),
            "total_revenue": total_revenue,
            "total_payments": total_payments,
        },
        "months": months,
        "selected": {
            **selected_stats,
            "payments": payments,
            "new_members": new_members,
            "by_tariff": sorted(
                by_tariff.values(), key=lambda item: item["revenue"], reverse=True
            ),
            "by_payment_method": sorted(
                by_payment_method.values(), key=lambda item: item["revenue"], reverse=True
            ),
        },
    }
