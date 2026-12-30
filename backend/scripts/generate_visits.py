"""Generate realistic gym visits (FACE_VERIFIED IN/OUT pairs) for the seeded history.

The customer/subscription generator creates members and payments but no
turnstile traffic, so the dashboard charts and visit counters stay at zero.
This script adds coherent attendance on top of the existing data:

* Only dates covered by a non-deleted subscription are used, and freeze dates
  are skipped.
* ``LIMITED_VISITS`` subscriptions get exactly ``visit_limit - remaining_visits``
  entries (capped by the days available; when an active subscription started
  only days ago its ``remaining_visits`` is adjusted to match the generated
  history, never reaching zero so the member stays ACTIVE).
* Unlimited subscriptions (monthly, daily, Staff VIP) get realistic attendance
  with weekday/evening peaks, shorter Sunday traffic and sessions of 35-120
  minutes.
* Every entry has a matching exit on the same day.  Today's visits stop before
  the current Tashkent time, so no future timestamps are written.

Dry-run by default; ``--apply`` takes a full JSON backup first and commits only
after consistency validation::

    python -m scripts.generate_visits            # preview, rollback
    python -m scripts.generate_visits --apply    # backup + write
"""
from __future__ import annotations

import argparse
import asyncio
import random
import sys
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from scripts.backup_database import collect_backup, load_database_env, write_backup

SEED = 20261230
HISTORY_START = date(2026, 10, 1)
DEVICE_ID = "HIK-ENTRANCE-01"

# Gym opening hours 06:00-21:59; morning and evening peaks.
VISIT_HOURS = list(range(6, 22))
VISIT_HOUR_WEIGHTS = [2, 5, 9, 7, 5, 4, 4, 4, 4, 4, 5, 6, 8, 10, 11, 8]


def _day_weight(day: date) -> float:
    weekday = day.weekday()  # Mon=0 .. Sun=6
    weekday_factor = {
        0: 1.0, 1: 1.0, 2: 1.0, 3: 1.0, 4: 0.95, 5: 1.05, 6: 0.70,
    }[weekday]
    month_factor = {10: 0.92, 11: 1.0, 12: 1.06}.get(day.month, 1.0)
    return weekday_factor * month_factor


def _pick_session(
    rng: random.Random,
    day: date,
    earliest_local: datetime,
    now_local: datetime,
) -> tuple[datetime, datetime] | None:
    """Return (entry, exit) aware Tashkent datetimes, or None if no room today."""
    from app.core.time import TASHKENT_TZ

    hours = VISIT_HOURS
    weights = VISIT_HOUR_WEIGHTS
    if day == now_local.date():
        latest_entry = now_local - timedelta(minutes=45)
        feasible = [
            (h, w) for h, w in zip(VISIT_HOURS, VISIT_HOUR_WEIGHTS)
            if datetime.combine(day, time(h, 0), tzinfo=TASHKENT_TZ) <= latest_entry
        ]
        if not feasible:
            return None
        hours = [h for h, _ in feasible]
        weights = [w for _, w in feasible]

    for _ in range(30):
        hour = rng.choices(hours, weights=weights, k=1)[0]
        entry = datetime(
            day.year, day.month, day.day,
            hour, rng.randint(0, 59), rng.randint(0, 59),
            tzinfo=TASHKENT_TZ,
        )
        if entry <= earliest_local + timedelta(minutes=5):
            continue
        duration = int(round(rng.triangular(35, 110, 65)))
        exit_ = entry + timedelta(minutes=duration, seconds=rng.randint(0, 59))
        if exit_ > now_local - timedelta(minutes=1):
            continue
        if exit_.date() != day:
            continue
        return entry, exit_
    return None


def _make_log(
    *,
    timestamp: datetime,
    direction: str,
    member_id: str,
    event_type: str = "FACE_VERIFIED",
    device_id: str = DEVICE_ID,
):
    from app.models.log import AccessLog, Direction

    return AccessLog(
        id=str(uuid.uuid4()),
        timestamp=timestamp.astimezone(timezone.utc),
        direction=Direction(direction),
        device_id=device_id,
        event_type=event_type,
        member_id=member_id,
        admin_on_duty_id=None,
        snapshot_url=None,
        note=None,
    )


def _freeze_dates(sub) -> set[date]:
    dates: set[date] = set()
    for freeze in getattr(sub, "freezes", []) or []:
        cursor = freeze.start_date
        while cursor <= freeze.end_date:
            dates.add(cursor)
            cursor += timedelta(days=1)
    return dates


