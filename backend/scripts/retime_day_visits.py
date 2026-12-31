"""Retiming one day's simulated visits so the hourly chart covers the whole day.

The original history generator only picked hours that were already in the past
when it ran, so the day it was executed on (2026-12-30) ended up with all its
visits between 06:00 and 10:30 and an empty evening.  This script retimes the
existing IN/OUT pairs of a given day across the full opening-hours profile,
preserving member, duration, device and direction.

Dry-run by default; ``--apply`` takes a full backup first::

    python -m scripts.retime_day_visits --date 2026-12-30
    python -m scripts.retime_day_visits --date 2026-12-30 --apply
"""
from __future__ import annotations

import argparse
import asyncio
import random
import sys
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from scripts.backup_database import collect_backup, load_database_env, write_backup

SEED = 20261230
VISIT_HOURS = list(range(6, 22))
# Clear morning (07-09) and evening (18-20) peaks with a quiet midday.
HOUR_WEIGHTS = [1, 6, 11, 8, 4, 2, 1, 1, 2, 3, 5, 8, 12, 15, 14, 7]


def allocate_hours(count: int) -> list[int]:
    """Apportion ``count`` visits across opening hours by weight."""
    if count <= 0:
        return []
    total = sum(HOUR_WEIGHTS)
    quotas = [count * w / total for w in HOUR_WEIGHTS]
    base = [int(q) for q in quotas]
    remainder = count - sum(base)
    order = sorted(range(len(quotas)), key=lambda i: (-(quotas[i] - base[i]), i))
    for i in order[:remainder]:
        base[i] += 1
    slots: list[int] = []
    for hour, qty in zip(VISIT_HOURS, base):
        slots.extend([hour] * qty)
    return slots


def _hourly(entries: list[datetime]) -> dict[int, int]:
    counts: dict[int, int] = defaultdict(int)
    for entry in entries:
        counts[entry.hour] += 1
    return {h: counts.get(h, 0) for h in VISIT_HOURS}


