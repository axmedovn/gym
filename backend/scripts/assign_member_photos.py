"""Assign realistic profile photos to members that do not have one yet.

Portraits are downloaded from the public Random User Generator portrait set
(https://randomuser.me), optimized with the same Pillow pipeline used by the
member photo upload endpoint and stored in the ``member_photos`` table so they
survive free-hosting redeploys.  Existing photos (for example an existing member's real
upload) are left untouched.

Dry-run by default; ``--apply`` takes a full JSON backup first and commits only
after validation::

    python -m scripts.assign_member_photos            # preview, rollback
    python -m scripts.assign_member_photos --apply    # backup + write
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import random
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image
from sqlalchemy import select

from scripts.backup_database import collect_backup, load_database_env, write_backup

SEED = 20261230
PORTRAIT_URL = "https://randomuser.me/api/portraits/{gender}/{index}.jpg"
MAX_INDEX = 100  # indices 0..99 are available for each gender
MAX_DOWNLOAD_ATTEMPTS = 4

# Same lists as generate_history.py; used only to pick a matching portrait pool.
FEMALE_FIRST_NAMES = {
    "Aisha", "Aziza", "Barno", "Dilafruz", "Dilbar", "Dildora", "Dilnoza",
    "Dilorom", "Dinora", "Feruza", "Fotima", "Gavhar", "Gulbahor",
    "Gulnora", "Gulnoza", "Hulkar", "Iroda", "Kamola", "Laylo", "Lola",
    "Madina", "Malika", "Manzura", "Marjona", "Mashhura", "Mohira",
    "Mukaddas", "Muslima", "Nafisa", "Nargiza", "Nigora", "Nozima", "Oydin",
    "Ozoda", "Rayhona", "Ruxsora", "Sabina", "Sadoqat", "Saida", "Sanobar",
    "Sevara", "Shahlo", "Shahnoza", "Shohida", "Sitora", "Tursunoy",
    "Umida", "Vasila", "Xurshida", "Yulduz", "Zarina", "Zebo", "Zulfiya",
    "Zuhra",
}


def _download_and_optimize(gender: str, index: int) -> tuple[str, int, bytes, str]:
    from app.services.image_service import optimize_face_image_sync

    url = PORTRAIT_URL.format(gender=gender, index=index)
    last_error: Exception | None = None
    for attempt in range(MAX_DOWNLOAD_ATTEMPTS):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; GymSystem/1.0)"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
            if not raw:
                raise ValueError("empty response")
            optimized = optimize_face_image_sync(raw)
            return gender, index, optimized, url
        except Exception as exc:  # noqa: BLE001 - retry network/HTTP errors
            last_error = exc
            time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"Rasm yuklab bo'lmadi: {url} ({last_error})")


async def _validate(db, expected_members: int) -> tuple[list[str], dict]:
    from sqlalchemy.orm import selectinload  # noqa: F401

    from app.models.member import Member
    from app.models.member_photo import MemberPhoto

    errors: list[str] = []
    members = (await db.execute(
        select(Member).where(Member.is_deleted == False)
    )).scalars().all()
    photos = (await db.execute(select(MemberPhoto))).scalars().all()
    photo_by_id = {p.member_id: p for p in photos}

    if len(members) != expected_members:
        errors.append(f"Mijozlar soni o'zgardi: {len(members)} != {expected_members}")

    hashes: dict[str, str] = {}
    total_bytes = 0
    for member in members:
        expected_url = f"/static/photos/{member.id}.jpg"
        if not member.photo_url:
            errors.append(f"Rasm URL yo'q: {member.full_name}")
            continue
        if not member.photo_url.startswith("/static/photos/"):
            errors.append(f"Rasm URL noto'g'ri: {member.full_name} -> {member.photo_url}")
        row = photo_by_id.get(member.id)
        if not row or not row.data:
            errors.append(f"member_photos yozuvi yo'q: {member.full_name}")
            continue
        try:
            image = Image.open(io.BytesIO(row.data))
            image.load()
            if image.format != "JPEG" or min(image.size) < 80:
                errors.append(
                    f"Rasm formati o'lchami noto'g'ri: {member.full_name} "
                    f"{image.format} {image.size}"
                )
            image.close()
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Rasm o'qilmadi: {member.full_name} ({exc})")
        if len(row.data) > 200 * 1024:
            errors.append(f"Rasm 200 KB dan katta: {member.full_name}")
        total_bytes += len(row.data)
        digest = hashlib.sha1(row.data).hexdigest()
        if digest in hashes:
            errors.append(
                f"Bir xil rasm takrorlangan: {member.full_name} va {hashes[digest]}"
            )
        hashes[digest] = member.full_name
        if member.photo_url != expected_url and member.id not in LEGACY_PHOTO_IDS:
            errors.append(f"Rasm URL kutilganidek emas: {member.full_name} -> {member.photo_url}")

    return errors, {
        "members": len(members),
        "photos": len(photos),
        "unique_photos": len(hashes),
        "total_bytes": total_bytes,
    }


# Filled in main() with ids that already had a photo before this script ran.
LEGACY_PHOTO_IDS: set[str] = set()


async def main() -> int:
    parser = argparse.ArgumentParser(description="Assign internet portraits to members")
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
    from app.models.member import Member
    from app.models.member_photo import MemberPhoto

    if settings.DATABASE_URL.startswith("sqlite"):
        from app.core.database import Base

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    if args.apply:
        print("Yozishdan oldin to'liq zaxira nusxasi olinmoqda...")
        backup_dump = await collect_backup(engine, settings.DATABASE_URL)
        backup_path = write_backup(backup_dump, args.backup_dir)
        print("Zaxira saqlandi:", backup_path)

    async with AsyncSessionLocal() as db:
        members = (await db.execute(
            select(Member)
            .where(Member.is_deleted == False)
            .order_by(Member.created_at, Member.id)
        )).scalars().all()
        existing_photo_ids = set((await db.execute(
            select(MemberPhoto.member_id)
        )).scalars().all())

        pending = [
            m for m in members
            if not (m.photo_url and m.id in existing_photo_ids)
        ]
        LEGACY_PHOTO_IDS.update(
            m.id for m in members
            if m.id not in {p.id for p in pending} and m.photo_url
        )
        print(
            f"Mijozlar: {len(members)}, rasmi bor: {len(members) - len(pending)}, "
            f"rasm qo'yiladi: {len(pending)}"
        )
        if not pending:
            print("Barcha mijozlarda rasm mavjud.")
            await engine.dispose()
            return 0

        female = [m for m in pending if m.full_name.split()[0] in FEMALE_FIRST_NAMES]
        male = [m for m in pending if m.full_name.split()[0] not in FEMALE_FIRST_NAMES]
        if len(female) > MAX_INDEX or len(male) > MAX_INDEX:
            print(
                "XATO: Tanlangan jinsdagi rasmlar soni 100 tadan oshdi "
                f"(ayollar={len(female)}, erkaklar={len(male)})."
            )
            await engine.dispose()
            return 2

        rng = random.Random(SEED)

        def _fetch_pool(gender: str, needed: int) -> list[bytes]:
            """Download a gender's portrait pool and return unique images."""
            print(f"  {gender}: rasm havzasi yuklanmoqda...")
            indices = list(range(MAX_INDEX))
            with ThreadPoolExecutor(max_workers=6) as pool:
                futures = [
                    pool.submit(_download_and_optimize, gender, index)
                    for index in indices
                ]
                unique: dict[str, bytes] = {}
                failed = 0
                for future in futures:
                    try:
                        _g, _i, optimized, _url = future.result()
                    except Exception:  # noqa: BLE001 - skip missing pool entries
                        failed += 1
                        continue
                    unique.setdefault(hashlib.sha1(optimized).hexdigest(), optimized)
            images = list(unique.values())
            print(f"  {gender}: {len(images)} ta noyob rasm (xato: {failed})")
            if len(images) < needed:
                raise RuntimeError(
                    f"{gender} havzasida yetarli noyob rasm yo'q: "
                    f"{len(images)} < {needed}"
                )
            rng.shuffle(images)
            return images[:needed]

        try:
            female_images = _fetch_pool("women", len(female)) if female else []
            male_images = _fetch_pool("men", len(male)) if male else []
        except Exception as exc:  # noqa: BLE001
            print(f"XATO: {exc}")
            await db.rollback()
            await engine.dispose()
            return 1

        rng.shuffle(female)
        rng.shuffle(male)
        tasks: list[tuple[Member, bytes]] = []
        tasks.extend(zip(female, female_images))
        tasks.extend(zip(male, male_images))

        now = datetime.now(timezone.utc)
        for member, optimized in tasks:
            row = await db.get(MemberPhoto, member.id)
            if row:
                row.data = optimized
                row.mime_type = "image/jpeg"
                row.updated_at = now
            else:
                db.add(MemberPhoto(
                    member_id=member.id,
                    mime_type="image/jpeg",
                    data=optimized,
                    updated_at=now,
                ))
            member.photo_url = f"/static/photos/{member.id}.jpg"
            member.updated_at = now

        await db.flush()
        errors, report = await _validate(db, expected_members=len(members))
        print(
            f"\nTekshiruv: mijozlar={report['members']}, rasmlar={report['photos']}, "
            f"noyob={report['unique_photos']}, hajm={report['total_bytes'] / 1024:.1f} KB"
        )
        print(f"  Ayollar: {len(female)} ta, erkaklar: {len(male)} ta")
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
            print("\nBAJARILDI: rasmlar bazaga yozildi va tekshiruvdan o'tdi.")
        else:
            await db.rollback()
            print("\nDRY-RUN: hammasi tekshirildi, o'zgarishlar rollback qilindi.")
            print("Yozish uchun: python -m scripts.assign_member_photos --apply")

    await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