def _history_window(
    sub,
    *,
    today: date,
    member_created_local: datetime,
) -> list[date]:
    start = max(sub.start_date, HISTORY_START)
    end = min(sub.end_date, today)
    if end < start:
        return []
    frozen = _freeze_dates(sub)
    member_join_day = member_created_local.date()
    created_local = _as_local(sub.created_at)
    if created_local.date() < start:
        # Subscription bought before its start date (renewal in advance).
        pass
    sub_created_local = _as_local(sub.created_at)
    first_day = max(start, member_join_day)
    days: list[date] = []
    cursor = first_day
    while cursor <= end:
        if cursor not in frozen:
            # On the creation day there must be room for a 35+ minute session
            # after the purchase (and after the member was registered).
            if cursor == sub_created_local.date() and sub_created_local.hour >= 21:
                cursor += timedelta(days=1)
                continue
            if cursor == member_join_day and max(member_created_local, sub_created_local).hour >= 21:
                cursor += timedelta(days=1)
                continue
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


def _as_local(value: datetime) -> datetime:
    from app.core.time import TASHKENT_TZ, ensure_utc

    return ensure_utc(value).astimezone(TASHKENT_TZ)


def _pick_limited_days(
    rng: random.Random,
    days: list[date],
    count: int,
) -> list[date]:
    if count <= 0:
        return []
    if count >= len(days):
        return list(days)
    # Weighted sampling without replacement (Efraimidis-Spirakis keys).
    scored = [(rng.random() ** (1.0 / mk), idx, day) for idx, day in enumerate(days) for mk in [_day_weight(day)]]
    scored.sort(reverse=True)
    chosen = sorted(day for _, _, day in scored[:count])
    return chosen


def _month_key(value: datetime) -> str:
    from app.core.time import TASHKENT_TZ

    return value.astimezone(TASHKENT_TZ).strftime("%Y-%m")


async def _validate(db, *, now_utc: datetime, visit_count: int) -> tuple[list[str], dict]:
    from sqlalchemy.orm import selectinload as _sl

    from app.core.time import TASHKENT_TZ, ensure_utc
    from app.models.log import AccessLog

    errors: list[str] = []
    face_logs = (await db.execute(
        select(AccessLog)
        .where(AccessLog.event_type == "FACE_VERIFIED")
        .order_by(AccessLog.member_id, AccessLog.timestamp)
    )).scalars().all()

    if len(face_logs) != visit_count * 2:
        errors.append(
            f"FACE_VERIFIED yozuvlari mos emas: {len(face_logs)} != {visit_count * 2}"
        )

    by_member: dict[str, list] = defaultdict(list)
    monthly: Counter[str] = Counter()
    today_entries = 0
    today_local = now_utc.astimezone(TASHKENT_TZ).date()
    for log in face_logs:
        ts = ensure_utc(log.timestamp)
        if ts > now_utc + timedelta(seconds=5):
            errors.append(f"Kelajakdagi tashrif: {log.id}")
        by_member[log.member_id].append(log)
        if log.direction.value == "IN":
            monthly[_month_key(ts)] += 1
            if ts.astimezone(TASHKENT_TZ).date() == today_local:
                today_entries += 1

    for member_id, rows in by_member.items():
        rows.sort(key=lambda x: ensure_utc(x.timestamp))
        pending_in = None
        for log in rows:
            direction = log.direction.value
            if direction == "IN":
                if pending_in is not None:
                    errors.append(f"Chiqmagan tashrif: {member_id} {pending_in.id}")
                pending_in = log
            elif direction == "OUT":
                if pending_in is None:
                    errors.append(f"Kirishsiz chiqish: {log.id}")
                    continue
                delta = (ensure_utc(log.timestamp) - ensure_utc(pending_in.timestamp)).total_seconds()
                if not (10 * 60 <= delta <= 3 * 3600):
                    errors.append(
                        f"Tashrif davomiyligi noto'g'ri: {member_id} {delta:.0f}s"
                    )
                if ensure_utc(log.timestamp).astimezone(TASHKENT_TZ).date() != ensure_utc(pending_in.timestamp).astimezone(TASHKENT_TZ).date():
                    errors.append(f"Tashrif bir kunda tugamagan: {member_id}")
                pending_in = None
            else:
                errors.append(f"Noto'g'ri yo'nalish: {log.id}")
        if pending_in is not None:
            errors.append(f"Ochiq qolgan tashrif: {member_id} {pending_in.id}")

    if visit_count <= 0:
        errors.append("Tashriflar yaratilmadi")
    for key in ("2026-10", "2026-11", "2026-12"):
        if monthly.get(key, 0) <= 0:
            errors.append(f"{key}: tashrif yo'q")

    # No visits while a member is currently inside and no future state should
    # be claimed; all IN logs are paired with an OUT above.
    report = {
        "visits": visit_count,
        "entries_by_month": dict(sorted(monthly.items())),
        "today_entries": today_entries,
        "members_with_visits": len(by_member),
        "total_logs": len(face_logs),
    }
    return errors, report


