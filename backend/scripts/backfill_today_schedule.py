"""Reconcile today's simulated visits with the deterministic full-day plan.

The daily simulator plans every attending member across the whole opening day
with a morning peak and a stronger evening peak, then writes each visit when
its planned time arrives.  If the schedule was backfilled too early (for
example after fixing a past bug), visits planned for the evening already exist
in the database and the evening hours look empty while the morning is crowded.

This script syncs today's FACE_VERIFIED visits to ``build_daily_plan``:
* entries whose planned time has already passed are written/updated (IN and,
  when the session already ended, OUT);
* entries still in the future are removed and their limited-visit count is
  restored, so the live simulator writes them at their real time;
* ``Member.is_inside``/``last_entry_at`` are updated accordingly.

Dry-run by default; ``--apply`` takes a full backup first.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from scripts.backup_database import collect_backup, load_database_env, write_backup


def _print_hourly(title: str, entries: list[datetime]) -> None:
    counts = Counter(entry.hour for entry in entries)
    print(title)
    for hour in range(6, 22):
        qty = counts.get(hour, 0)
        print(f"  {hour:02d}:00  {qty:2d}  {'#' * qty}")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Reconcile today's visits with the full-day plan")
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
    from app.services.visit_simulator import DEVICE_ID, build_daily_plan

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
        bad_event = [log for log in today_logs if log.event_type != EventType.FACE_VERIFIED.value]
        if bad_event:
            print(f"XATO: bugun boshqa turdagi {len(bad_event)} ta yozuv bor; to'xtatildi.")
            await engine.dispose()
            return 1
        bad_device = [log for log in today_logs if (log.device_id or "") != DEVICE_ID]
        if bad_device:
            print(f"XATO: bugun boshqa qurilmadan {len(bad_device)} ta yozuv bor; to'xtatildi.")
            await engine.dispose()
            return 1

        by_member: dict[str, list[AccessLog]] = defaultdict(list)
        for log in today_logs:
            by_member[log.member_id].append(log)

        for member_id, logs in by_member.items():
            directions = [log.direction for log in logs]
            if len(logs) > 2 or directions.count(Direction.IN) > 1 or directions.count(Direction.OUT) > 1:
                print(f"XATO: {member_id} bugungi yozuvlari mos emas ({len(logs)} ta).")
                await engine.dispose()
                return 1
            if Direction.OUT in directions and Direction.IN not in directions:
                print(f"XATO: {member_id} uchun kirishsiz chiqish yozuvi bor.")
                await engine.dispose()
                return 1

        plan = build_daily_plan(members, today)
        plan_by_member = {item["member"].id: item for item in plan}
        if len(plan_by_member) != len(plan):
            print("XATO: rejada bir mijoz ikki marta takrorlangan.")
            await engine.dispose()
            return 1
        extra = set(by_member) - set(plan_by_member)
        if extra:
            names = ", ".join(m.full_name for m in members if m.id in extra)
            print(f"XATO: rejaga kirmagan bugungi tashriflar bor: {names}")
            await engine.dispose()
            return 1

        elapsed_entries: list[datetime] = []
        future_items: list[dict] = []
        inside_ids: set[str] = set()
        added = 0
        removed = 0
        updated = 0

        for item in sorted(plan, key=lambda x: x["entry"]):
            member: Member = item["member"]
            sub: Subscription = item["sub"]
            entry = item["entry"]
            exit_ = item["exit"]
            entry_utc = entry.astimezone(timezone.utc)
            exit_utc = exit_.astimezone(timezone.utc)
            existing = by_member.get(member.id, [])
            in_logs = [log for log in existing if log.direction == Direction.IN]
            out_logs = [log for log in existing if log.direction == Direction.OUT]

            if entry > now_local:
                if existing:
                    for log in existing:
                        await db.delete(log)
                    if sub.remaining_visits is not None:
                        limit = sub.tariff.visit_limit if sub.tariff else None
                        restored = sub.remaining_visits + 1
                        sub.remaining_visits = min(limit, restored) if limit is not None else restored
                    member.is_inside = False
                    member.last_entry_at = None
                    removed += 1
                future_items.append(item)
                continue

            elapsed_entries.append(entry)
            if not in_logs:
                db.add(AccessLog(
                    id=str(uuid.uuid4()),
                    timestamp=entry_utc,
                    direction=Direction.IN,
                    device_id=DEVICE_ID,
                    event_type=EventType.FACE_VERIFIED.value,
                    member_id=member.id,
                ))
                if sub.remaining_visits is not None:
                    sub.remaining_visits = max(0, sub.remaining_visits - 1)
                added += 1
            else:
                in_log = in_logs[0]
                if ensure_utc(in_log.timestamp) != entry_utc:
                    in_log.timestamp = entry_utc
                    updated += 1
                in_log.device_id = DEVICE_ID

            if exit_ <= now_local:
                if out_logs:
                    out_log = out_logs[0]
                    if ensure_utc(out_log.timestamp) != exit_utc:
                        out_log.timestamp = exit_utc
                        updated += 1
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
                    added += 1
                member.is_inside = False
                member.last_entry_at = None
            else:
                for out_log in out_logs:
                    await db.delete(out_log)
                member.is_inside = True
                member.last_entry_at = entry_utc
                inside_ids.add(member.id)

        for member in members:
            if member.id in inside_ids:
                continue
            if member.id in plan_by_member or member.id in by_member:
                if member.is_inside:
                    member.is_inside = False
                    member.last_entry_at = None

        _print_hourly("Hozirgi soatlik taqsimot (rejaga moslashtirilgan):", elapsed_entries)
        print(f"\nHozirgacha rejalashtirilgan: {len(elapsed_entries)} ta tashrif "
              f"(yangi qo'shildi: {added}, o'zgartirildi: {updated}).")
        print(f"Kelajakka rejalashtirilgan: {len(future_items)} ta "
              f"(olib tashlandi: {removed}).")
        for item in future_items:
            print(" ", item["entry"].strftime("%H:%M"), "-", item["exit"].strftime("%H:%M"), item["member"].full_name)
        print("Hozir zalda:", ", ".join(m.full_name for m in members if m.id in inside_ids) or "yo'q")

        if args.apply:
            await db.commit()
            print("\nBAJARILDI: bugungi jadval to'liq kunlik rejaga moslashtirildi.")
        else:
            await db.rollback()
            print("\nDRY-RUN: o'zgarishlar rollback qilindi. Yozish uchun --apply qo'shing.")

    await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
