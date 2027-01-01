"""Copy the local SQLite database into Postgres (Neon / Render).

Run from the ``backend`` directory:

    python -m scripts.migrate_sqlite_to_postgres

The destination URL is read from ``DATABASE_URL`` or, when that variable is
not set, from ``backend/.env.neon`` (one ``DATABASE_URL=...`` line).  Keeping
it in a git-ignored file avoids pasting the Neon password into a terminal or
chat.  You can also set it explicitly:

    set DATABASE_URL=postgresql://user:pass@host/db?sslmode=require

Optional environment variables:
    SQLITE_PATH   path to the source database   (default: ./gym.db)
    PHOTOS_DIR    folder with member JPEGs      (default: ./static/photos)
    FORCE=1       allow copying into a non-empty destination

The destination schema is created with the project's Alembic migrations.
Rows whose foreign keys point at missing parents (for example the old orphan
subscription) are reported and skipped instead of aborting the whole copy.
"""
from __future__ import annotations

import asyncio
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from sqlalchemy import MetaData, func, select
from sqlalchemy.ext.asyncio import create_async_engine

TABLES = [
    "admins",
    "tariffs",
    "members",
    "subscriptions",
    "freezes",
    "access_logs",
    "app_settings",
    "hardware_sync_tasks",
]

PHOTO_RE = re.compile(r"^(?P<member>[0-9a-fA-F-]{36})(?:_updated_(?P<ts>\d+))?\.(?P<ext>jpe?g|png)$", re.IGNORECASE)

MIME_BY_EXT = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


def _clean_value(column: sa.Column, value):
    if isinstance(value, datetime) and value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    if isinstance(value, float) and isinstance(column.type, sa.Numeric) and not isinstance(column.type, sa.Float):
        value = Decimal(str(value))
    return value


def _clean_row(table: sa.Table, row: dict) -> dict:
    return {key: _clean_value(table.c[key], value) for key, value in row.items()}


async def _count(conn, table: sa.Table) -> int:
    return int((await conn.execute(select(func.count()).select_from(table))).scalar_one())


async def _copy_table(src, dst, src_tables, dst_tables, name: str, skipped: list[str]) -> int:
    if name not in src_tables:
        return 0
    src_table = src_tables[name]
    dst_table = dst_tables[name]

    rows = (await src.execute(select(src_table))).mappings().all()
    if not rows:
        return 0

    # Drop rows whose parent is missing (legacy data can contain orphans).
    fk_checks = []
    for fk in dst_table.foreign_keys:
        parent = fk.column.table.name
        if parent == name:
            continue
        fk_checks.append((fk.parent.name, parent, fk.column.name))

    valid: dict[tuple[str, str], set] = {}
    for _, parent, parent_col in fk_checks:
        key = (parent, parent_col)
        if key not in valid:
            values = (await dst.execute(select(dst_tables[parent].c[parent_col]))).scalars().all()
            valid[key] = set(values)

    cleaned: list[dict] = []
    for row in rows:
        record = _clean_row(src_table, dict(row))
        keep = True
        for local_col, parent, parent_col in fk_checks:
            value = record.get(local_col)
            if value is None or value in valid[(parent, parent_col)]:
                continue
            if dst_table.c[local_col].nullable:
                record[local_col] = None
            else:
                skipped.append(f"{name}: {local_col}={value!r} (parent {parent} topilmadi)")
                keep = False
                break
        if keep:
            cleaned.append(record)

    for start in range(0, len(cleaned), 200):
        await dst.execute(dst_table.insert(), cleaned[start:start + 200])
    return len(cleaned)


def _collect_photos(photos_dir: Path) -> dict[str, tuple[Path, str]]:
    latest: dict[str, tuple[int, Path, str]] = {}
    if not photos_dir.is_dir():
        return {}
    for file in photos_dir.iterdir():
        match = PHOTO_RE.match(file.name)
        if not match:
            continue
        member_id = match.group("member")
        stamp = int(match.group("ts") or 0)
        if member_id not in latest or stamp >= latest[member_id][0]:
            mime = MIME_BY_EXT[match.group("ext").lower()]
            latest[member_id] = (stamp, file, mime)
    return {member_id: (path, mime) for member_id, (_, path, mime) in latest.items()}