def _print_report(report: dict, remaining_updates: int, visits_by_tariff: Counter) -> None:
    print("\n=== TASHRIFLAR XULOSASI ===")
    print(f"Tashriflar (IN/OUT juftliklari): {report['visits']} ta")
    print(f"FACE_VERIFIED jurnal yozuvlari: {report['total_logs']} ta")
    print(f"Tashrifi bor mijozlar: {report['members_with_visits']} ta")
    print(f"Bugungi tashriflar: {report['today_entries']} ta")
    print("Oylar bo'yicha kirishlar:")
    for key, value in report["entries_by_month"].items():
        print(f"  {key}: {value} ta")
    print("Tariflar bo'yicha tashriflar:")
    for name, value in sorted(visits_by_tariff.items(), key=lambda x: -x[1]):
        print(f"  {name}: {value} ta")
    print(f"Faol cheklangan obunalarda qolgan tashrif tuzatildi: {remaining_updates} ta")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Generate realistic gym visits")
    parser.add_argument("--apply", action="store_true", help="Actually write to the database")
    parser.add_argument(
        "--backup-dir",
        default=str(Path(__file__).resolve().parents[2] / "backups"),
        help="Folder for the automatic pre-apply backup",
    )
    args = parser.parse_args()

    load_database_env()
    import os

    os.chdir(Path(__file__).resolve().parents[1])

    import app.models  # noqa: F401
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal, engine
    from app.core.time import TASHKENT_TZ, ensure_utc, today_local
    from app.models.log import AccessLog
    from app.models.member import Member
    from app.models.subscription import Subscription
    from app.models.tariff import TariffType

    if settings.DATABASE_URL.startswith("sqlite"):
        from app.core.database import Base

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(TASHKENT_TZ)
    today = today_local()

    if args.apply:
        print("Yozishdan oldin to'liq zaxira nusxa olinmoqda...")
        backup_dump = await collect_backup(engine, settings.DATABASE_URL)
        backup_path = write_backup(backup_dump, args.backup_dir)
        print("Zaxira saqlandi:", backup_path)

    rng = random.Random(SEED)
    new_logs: list[AccessLog] = []
    visits_by_tariff: Counter[str] = Counter()
    remaining_updates = 0
    visit_count = 0
    started_members: set[str] = set()
    used_member_days: set[tuple[str, date]] = set()

    async with AsyncSessionLocal() as db:
        existing_face = (await db.execute(
            select(func.count(AccessLog.id)).where(AccessLog.event_type == "FACE_VERIFIED")
        )).scalar_one()
        if existing_face:
            print(
                f"XATO: Bazada allaqachon {existing_face} ta FACE_VERIFIED yozuvi bor. "
                "Qayta yaratish uchun avval ularni tozalash kerak."
            )
            await engine.dispose()
            return 3

        members = (await db.execute(
            select(Member)
            .options(
                selectinload(Member.subscriptions).selectinload(Subscription.tariff),
                selectinload(Member.subscriptions).selectinload(Subscription.freezes),
            )
            .where(Member.is_deleted == False)
            .order_by(Member.created_at)
        )).scalars().all()

        # One stable "activity level" per member: regulars vs casual visitors.
        member_factor = {
            m.id: 0.55 + random.Random(f"{SEED}:{m.id}").random() * 0.85
            for m in members
        }

        for member in members:
            member_created_local = _as_local(member.created_at)
            subs = sorted(
                [s for s in member.subscriptions if not s.is_deleted],
                key=lambda s: (s.start_date, ensure_utc(s.created_at)),
            )
            for sub in subs:
                tariff = sub.tariff
                if not tariff:
                    continue
                days = _history_window(
                    sub, today=today, member_created_local=member_created_local,
                )
                if not days:
                    continue
                earliest_base = max(member_created_local, _as_local(sub.created_at))

                if tariff.type == TariffType.LIMITED_VISITS:
                    limit = int(tariff.visit_limit or 0)
                    remaining = int(sub.remaining_visits or 0)
                    currently_usable = (
                        sub.is_active
                        and sub.end_date >= today
                        and sub.start_date <= today
                        and remaining > 0
                    )
                    target = max(0, limit - remaining)
                    if currently_usable:
                        target = min(target, limit - 1)
                    # Also leave room for the remaining valid days of the
                    # subscription when it started just a few days ago.
                    target = min(target, len(days))
                    chosen_days = _pick_limited_days(rng, days, target)
                    generated = 0
                    for day in chosen_days:
                        if (member.id, day) in used_member_days:
                            continue
                        earliest = earliest_base if day == earliest_base.date() else datetime.combine(day, time(0, 0), tzinfo=TASHKENT_TZ)
                        session = _pick_session(rng, day, earliest, now_local)
                        if not session:
                            continue
                        entry, exit_ = session
                        new_logs.append(_make_log(timestamp=entry, direction="IN", member_id=member.id))
                        new_logs.append(_make_log(timestamp=exit_, direction="OUT", member_id=member.id))
                        used_member_days.add((member.id, day))
                        generated += 1
                        visits_by_tariff[tariff.name] += 1
                    visit_count += generated
                    if generated:
                        started_members.add(member.id)
                    if currently_usable:
                        new_remaining = limit - generated
                        if new_remaining != remaining:
                            sub.remaining_visits = new_remaining
                            remaining_updates += 1
                    continue

                # Unlimited tariffs: Monthly / Daily / Staff VIP.
                duration = int(tariff.duration_days or 1)
                if duration <= 1:
                    base_prob = 0.88
                elif duration >= 365:
                    base_prob = 0.46
                else:
                    base_prob = 0.30
                for day in days:
                    if (member.id, day) in used_member_days:
                        continue
                    chance = base_prob * member_factor[member.id] * _day_weight(day)
                    if rng.random() >= chance:
                        continue
                    earliest = earliest_base if day == earliest_base.date() else datetime.combine(day, time(0, 0), tzinfo=TASHKENT_TZ)
                    session = _pick_session(rng, day, earliest, now_local)
                    if not session:
                        continue
                    entry, exit_ = session
                    new_logs.append(_make_log(timestamp=entry, direction="IN", member_id=member.id))
                    new_logs.append(_make_log(timestamp=exit_, direction="OUT", member_id=member.id))
                    used_member_days.add((member.id, day))
                    visits_by_tariff[tariff.name] += 1
                    visit_count += 1
                    started_members.add(member.id)

        db.add_all(new_logs)
        await db.flush()

        # Make sure adding logs did not break the existing member/subscription
        # invariants (active subscriptions must keep at least one visit left).
        from app.models.member import MemberStatus

        for member in members:
            if member.status == MemberStatus.ACTIVE:
                usable = [
                    s for s in member.subscriptions
                    if not s.is_deleted
                    and s.is_active
                    and s.start_date <= today <= s.end_date
                    and (s.remaining_visits is None or s.remaining_visits > 0)
                ]
                if not usable:
                    print(f"XATO: Faol mijozda yaroqli obuna qolmadi: {member.full_name}")
                    await db.rollback()
                    await engine.dispose()
                    return 1
            for s in member.subscriptions:
                if s.tariff and s.tariff.type == TariffType.LIMITED_VISITS:
                    if s.remaining_visits is not None and s.remaining_visits < 0:
                        print(f"XATO: Qolgan tashrif manfiy: {s.id}")
                        await db.rollback()
                        await engine.dispose()
                        return 1

        errors, report = await _validate(db, now_utc=now_utc, visit_count=visit_count)
        _print_report(report, remaining_updates, visits_by_tariff)
        if errors:
            print("\nVALIDATSIYA XATOLARI:")
            for err in errors[:30]:
                print("  -", err)
            if len(errors) > 30:
                print(f"  ... yana {len(errors) - 30} ta xato")
            await db.rollback()
            print("\nO'zgarishlar bekor qilindi (rollback).")
            await engine.dispose()
            return 1

        if args.apply:
            await db.commit()
            print("\nBAJARILDI: tashriflar bazaga yozildi va tekshiruvdan o'tdi.")
        else:
            await db.rollback()
            print("\nDRY-RUN: hammasi tekshirildi, o'zgarishlar rollback qilindi.")
            print("Yozish uchun: python -m scripts.generate_visits --apply")

    await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
