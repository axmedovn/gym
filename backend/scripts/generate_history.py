"""Fill the gym database with a realistic history starting October 2026.

What it does
------------
* Keeps existing members (for example existing member) and repairs their expired
  subscription flags; existing member gets a normal December renewal.
* Adds enough realistic Uzbek members to bring the total to 113 (more than
  100), each with unique ``+998`` phone numbers and non-overlapping
  subscriptions spread from October 1 to yesterday (Tashkent time).
* Uses the existing tariffs (Oylik, 15kun, Kunlik, one Staff VIP), mixed
  payment methods, occasional discounts and consistent ACTIVE / EXPIRED /
  FROZEN states as of today.
* Writes matching audit log rows (MEMBER_CREATED, SUBSCRIPTION_CREATED, ...)
  so the journal does not look empty either.
* Runs as a dry-run by default.  ``--apply`` first writes a full JSON backup
  and commits only if every consistency check passes.

Usage (from ``backend``)::

    python -m scripts.generate_history            # preview, rollback
    python -m scripts.generate_history --apply    # backup + write
"""
from __future__ import annotations

import argparse
import asyncio
import os
import random
import re
import sys
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from scripts.backup_database import collect_backup, load_database_env, write_backup

SEED = 20261001
HISTORY_START = date(2026, 10, 1)
TARGET_TOTAL_MEMBERS = 113
LEGACY_PHONE = "+998000000000"

PHONE_RE = re.compile(r"^\+998\d{9}$")

# ── Real-looking Uzbek names ────────────────────────────────────────────────
MALE_FIRST_NAMES = [
    "Abdulloh", "Abubakr", "Akbar", "Alisher", "Amir", "Anvar", "Asadbek",
    "Azamat", "Azizbek", "Bahodir", "Baxtiyor", "Bekzod", "Bobur", "Botir",
    "Davron", "Dilshod", "Diyorbek", "Doniyor", "Eldor", "Elbek", "Farhod",
    "Farrux", "Firdavs", "G'ayrat", "G'ulom", "Humoyun", "Husniddin",
    "Ibrohim", "Ilyos", "Islom", "Islombek", "Jamshid", "Jasur", "Javohir",
    "Jaxongir", "Jo'rabek", "Kamol", "Kamron", "Karim", "Komil", "Lazizbek",
    "Mansur", "Mirjalol", "Muhammad", "Muhammadali", "Murod", "Nodir",
    "Nurbek", "Otabek", "O'tkir", "Oybek", "Qahramon", "Qudrat", "Ravshan",
    "Rustam", "Sanjar", "Sardor", "Shaxzod", "Sherzod", "Shohrux",
    "Sirojiddin", "Suhrob", "Temurbek", "Timur", "To'lqin", "Ulug'bek",
    "Umid", "Xurshid", "Yigitali", "Yodgor", "Yusuf", "Zafar", "Zohid",
    "Zuhriddin",
]

FEMALE_FIRST_NAMES = [
    "Aisha", "Aziza", "Barno", "Dilafruz", "Dilbar", "Dildora", "Dilnoza",
    "Dilorom", "Dinora", "Feruza", "Fotima", "Gavhar", "Gulbahor",
    "Gulnora", "Gulnoza", "Hulkar", "Iroda", "Kamola", "Laylo", "Lola",
    "Madina", "Malika", "Manzura", "Marjona", "Mashhura", "Mohira",
    "Mukaddas", "Muslima", "Nafisa", "Nargiza", "Nigora", "Nozima", "Oydin",
    "Ozoda", "Rayhona", "Ruxsora", "Sabina", "Sadoqat", "Saida", "Sanobar",
    "Sevara", "Shahlo", "Shahnoza", "Shohida", "Sitora", "Tursunoy",
    "Umida", "Vasila", "Xurshida", "Yulduz", "Zarina", "Zebo", "Zulfiya",
    "Zuhra",
]

