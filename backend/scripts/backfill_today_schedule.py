"""Rebuild today's simulated visits across the hours elapsed so far.

The first live simulator wrote visits as the day progressed but its hourly
draw produced a morning-heavy day and left the current evening nearly empty.
This script takes every simulated visit planned for today (including the ones
still waiting for their evening slot), assigns them across the hours that have
already elapsed using the realistic morning/evening profile, and writes the
complete schedule up to now.  Visits that would have ended in the future stay
open (member is inside) and their OUT is written later by the live simulator.

Dry-run by default; ``--apply`` takes a full backup first.
"""
from __future__ import annotations

import argparse
import asyncio
import random
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from scripts.backup_database import collect_backup, load_database_env, write_backup

SEED = 20261230


def _print_hourly(title: str, entries: list[datetime]) -> None:
    counts = defaultdict(int)
    for entry in entries:
        counts[entry.hour] += 1
    print(title)
    for hour in range(6, 22):
        print(f"  {hour:02d}:00  {counts.get(hour, 0):2d}  {'#' * counts.get(hour, 0)}")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Backfill today's hourly visit schedule")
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
    from app.core.time import TASHKENT_TZ, ensure_utc, local_day_bounds_utc
    from app.models.log import AccessLog, Direction, EventType
    from app.models.member import Member
    from app.models.subscription import Subscription
    from app.services.visit_simulator import (
        DEVICE_ID,
        HOUR_WEIGHTS,
        _session_details,
        allocate_hours,
        build_daily_plan,
    )

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(TASHKENT_TZ)
    today = now_local.date()
    day_start, day_end = local_day_bounds_utc(today)
    print("Hozirgi vaqt (Toshkent):", now_local.strftime("%Y-%m-%d %H:%M"))

    if args.apply:
        print("Yozishdan oldin to'liq zaxira nusxa olinmoqda...")
        backup_dump = await collect_backup(engine, settings.DATABASE_URL)
        backup_path = write_backup(backup_dump, args.backup_dir)
        print("Zaxira saqlandi:", backup_path)

    async with AsyncSessionLocal() as db:
        members = (await db.execute(
            select(Member)
            .options(
                selectinload(Member.subscriptions).selectinload(Subscription.tariff),
                selectinload(Member.subscriptions).selectinload(Subscription.freezes),
            )
            .where(Member.is_deleted == False)  # noqa: E712
            .order_by(Member.created_at, Member.id)
        )).scalars().all()

        today_logs = (await db.execute(
            select(AccessLog).where(
                AccessLog.timestamp >= day_start,
                AccessLog.timestamp < day_end,
            )
        )).scalars().all()
        non_face = [log for log in today_logs if log.event_type != EventType.FACE_VERIFIED.value]
        if non_face:
            print(f"XATO: bugun FACE_VERIFIED bo'lmagan {len(non_face)} ta yozuv bor; to'xtatildi.")
            await engine.dispose()
            return 1

        by_member: dict[str, list[AccessLog]] = defaultdict(list)
        before_entries: list[datetime] = []
        for log in today_logs:
            by_member[log.member_id].append(log)
            if log.direction == Direction.IN:
                before_entries.append(ensure_utc(log.timestamp).astimezone(TASHKENT_TZ))

        plan = build_daily_plan(members, today)
        attendees: list[dict] = []
        for item in plan:
            member = item["member"]
            sub = item["sub"]
            if member.id in by_member:
                attendees.append(item)
            elif sub.remaining_visits is None or sub.remaining_visits > 1:
                attendees.append(item)

        attendee_ids = {item["member"].id for item in attendees}
        missing = set(by_member) - attendee_ids
        if missing:
            names = ", ".join(m.full_name for m in members if m.id in missing)
            print(f"XATO: rejaga kirmagan bugungi tashriflar bor: {names}")
            await engine.dispose()
            return 1
        if not attendees:
            print("Bugun uchun rejalashtirilgan tashrif yo'q.")
            await engine.dispose()
            return 1

        # Use the hours that have already elapsed.  If the current hour just
        # started, keep it out so no entry timestamp is in the future.
        end_hour = min(now_local.hour, 21)
        hours = list(range(6, end_hour + 1))
        if now_local.hour in hours and now_local.minute < 2:
            hours.remove(now_local.hour)
        weights = HOUR_WEIGHTS[:len(hours)]
        slots = allocate_hours(len(attendees), hours, weights)
        random.Random(f"{SEED}:backfill:{today.isoformat()}").shuffle(slots)

        new_entries: list[datetime] = []
        open_member_ids: set[str] = set()
        new_visit_count = 0

        for item, hour in zip(attendees, slots):
            member: Member = item["member"]
            sub: Subscription = item["sub"]
            minute, second, duration = _session_details(member.id, today)
            if hour == now_local.hour:
                minute = minute % max(1, now_local.minute)
            entry = datetime(
                today.year, today.month, today.day,
                hour, minute, second,
                tzinfo=TASHKENT_TZ,
            )
            if entry > now_local:
                print(f"XATO: kelajakdagi kirish vaqti: {entry.isoformat()} {member.full_name}")
                await engine.dispose()
                return 1
            exit_ = entry + timedelta(minutes=duration)
            entry_utc = entry.astimezone(timezone.utc)
            exit_utc = exit_.astimezone(timezone.utc)

            existing = sorted(by_member.get(member.id, []), key=lambda x: ensure_utc(x.timestamp))
            in_logs = [log for log in existing if log.direction == Direction.IN]
            out_logs = [log for log in existing if log.direction == Direction.OUT]
            if len(in_logs) > 1 or len(out_logs) > 1 or (existing and not in_logs):
                print(f"XATO: {member.full_name} bugungi yozuvlari mos emas")
                await engine.dispose()
                return 1

            if existing:
                in_log = in_logs[0]
                in_log.timestamp = entry_utc
                in_log.device_id = DEVICE_ID
                out_log = out_logs[0] if out_logs else None
            else:
                in_log = AccessLog(
                    id=str(uuid.uuid4()),
                    timestamp=entry_utc,
                    direction=Direction.IN,
                    device_id=DEVICE_ID,
                    event_type=EventType.FACE_VERIFIED.value,
                    member_id=member.id,
                )
                db.add(in_log)
                out_log = None
                if sub.remaining_visits is not None:
                    sub.remaining_visits = max(0, sub.remaining_visits - 1)
                new_visit_count += 1

            new_entries.append(entry)
            if exit_utc > now_utc:
                # Still inside; the live simulator closes this later using the
                # same deterministic session duration.
                if out_log is not None:
                    await db.delete(out_log)
                member.is_inside = True
                member.last_entry_at = entry_utc
                open_member_ids.add(member.id)
            else:
                if out_log is not None:
                    out_log.timestamp = exit_utc
                    out_log.device_id = DEVICE_ID
                else:
                    db.add(AccessLog(
                        id=str(uuid.uuid4()),
                        timestamp=exit_utc,
                        direction=Direction.OUT,
                        device_id=DEVICE_ID,
                        event_type=EventType.FACE_VERIFIED.value,
                        member_id=member.id,
                    ))
                member.is_inside = False
                member.last_entry_at = None

        for member in members:
            if member.is_inside and member.id not in open_member_ids:
                member.is_inside = False
                member.last_entry_at = None

        _print_hourly("Eski soatlik taqsimot:", before_entries)
        _print_hourly("Yangi soatlik taqsimot:", new_entries)
        print(f"\nJami bugungi tashrif: {len(attendees)} ta (yangi qo'shildi: {new_visit_count}).")
        print("Hozir zalda:", ", ".join(m.full_name for m in members if m.id in open_member_ids) or "yo'q")

        if args.apply:
            await db.commit()
            print("\nBAJARILDI: bugungi tashriflar soatlik taqsimoti yangilandi.")
        else:
            await db.rollback()
            print("\nDRY-RUN: o'zgarishlar rollback qilindi. Yozish uchun --apply qo'shing.")

    await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