def _print_hourly(title: str, entries: list[datetime]) -> None:
    counts = _hourly(entries)
    print(title)
    for hour in VISIT_HOURS:
        bar = "#" * counts[hour]
        print(f"  {hour:02d}:00  {counts[hour]:2d}  {bar}")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Retime one day's simulated visits")
    parser.add_argument("--date", required=True, help="Local Tashkent date YYYY-MM-DD")
    parser.add_argument("--apply", action="store_true", help="Actually write to the database")
    parser.add_argument(
        "--backup-dir",
        default=str(Path(__file__).resolve().parents[2] / "backups"),
        help="Folder for the automatic pre-apply backup",
    )
    args = parser.parse_args()
    target_day = date.fromisoformat(args.date)

    load_database_env()
    import os

    os.chdir(Path(__file__).resolve().parents[1])

    import app.models  # noqa: F401
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal, engine
    from app.core.time import TASHKENT_TZ, ensure_utc, local_day_bounds_utc
    from app.models.log import AccessLog, Direction, EventType
    from app.models.member import Member

    day_start, day_end = local_day_bounds_utc(target_day)
    before_entries: list[datetime] = []
    after_entries: list[datetime] = []
    changed = 0

    if args.apply:
        print("Yozishdan oldin to'liq zaxira nusxa olinmoqda...")
        backup_dump = await collect_backup(engine, settings.DATABASE_URL)
        backup_path = write_backup(backup_dump, args.backup_dir)
        print("Zaxira saqlandi:", backup_path)

    async with AsyncSessionLocal() as db:
        logs = (await db.execute(
            select(AccessLog)
            .options(
                selectinload(AccessLog.member).selectinload(Member.subscriptions),
            )
            .where(
                AccessLog.timestamp >= day_start,
                AccessLog.timestamp < day_end,
                AccessLog.event_type == EventType.FACE_VERIFIED.value,
            )
            .order_by(AccessLog.member_id, AccessLog.timestamp)
        )).scalars().all()

        by_member: dict[str, list[AccessLog]] = defaultdict(list)
        for log in logs:
            by_member[log.member_id].append(log)

        pairs: list[tuple[AccessLog, AccessLog]] = []
        for member_id, member_logs in by_member.items():
            pending_in = None
            for log in sorted(member_logs, key=lambda x: ensure_utc(x.timestamp)):
                if log.direction == Direction.IN:
                    if pending_in is not None:
                        print(f"XATO: {member_id} uchun ketma-ket IN yozuvi bor")
                        await engine.dispose()
                        return 1
                    pending_in = log
                elif log.direction == Direction.OUT:
                    if pending_in is None:
                        print(f"XATO: {member_id} uchun kirishsiz OUT yozuvi bor")
                        await engine.dispose()
                        return 1
                    pairs.append((pending_in, log))
                    pending_in = None
                else:
                    print(f"XATO: noto'g'ri yo'nalish {log.id}")
                    await engine.dispose()
                    return 1
            if pending_in is not None:
                print(f"XATO: {member_id} uchun ochiq tashrif bor")
                await engine.dispose()
                return 1

        if not pairs:
            print("Bu kunda FACE_VERIFIED tashriflar topilmadi.")
            await engine.dispose()
            return 1

        # Each member must have exactly one visit that day: overlapping visits
        # are not part of this cleanup.
        for member_id, member_logs in by_member.items():
            if len(member_logs) != 2:
                print(f"XATO: {member_id} uchun bir kunda {len(member_logs) // 2} ta tashrif bor; qo'lda ko'rib chiqing")
                await engine.dispose()
                return 1

        infos = []
        for in_log, out_log in sorted(pairs, key=lambda pair: pair[0].member_id):
            member = in_log.member
            if member is None:
                print(f"XATO: {in_log.member_id} mijozi topilmadi")
                await engine.dispose()
                return 1
            old_entry = ensure_utc(in_log.timestamp)
            old_exit = ensure_utc(out_log.timestamp)
            duration = old_exit - old_entry
            if duration <= timedelta(0) or duration > timedelta(hours=3):
                print(f"XATO: {member.full_name} tashrif davomiyligi noto'g'ri: {duration}")
                await engine.dispose()
                return 1
            member_created = ensure_utc(member.created_at).astimezone(TASHKENT_TZ)
            earliest_options = []
            for sub in member.subscriptions:
                if sub.is_deleted:
                    continue
                if not (sub.start_date <= target_day <= sub.end_date):
                    continue
                sub_created = ensure_utc(sub.created_at).astimezone(TASHKENT_TZ)
                earliest_options.append(max(member_created, sub_created) + timedelta(minutes=5))
            if not earliest_options:
                print(f"XATO: {member.full_name} uchun shu kunda amal qiluvchi obuna topilmadi; qo'lda ko'rib chiqing")
                await engine.dispose()
                return 1
            rng = random.Random(f"{SEED}:retime:{target_day.isoformat()}:{member.id}")
            infos.append({
                "in_log": in_log,
                "out_log": out_log,
                "member": member,
                "old_entry": old_entry,
                "duration": duration,
                "earliest": min(earliest_options),
                "minute": rng.randint(0, 59),
                "second": rng.randint(0, 59),
            })

        slots = allocate_hours(len(infos))
        random.Random(f"{SEED}:retime-slots:{target_day.isoformat()}").shuffle(slots)
        remaining_slots = list(slots)
        # Members created/subscribed on the target day can only be scheduled
        # after that moment, so assign the most constrained visits first.
        infos.sort(key=lambda item: item["earliest"], reverse=True)
        for info in infos:
            member = info["member"]
            duration = info["duration"]
            candidates = []
            for index, hour in enumerate(remaining_slots):
                entry = datetime(
                    target_day.year, target_day.month, target_day.day,
                    hour, info["minute"], info["second"],
                    tzinfo=TASHKENT_TZ,
                )
                if entry <= info["earliest"]:
                    continue
                if (entry + duration).astimezone(TASHKENT_TZ).date() != target_day:
                    continue
                candidates.append((index, entry))
            if not candidates:
                print(f"XATO: {member.full_name} uchun mos vaqt topilmadi; qo'lda ko'rib chiqing")
                await engine.dispose()
                return 1
            choice_rng = random.Random(
                f"{SEED}:retime-assign:{target_day.isoformat()}:{member.id}"
            )
            index, entry = candidates[choice_rng.randrange(len(candidates))]
            remaining_slots.pop(index)

            before_entries.append(info["old_entry"].astimezone(TASHKENT_TZ))
            after_entries.append(entry)
            info["in_log"].timestamp = entry.astimezone(timezone.utc)
            info["out_log"].timestamp = (entry + duration).astimezone(timezone.utc)
            changed += 1

        print(f"\n{target_day.isoformat()} kuni: {changed} ta tashrif qayta vaqtlandi (nusxa).")
        _print_hourly("Eski soatlik taqsimot:", before_entries)
        _print_hourly("Yangi soatlik taqsimot:", after_entries)

        if args.apply:
            await db.commit()
            print("\nBAJARILDI: tashrif vaqtlari bazaga yozildi.")
        else:
            await db.rollback()
            print("\nDRY-RUN: o'zgarishlar rollback qilindi. Yozish uchun --apply qo'shing.")

    await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