SURNAMES = [
    "Abdullayev", "Abdurahmonov", "Aliyev", "Aripov", "Axmedov", "Azimov",
    "Bekmurodov", "Boboyev", "Burxonov", "Davlatov", "Ergashev",
    "Eshonqulov", "Fayziyev", "G'aniyev", "Hamidov", "Haydarov", "Husanov",
    "Ikromov", "Islomov", "Jo'rayev", "Jumayev", "Kamilov", "Karimov",
    "Mahmudov", "Mamatqulov", "Mirzayev", "Murodov", "Mustafoyev",
    "Nazarov", "Norboyev", "Nurmatov", "Ochilov", "Otajonov", "Po'latov",
    "Qodirov", "Qosimov", "Qurbonov", "Rahimov", "Rashidov", "Rasulov",
    "Raximov", "Rustamov", "Saidov", "Salimov", "Sattorov", "Shodiyev",
    "Sobirov", "Sodiqov", "Sultonov", "Temirov", "Toshmatov", "Turdiyev",
    "Tursunov", "Umarov", "Usmonov", "Valiyev", "Vohidov", "Xasanov",
    "Xolmatov", "Xo'jayev", "Xudoyberdiyev", "Yo'ldoshev", "Yusupov",
    "Zaripov", "Zohidov",
]

PHONE_PREFIXES = ["88", "90", "91", "93", "94", "95", "97", "98", "99"]

STAFF_NAME = "Jasurbek Toshmatov"
STAFF_JOIN_DAY = date(2026, 10, 1)


def _local_to_utc(day: date, hour: int, minute: int, second: int = 0) -> datetime:
    from app.core.time import TASHKENT_TZ

    return datetime(
        day.year, day.month, day.day, hour, minute, second, tzinfo=TASHKENT_TZ
    ).astimezone(timezone.utc)


def _random_purchase_time(rng: random.Random, day: date) -> datetime:
    hours = list(range(8, 22))
    weights = [2, 3, 4, 4, 5, 5, 4, 4, 6, 8, 9, 8, 6, 3]
    hour = rng.choices(hours, weights=weights, k=1)[0]
    return _local_to_utc(day, hour, rng.randint(0, 59), rng.randint(0, 59))


def _make_name(rng: random.Random, used: set[str]) -> tuple[str, bool]:
    for _ in range(5000):
        female = rng.random() < 0.40
        first = rng.choice(FEMALE_FIRST_NAMES if female else MALE_FIRST_NAMES)
        base = rng.choice(SURNAMES)
        surname = base + "a" if female else base
        full = f"{first} {surname}"
        if full not in used:
            used.add(full)
            return full, female
    raise RuntimeError("Noyob ism-familiya yaratib bo'lmadi")


def _make_phone(rng: random.Random, used: set[str]) -> str:
    for _ in range(100000):
        phone = f"+998{rng.choice(PHONE_PREFIXES)}{rng.randint(0, 9_999_999):07d}"
        if phone not in used:
            used.add(phone)
            return phone
    raise RuntimeError("Noyob telefon raqam yaratib bo'lmadi")


def _pick_tariff(rng: random.Random, tariffs: dict, first: bool):
    names = ["Oylik", "15kun", "Kunlik"]
    weights = [58, 30, 12] if first else [66, 26, 8]
    return tariffs[rng.choices(names, weights=weights, k=1)[0]]