async def _copy_photos(src, dst, dst_tables, photos_dir: Path) -> int:
    if "member_photos" not in dst_tables or "members" not in dst_tables:
        return 0

    member_ids = set((await dst.execute(select(dst_tables["members"].c.id))).scalars().all())
    photos = _collect_photos(photos_dir)
    copied = 0
    for member_id, (path, mime) in photos.items():
        if member_id not in member_ids:
            continue
        await dst.execute(
            dst_tables["member_photos"].insert(),
            [{
                "member_id": member_id,
                "mime_type": mime,
                "data": path.read_bytes(),
                "updated_at": datetime.now(timezone.utc),
            }],
        )
        copied += 1

    # A member may still point at a photo that no longer exists (for example
    # a PNG from an older version).  Clear those dead links so the UI falls
    # back to the initials avatar instead of a broken image.
    await dst.execute(
        dst_tables["members"].update()
        .where(
            dst_tables["members"].c.photo_url.is_not(None),
            dst_tables["members"].c.id.not_in(select(dst_tables["member_photos"].c.member_id)),
        )
        .values(photo_url=None)
    )
    return copied


def _load_neon_env() -> None:
    """Read ``backend/.env.neon`` when DATABASE_URL is not exported.

    The Neon password is a secret: keeping it in a git-ignored file means it
    never ends up in shell history, a screenshot or a chat message.
    """
    if os.environ.get("DATABASE_URL"):
        return
    env_file = Path(__file__).resolve().parents[1] / ".env.neon"
    if not env_file.is_file():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() != "DATABASE_URL":
            continue
        value = value.strip().strip('"').strip("'")
        if value:
            os.environ["DATABASE_URL"] = value
        return


async def main() -> int:
    _load_neon_env()

    from app.core.config import settings
    from app.core.database import _alembic_config, engine

    if not settings.is_postgres:
        print("XATO: DATABASE_URL Postgres manziliga sozlanmagan.")
        print("Namuna: postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require")
        return 2

    sqlite_path = Path(os.environ.get("SQLITE_PATH", "./gym.db")).resolve()
    if not sqlite_path.is_file():
        print(f"XATO: SQLite baza topilmadi: {sqlite_path}")
        return 2

    print(f"Manba : {sqlite_path}")
    print(f"Manzil: {settings.DATABASE_URL.split('@')[-1]}")
    print("Alembic migratsiyalari qo'llanmoqda...")
    await asyncio.to_thread(lambda: command.upgrade(_alembic_config(), "head"))

    source_engine = create_async_engine(f"sqlite+aiosqlite:///{sqlite_path.as_posix()}")
    src_meta = MetaData()
    dst_meta = MetaData()

    skipped: list[str] = []

    async with source_engine.connect() as src, engine.begin() as dst:
        available = set(await src.run_sync(lambda sync: sa.inspect(sync).get_table_names()))
        await dst.run_sync(
            lambda sync: src_meta.reflect(bind=sync, only=[t for t in TABLES if t in available])
        )
        await dst.run_sync(lambda sync: dst_meta.reflect(bind=sync, only=TABLES + ["member_photos"]))

        existing = {name: await _count(dst, dst_meta.tables[name]) for name in TABLES}
        non_empty = {name: count for name, count in existing.items() if count}

        # A fresh deployment seeds exactly one admin and the initial profit PIN
        # at startup.  Those two rows must not force FORCE=1 (which would wipe
        # real data if the site has already been used).
        seed_only = (
            set(non_empty) <= {"admins", "app_settings"}
            and non_empty.get("admins", 0) <= 1
            and non_empty.get("app_settings", 0) <= 1
        )
        if non_empty and seed_only:
            print("Manzil bazasida faqat boshlang'ich admin/PIN bor — ular manba bilan almashtiriladi.")
            for name in ("app_settings", "admins"):
                await dst.execute(dst_meta.tables[name].delete())
            non_empty = {}

        if non_empty and os.environ.get("FORCE") != "1":
            print("XATO: manzil bazasi bo'sh emas:", non_empty)
            print("Avval tozalang yoki FORCE=1 bilan qayta ishga tushiring.")
            return 3
        if non_empty:
            for name in reversed(TABLES + ["member_photos"]):
                if name in dst_meta.tables:
                    await dst.execute(dst_meta.tables[name].delete())

        total = 0
        for name in TABLES:
            copied = await _copy_table(src, dst, src_meta.tables, dst_meta.tables, name, skipped)
            total += copied
            print(f"  {name:22} {copied:5} qator")

        photos_dir = Path(os.environ.get("PHOTOS_DIR", "./static/photos"))
        photos = await _copy_photos(src, dst, dst_meta.tables, photos_dir)
        print(f"  {'member_photos':22} {photos:5} rasm")

    await source_engine.dispose()
    await engine.dispose()

    if skipped:
        print("\nO'tkazib yuborilgan qatorlar (buzilgan bog'lanish):")
        for line in skipped:
            print("  -", line)

    print(f"\nTayyor: {total} qator va {photos} rasm ko'chirildi.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
