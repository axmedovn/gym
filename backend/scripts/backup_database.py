"""Dump the whole gym database into a single JSON file.

Run from the ``backend`` directory:

    python -m scripts.backup_database
    python -m scripts.backup_database --out D:\\backups

The connection string is read from ``DATABASE_URL`` or ``backend/.env.neon``.
The output folder is never committed (``backups/`` is git-ignored).  The dump
is meant as a safety copy before maintenance scripts touch production data.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine


def load_database_env() -> None:
    """Read ``backend/.env.neon`` when DATABASE_URL is not exported."""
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


def _json_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"__base64__": base64.b64encode(bytes(value)).decode("ascii")}
    return str(value)


async def collect_backup(engine, database_url: str) -> dict:
    """Read every table into a JSON-serialisable dictionary."""
    url_parts = urlsplit(database_url.replace("+asyncpg", ""))
    dump: dict = {
        "backup_created_at": datetime.now(timezone.utc).isoformat(),
        "database_host": url_parts.hostname,
        "database_name": (url_parts.path or "").lstrip("/"),
        "tables": {},
        "counts": {},
    }
    async with engine.connect() as conn:
        table_names = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).get_table_names()
        )
        for table in sorted(table_names):
            result = await conn.execute(text(f'SELECT * FROM "{table}"'))
            rows = [
                {key: _json_value(value) for key, value in row._mapping.items()}
                for row in result.fetchall()
            ]
            dump["tables"][table] = rows
            dump["counts"][table] = len(rows)
    return dump


def write_backup(dump: dict, out_dir: str | Path) -> Path:
    """Write a backup dictionary into a timestamped JSON file."""
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_file = folder / f"gym-backup-{stamp}.json"
    out_file.write_text(
        json.dumps(dump, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return out_file


async def main() -> int:
    parser = argparse.ArgumentParser(description="Backup gym database to JSON")
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parents[2] / "backups"),
        help="Folder for the backup file (default: repo backups/)",
    )
    args = parser.parse_args()

    load_database_env()
    os.chdir(Path(__file__).resolve().parents[1])

    from app.core.config import settings

    if not settings.is_postgres:
        print("OGOHLANTIRISH: DATABASE_URL Postgres emas:", settings.DATABASE_URL.split("@")[-1])

    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    dump = await collect_backup(engine, settings.DATABASE_URL)
    await engine.dispose()

    out_file = write_backup(dump, args.out)
    print("Zaxira nusxa saqlandi:", out_file)
    for table in sorted(dump["counts"]):
        print(f"  {table:22} {dump['counts'][table]:5} qator")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