def _price_including_discount(tariff, discount: float) -> Decimal:
    price = Decimal(str(tariff.price))
    paid = (
        price * (Decimal("100") - Decimal(str(discount))) / Decimal("100")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return paid


def _build_subscription(
    rng: random.Random,
    *,
    member_id: str,
    tariff,
    start: date,
    admin_id: str,
    today: date,
):
    from app.models.subscription import Subscription
    from app.models.tariff import TariffType

    created_local = _random_purchase_time(rng, start)
    created_utc = created_local.astimezone(timezone.utc)
    duration = max(1, int(tariff.duration_days or 1))
    end = start + timedelta(days=duration - 1)

    price = Decimal(str(tariff.price))
    if price == 0 or tariff.name == "Kunlik":
        discount = 0.0
    else:
        draw = rng.random()
        if draw < 0.88:
            discount = 0.0
        elif draw < 0.94:
            discount = 5.0
        elif draw < 0.98:
            discount = 10.0
        else:
            discount = 15.0
    paid = _price_including_discount(tariff, discount)

    if price == 0:
        payment_method = "CASH"
    else:
        payment_method = rng.choices(
            ["CASH", "CARD", "CLICK", "PAYME"], weights=[54, 29, 11, 6], k=1
        )[0]

    if tariff.type == TariffType.LIMITED_VISITS:
        limit = int(tariff.visit_limit or 0)
        if end >= today:
            if rng.random() < 0.16:
                remaining = 0
                is_active = False
            else:
                remaining = rng.randint(1, max(1, limit))
                is_active = True
        else:
            remaining = 0 if rng.random() < 0.55 else rng.randint(0, limit)
            is_active = False
    else:
        remaining = None
        is_active = end >= today

    sub = Subscription(
        id=str(uuid.uuid4()),
        member_id=member_id,
        tariff_id=tariff.id,
        start_date=start,
        end_date=end,
        remaining_visits=remaining,
        is_active=is_active,
        discount_percent=Decimal(str(discount)).quantize(Decimal("0.01")),
        paid_amount=paid,
        payment_method=payment_method,
        created_at=created_utc,
        created_by_admin_id=admin_id,
        is_deleted=False,
    )
    return sub, created_utc


def _make_log(
    *,
    timestamp: datetime,
    event_type: str,
    member_id: str | None,
    admin_id: str | None,
    note: str,
):
    from app.models.log import AccessLog, Direction

    return AccessLog(
        id=str(uuid.uuid4()),
        timestamp=timestamp,
        direction=Direction.UNKNOWN,
        device_id="system",
        event_type=event_type,
        member_id=member_id,
        admin_on_duty_id=admin_id,
        note=note,
    )


def _month_key(value: datetime) -> str:
    from app.core.time import TASHKENT_TZ

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(TASHKENT_TZ).strftime("%Y-%m")


async def _validate_and_report(db, today: date, now_utc: datetime) -> tuple[list[str], dict]:
    from app.core.time import TASHKENT_TZ, ensure_utc
    from app.models.member import Member, MemberStatus
    from app.models.subscription import Freeze, FreezeStatus, Subscription
    from app.models.tariff import TariffType

    errors: list[str] = []

    members = (await db.execute(
        select(Member).where(Member.is_deleted == False).order_by(Member.created_at)
    )).scalars().all()
    subs = (await db.execute(
        select(Subscription)
        .options(selectinload(Subscription.tariff), selectinload(Subscription.freezes))
        .where(Subscription.is_deleted == False)
    )).scalars().all()
    freezes = (await db.execute(select(Freeze))).scalars().all()
    # Basic member checks
    if len(members) <= 100:
        errors.append(f"Mijozlar soni 100 dan oshmadi: {len(members)}")
    phones = [m.phone for m in members]
    if len(set(phones)) != len(phones):
        errors.append("Telefon raqamlar takrorlangan")
    for m in members:
        if not PHONE_RE.match(m.phone or ""):
            errors.append(f"Noto'g'ri telefon formati: {m.id} -> {m.phone}")
        if ensure_utc(m.created_at) > now_utc + timedelta(seconds=5):
            errors.append(f"Kelajakdagi created_at: {m.full_name}")
    full_names = [m.full_name for m in members]
    if len(set(full_names)) != len(full_names):
        errors.append("Mijoz ism-familiyalari takrorlangan")

    subs_by_member: dict[str, list] = defaultdict(list)
    for s in subs:
        subs_by_member[s.member_id].append(s)
        if not s.tariff:
            errors.append(f"Obunada tarif yo'q: {s.id}")
            continue
        if s.end_date < s.start_date:
            errors.append(f"Obuna sanalari noto'g'ri: {s.id}")
        duration = max(1, int(s.tariff.duration_days or 1))
        frozen_bonus = sum(
            int(f.days_count or 0)
            for f in s.freezes
            if f.status == FreezeStatus.COMPLETED
        )
        if s.end_date < s.start_date + timedelta(days=duration - 1 + frozen_bonus):
            errors.append(f"Obuna muddati tarifdan qisqa: {s.id}")
        expected_paid = _price_including_discount(
            s.tariff, float(s.discount_percent or 0)
        )
        if abs(Decimal(str(s.paid_amount)) - expected_paid) > Decimal("0.01"):
            errors.append(
                f"To'lov summasi mos emas: {s.id} ({s.paid_amount} != {expected_paid})"
            )
        if ensure_utc(s.created_at) > now_utc + timedelta(seconds=5):
            errors.append(f"Kelajakdagi to'lov sanasi: {s.id}")
        if s.tariff.type == TariffType.LIMITED_VISITS:
            limit = int(s.tariff.visit_limit or 0)
            if s.remaining_visits is None or not (0 <= int(s.remaining_visits) <= limit):
                errors.append(f"Tashrif qoldig'i noto'g'ri: {s.id}")
        elif s.remaining_visits is not None:
            errors.append(f"Cheksiz tarifda remaining_visits bor: {s.id}")

        if s.is_active:
            usable = (
                s.start_date <= today <= s.end_date
                and (s.remaining_visits is None or s.remaining_visits > 0)
            )
            if not usable:
                errors.append(f"Faol obuna bugungi kunga yaroqsiz: {s.id}")
        if s.payment_method not in {"CASH", "CARD", "CLICK", "PAYME", "OTHER"}:
            errors.append(f"Noto'g'ri to'lov usuli: {s.id}")

    active_freezes_by_sub = {
        f.subscription_id: f
        for f in freezes
        if f.status == FreezeStatus.ACTIVE and f.start_date <= today <= f.end_date
    }

    current_status_counts = Counter()
    for m in members:
        member_subs = sorted(
            subs_by_member.get(m.id, []),
            key=lambda s: (s.start_date, ensure_utc(s.created_at)),
        )
        for prev, nxt in zip(member_subs, member_subs[1:]):
            if prev.end_date >= nxt.start_date:
                errors.append(
                    f"Ustma-ust obunalar: {m.full_name} ({prev.start_date}..{prev.end_date} / {nxt.start_date}..)"
                )
        if m.status == MemberStatus.BLOCKED:
            current_status_counts["BLOCKED"] += 1
            continue

        active_usable = [
            s
            for s in member_subs
            if s.is_active
            and s.start_date <= today <= s.end_date
            and (s.remaining_visits is None or s.remaining_visits > 0)
        ]
        if len(active_usable) > 1:
            errors.append(f"Bir mijozda bir nechta faol obuna: {m.full_name}")

        current_freeze = None
        for s in active_usable:
            frozen = active_freezes_by_sub.get(s.id)
            if frozen:
                current_freeze = frozen
                break

        expected_status = (
            MemberStatus.FROZEN
            if current_freeze
            else (MemberStatus.ACTIVE if active_usable else MemberStatus.EXPIRED)
        )
        if m.status != expected_status:
            errors.append(
                f"Mijoz holati noto'g'ri: {m.full_name} ({m.status} != {expected_status})"
            )
        current_status_counts[expected_status.value] += 1

    # Every subscription and member should have a creation log entry.
    from app.models.log import AccessLog

    log_rows = (await db.execute(select(AccessLog))).scalars().all()
    sub_log_count = sum(1 for l in log_rows if l.event_type == "SUBSCRIPTION_CREATED")
    member_log_count = sum(1 for l in log_rows if l.event_type == "MEMBER_CREATED")
    if sub_log_count != len(subs):
        errors.append(
            f"SUBSCRIPTION_CREATED jurnallari mos emas: {sub_log_count} != {len(subs)}"
        )
    if member_log_count != len(members):
        errors.append(
            f"MEMBER_CREATED jurnallari mos emas: {member_log_count} != {len(members)}"
        )
    for l in log_rows:
        if ensure_utc(l.timestamp) > now_utc + timedelta(seconds=5):
            errors.append(f"Kelajakdagi jurnal yozuvi: {l.id}")

    # Monthly breakdown (Tashkent calendar month).
    monthly: dict[str, dict] = defaultdict(
        lambda: {"new_members": 0, "payments": 0, "revenue": 0.0, "active_at_month_end": 0}
    )
    for m in members:
        monthly[_month_key(m.created_at)]["new_members"] += 1
    for s in subs:
        bucket = monthly[_month_key(s.created_at)]
        bucket["payments"] += 1
        bucket["revenue"] = round(bucket["revenue"] + float(s.paid_amount or 0), 2)

    # Rough active subscription count per month based on calendar overlap.
    month_starts: list[tuple[int, int]] = []
    y, mo = 2026, 10
    end_y, end_m = today.year, today.month
    while (y, mo) <= (end_y, end_m):
        month_starts.append((y, mo))
        mo += 1
        if mo == 13:
            mo = 1
            y += 1
    import calendar

    for (yy, mm) in month_starts:
        first_day = date(yy, mm, 1)
        last_day = date(yy, mm, calendar.monthrange(yy, mm)[1])
        key = f"{yy:04d}-{mm:02d}"
        monthly[key]["active_at_month_end"] = sum(
            1 for s in subs if s.start_date <= last_day and s.end_date >= first_day
        )
        if monthly[key]["new_members"] <= 0:
            errors.append(f"{key}: yangi mijoz yo'q")
        if monthly[key]["payments"] <= 0:
            errors.append(f"{key}: to'lov yo'q")

    overall = {
        "members": len(members),
        "subscriptions": len(subs),
        "logs": len(log_rows),
        "freezes": len(freezes),
        "revenue": round(sum(float(s.paid_amount or 0) for s in subs), 2),
        "status_counts": dict(current_status_counts),
        "by_tariff": Counter(),
        "by_payment": Counter(),
        "monthly": dict(sorted(monthly.items())),
        "today": today.isoformat(),
    }
    # Fill tariff/payment breakdowns (count + revenue) for the report.
    tariff_report: dict[str, dict] = {}
    payment_report: dict[str, dict] = {}
    for s in subs:
        tname = s.tariff.name if s.tariff else "?"
        tb = tariff_report.setdefault(tname, {"count": 0, "revenue": 0.0})
        tb["count"] += 1
        tb["revenue"] = round(tb["revenue"] + float(s.paid_amount or 0), 2)
        pm = s.payment_method or "CASH"
        pb = payment_report.setdefault(pm, {"count": 0, "revenue": 0.0})
        pb["count"] += 1
        pb["revenue"] = round(pb["revenue"] + float(s.paid_amount or 0), 2)
    overall["by_tariff"] = tariff_report
    overall["by_payment"] = payment_report
    return errors, overall


def _print_report(overall: dict) -> None:
    print("\n=== XULOSA ===")
    print(f"Bugungi sana (Toshkent): {overall['today']}")
    print(f"Mijozlar: {overall['members']} ta")
    print(f"Obunalar/to'lovlar: {overall['subscriptions']} ta")
    print(f"Jurnal yozuvlari: {overall['logs']} ta")
    print(f"Muzlatishlar: {overall['freezes']} ta")
    print(f"Jami tushum: {overall['revenue']:,.0f} so'm")
    print("Holatlar:", overall["status_counts"])
    print("\nOylar bo'yicha:")
    for key, m in overall["monthly"].items():
        print(
            f"  {key}: yangi mijozlar={m['new_members']}, "
            f"to'lovlar={m['payments']}, tushum={m['revenue']:,.0f} so'm, "
            f"davrda obunalar={m['active_at_month_end']}"
        )
    print("\nTariflar bo'yicha:")
    for name, b in sorted(overall["by_tariff"].items(), key=lambda x: -x[1]["revenue"]):
        print(f"  {name}: {b['count']} ta, {b['revenue']:,.0f} so'm")
    print("\nTo'lov usullari:")
    for name, b in sorted(overall["by_payment"].items(), key=lambda x: -x[1]["revenue"]):
        print(f"  {name}: {b['count']} ta, {b['revenue']:,.0f} so'm")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Generate realistic gym history")
    parser.add_argument("--apply", action="store_true", help="Actually write to the database")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow running when the database already has more than 10 members",
    )
    parser.add_argument(
        "--backup-dir",
        default=str(Path(__file__).resolve().parents[2] / "backups"),
        help="Folder for the automatic pre-apply backup",
    )
    args = parser.parse_args()

    load_database_env()
    os.chdir(Path(__file__).resolve().parents[1])

    import app.models  # noqa: F401  (register all tables on Base.metadata)
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal, Base, engine

    if settings.DATABASE_URL.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    if args.apply:
        print("Yozishdan oldin to'liq zaxira nusxa olinmoqda...")
        backup_dump = await collect_backup(engine, settings.DATABASE_URL)
        backup_path = write_backup(backup_dump, args.backup_dir)
        print("Zaxira saqlandi:", backup_path)

    from app.core.time import ensure_utc, today_local
    from app.models.admin import Admin, AdminRole
    from app.models.log import AccessLog, EventType
    from app.models.member import Member, MemberStatus
    from app.models.subscription import Freeze, FreezeStatus, Subscription
    from app.models.tariff import Tariff

    today = today_local()
    last_day = today - timedelta(days=1)
    now_utc = datetime.now(timezone.utc)
    if last_day < HISTORY_START:
        print("XATO: tarix boshlanish sanasidan oldin (2026-10-01).")
        return 2

    rng = random.Random(SEED)

    async with AsyncSessionLocal() as db:
        owner = (await db.execute(
            select(Admin)
            .where(Admin.is_active == True, Admin.role == AdminRole.OWNER)
            .limit(1)
        )).scalar_one_or_none()
        if not owner:
            print("XATO: Bazada faol OWNER admin topilmadi.")
            return 2
        admin_id = owner.id

        tariffs_list = (await db.execute(select(Tariff))).scalars().all()
        tariffs = {t.name.strip(): t for t in tariffs_list}
        missing = [n for n in ("Oylik", "15kun", "Kunlik", "Staff VIP") if n not in tariffs]
        if missing:
            print("XATO: Kerakli tariflar topilmadi:", ", ".join(missing))
            return 2
        oylik = tariffs["Oylik"]

        existing_members = (await db.execute(
            select(Member)
            .options(selectinload(Member.subscriptions))
            .where(Member.is_deleted == False)
        )).scalars().all()

        if len(existing_members) > 10 and not args.force:
            print(
                f"XATO: Bazada allaqachon {len(existing_members)} ta mijoz bor. "
                "Qayta ishga tushirish uchun --force bering."
            )
            return 3

        all_phone_rows = (await db.execute(select(Member.phone))).scalars().all()
        used_phones = set(all_phone_rows)
        used_names = {m.full_name for m in existing_members}

        existing_freezes = (await db.execute(
            select(Freeze).where(Freeze.status == FreezeStatus.ACTIVE)
        )).scalars().all()

        new_members: list[Member] = []
        new_subs: list[Subscription] = []
        new_logs: list[AccessLog] = []
        new_freezes: list[Freeze] = []
        subs_by_member_new: dict[str, list[Subscription]] = defaultdict(list)

        # ── 1. Normalize existing members, renew existing member if expired ────────
        for member in existing_members:
            member_subs = sorted(
                [s for s in member.subscriptions if not s.is_deleted],
                key=lambda s: (s.start_date, ensure_utc(s.created_at)),
            )
            for s in member_subs:
                exhausted = s.remaining_visits is not None and s.remaining_visits <= 0
                if s.end_date < today or exhausted:
                    s.is_active = False

            renewal_created_at = None
            if member.phone == LEGACY_PHONE:
                latest_end = max((s.end_date for s in member_subs), default=None)
                if latest_end is None or latest_end < today:
                    start = (
                        latest_end + timedelta(days=1)
                        if latest_end is not None
                        else today
                    )
                    duration = max(1, int(oylik.duration_days or 30))
                    end = start + timedelta(days=duration - 1)
                    if end >= today:
                        renewal_created_at = _local_to_utc(start, 18, 5, 12)
                        price = Decimal(str(oylik.price))
                        renewal = Subscription(
                            id=str(uuid.uuid4()),
                            member_id=member.id,
                            tariff_id=oylik.id,
                            start_date=start,
                            end_date=end,
                            remaining_visits=None,
                            is_active=True,
                            discount_percent=Decimal("0.00"),
                            paid_amount=_price_including_discount(oylik, 0),
                            payment_method="CASH",
                            created_at=renewal_created_at,
                            created_by_admin_id=admin_id,
                            is_deleted=False,
                        )
                        db.add(renewal)
                        member_subs.append(renewal)
                        new_subs.append(renewal)
                        subs_by_member_new[member.id].append(renewal)
                        new_logs.append(_make_log(
                            timestamp=renewal_created_at,
                            event_type=EventType.SUBSCRIPTION_CREATED.value,
                            member_id=member.id,
                            admin_id=admin_id,
                            note=f"Yangi obuna: {oylik.name}",
                        ))
                        # renewal was not in original member.subscriptions list
            # Recompute status from the updated list.
            sub_ids = {s.id for s in member_subs if s.id}
            has_current_freeze = any(
                f.subscription_id in sub_ids
                and f.start_date <= today <= f.end_date
                for f in existing_freezes
            )
            current = [
                s for s in member_subs
                if s.is_active
                and s.start_date <= today <= s.end_date
                and (s.remaining_visits is None or s.remaining_visits > 0)
            ]
            if member.status != MemberStatus.BLOCKED:
                new_status = (
                    MemberStatus.FROZEN
                    if has_current_freeze
                    else (MemberStatus.ACTIVE if current else MemberStatus.EXPIRED)
                )
                if member.status != new_status:
                    member.status = new_status
                if renewal_created_at is not None:
                    member.updated_at = renewal_created_at

        new_count = TARGET_TOTAL_MEMBERS - len(existing_members)
        if new_count < 0:
            new_count = 0

        # ── 2. Staff VIP member (free, long-term) ──────────────────────────
        if new_count > 0:
            staff_name = STAFF_NAME
            while staff_name in used_names:
                staff_name, _ = _make_name(rng, used_names)
            used_names.add(staff_name)
            staff_phone = _make_phone(rng, used_phones)
            staff_created = _local_to_utc(STAFF_JOIN_DAY, 10, 20, 0)
            staff_member = Member(
                id=str(uuid.uuid4()),
                full_name=staff_name,
                phone=staff_phone,
                photo_url=None,
                device_user_id=None,
                status=MemberStatus.ACTIVE,
                is_inside=False,
                last_entry_at=None,
                sync_status="SYNCED",
                is_deleted=False,
                created_at=staff_created,
                updated_at=staff_created,
            )
            staff_tariff = tariffs["Staff VIP"]
            staff_end = STAFF_JOIN_DAY + timedelta(
                days=max(1, int(staff_tariff.duration_days or 1)) - 1
            )
            staff_sub = Subscription(
                id=str(uuid.uuid4()),
                member_id=staff_member.id,
                tariff_id=staff_tariff.id,
                start_date=STAFF_JOIN_DAY,
                end_date=staff_end,
                remaining_visits=None,
                is_active=True,
                discount_percent=Decimal("0.00"),
                paid_amount=Decimal("0.00"),
                payment_method="CASH",
                created_at=staff_created,
                created_by_admin_id=admin_id,
                is_deleted=False,
            )
            db.add(staff_member)
            db.add(staff_sub)
            new_members.append(staff_member)
            new_subs.append(staff_sub)
            subs_by_member_new[staff_member.id].append(staff_sub)
            new_logs.append(_make_log(
                timestamp=staff_created,
                event_type=EventType.MEMBER_CREATED.value,
                member_id=staff_member.id,
                admin_id=admin_id,
                note=f"Yangi mijoz qo'shildi: {staff_member.full_name}",
            ))
            new_logs.append(_make_log(
                timestamp=staff_created,
                event_type=EventType.SUBSCRIPTION_CREATED.value,
                member_id=staff_member.id,
                admin_id=admin_id,
                note=f"Yangi obuna: {staff_tariff.name}",
            ))
            new_count -= 1

        # ── 3. Random realistic members ────────────────────────────────────
        if new_count > 0:
            all_days: list[date] = []
            cursor = HISTORY_START
            while cursor <= last_day:
                all_days.append(cursor)
                cursor += timedelta(days=1)
            weights = []
            for day in all_days:
                month_factor = {10: 0.82, 11: 1.0, 12: 1.16}.get(day.month, 1.0)
                weekday = day.weekday()  # Mon=0 .. Sun=6
                week_factor = 0.62 if weekday == 6 else (1.12 if weekday == 5 else 1.0)
                weights.append(month_factor * week_factor)
            join_days = sorted(
                rng.choices(all_days, weights=weights, k=new_count)
            )

            for join_day in join_days:
                full_name, _female = _make_name(rng, used_names)
                phone = _make_phone(rng, used_phones)
                member_id = str(uuid.uuid4())
                retention = rng.uniform(0.28, 0.84)

                start = join_day
                first = True
                member_subs: list[Subscription] = []
                guess_count = 0
                while start <= last_day and guess_count < 12:
                    tariff = _pick_tariff(rng, tariffs, first)
                    sub, created_utc = _build_subscription(
                        rng,
                        member_id=member_id,
                        tariff=tariff,
                        start=start,
                        admin_id=admin_id,
                        today=today,
                    )
                    first = False
                    guess_count += 1
                    member_subs.append(sub)
                    new_subs.append(sub)
                    subs_by_member_new[member_id].append(sub)
                    if rng.random() >= retention:
                        break
                    gap = rng.choices([0, 1, 2, 3, 5], weights=[62, 14, 10, 8, 6], k=1)[0]
                    start = sub.end_date + timedelta(days=1 + gap)

                first_created = member_subs[0].created_at
                last_created = member_subs[-1].created_at
                active_now = any(
                    s.is_active
                    and s.start_date <= today <= s.end_date
                    and (s.remaining_visits is None or s.remaining_visits > 0)
                    for s in member_subs
                )
                member = Member(
                    id=member_id,
                    full_name=full_name,
                    phone=phone,
                    photo_url=None,
                    device_user_id=None,
                    status=MemberStatus.ACTIVE if active_now else MemberStatus.EXPIRED,
                    is_inside=False,
                    last_entry_at=None,
                    sync_status="SYNCED",
                    is_deleted=False,
                    created_at=first_created,
                    updated_at=last_created,
                )
                db.add(member)
                new_members.append(member)
                new_logs.append(_make_log(
                    timestamp=first_created,
                    event_type=EventType.MEMBER_CREATED.value,
                    member_id=member.id,
                    admin_id=admin_id,
                    note=f"Yangi mijoz qo'shildi: {full_name}",
                ))
                for s in member_subs:
                    tariff = next(
                        (t for t in tariffs_list if t.id == s.tariff_id), None
                    )
                    new_logs.append(_make_log(
                        timestamp=s.created_at,
                        event_type=EventType.SUBSCRIPTION_CREATED.value,
                        member_id=member.id,
                        admin_id=admin_id,
                        note=f"Yangi obuna: {tariff.name if tariff else ''}",
                    ))

        # ── 4. A couple of currently frozen members (coherent freezes) ─────
        freeze_start = today - timedelta(days=2)
        freeze_end = today + timedelta(days=2)
        candidates: list[tuple[Member, Subscription]] = []
        for m in new_members:
            if m.status != MemberStatus.ACTIVE:
                continue
            active_subs = [
                s for s in subs_by_member_new.get(m.id, [])
                if s.is_active
                and s.start_date <= today <= s.end_date
                and (s.remaining_visits is None or s.remaining_visits > 0)
            ]
            if len(active_subs) != 1:
                continue
            s = active_subs[0]
            if (
                s.tariff_id == oylik.id
                and s.start_date <= freeze_start
                and s.end_date >= freeze_end + timedelta(days=3)
            ):
                candidates.append((m, s))
        for m, s in rng.sample(candidates, k=min(2, len(candidates))):
            freeze_created = _local_to_utc(freeze_start, 10, 15, 0)
            frz = Freeze(
                id=str(uuid.uuid4()),
                subscription_id=s.id,
                start_date=freeze_start,
                end_date=freeze_end,
                days_count=(freeze_end - freeze_start).days + 1,
                status=FreezeStatus.ACTIVE,
                created_at=freeze_created,
            )
            db.add(frz)
            new_freezes.append(frz)
            m.status = MemberStatus.FROZEN
            m.updated_at = freeze_created
            new_logs.append(_make_log(
                timestamp=freeze_created,
                event_type=EventType.SUBSCRIPTION_FROZEN.value,
                member_id=m.id,
                admin_id=admin_id,
                note=(
                    f"Obuna muzlatildi: {oylik.name} "
                    f"({freeze_start.isoformat()} - {freeze_end.isoformat()})"
                ),
            ))

        db.add_all(new_subs)
        db.add_all(new_logs)
        await db.flush()

        errors, overall = await _validate_and_report(db, today, now_utc)
        _print_report(overall)
        if errors:
            print("\nVALIDATSIYA XATOLARI:")
            for err in errors:
                print("  -", err)
            await db.rollback()
            print("\nO'zgarishlar bekor qilindi (rollback).")
            return 1

        if args.apply:
            await db.commit()
            print("\nBAJARILDI: ma'lumotlar bazaga yozildi va tekshiruvdan o'tdi.")
        else:
            await db.rollback()
            print("\nDRY-RUN: hammasi tekshirildi, o'zgarishlar rollback qilindi.")
            print("Yozish uchun: python -m scripts.generate_history --apply")

    await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
