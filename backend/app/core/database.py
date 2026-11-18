import asyncio
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event, inspect, text
from app.core.config import settings

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
APP_TABLES = {
    "admins",
    "members",
    "member_photos",
    "tariffs",
    "subscriptions",
    "freezes",
    "access_logs",
    "app_settings",
    "hardware_sync_tasks",
}

_is_sqlite = "sqlite" in settings.DATABASE_URL
# Neon's "-pooler" endpoint runs PgBouncer in transaction mode, where asyncpg's
# server-side prepared statements are unsafe.
_is_pooled = "-pooler" in settings.DATABASE_URL

_engine_kwargs: dict = {"echo": False}
if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30.0}
else:
    # Free managed databases (Neon) suspend after inactivity; stale pooled
    # connections must be replaced instead of raising on first request.
    _engine_kwargs.update(pool_pre_ping=True, pool_recycle=300, pool_size=5, max_overflow=5)
    _engine_kwargs["connect_args"] = (
        {"prepared_statement_cache_size": 0} if _is_pooled else {}
    )

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

if _is_sqlite:
    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA busy_timeout=30000;")
        cursor.close()

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def _alembic_config():
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("prepend_sys_path", str(BACKEND_DIR))
    cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
    return cfg


def _stamp_existing_database(connection, revision: str) -> None:
    connection.execute(text(
        "CREATE TABLE IF NOT EXISTS alembic_version ("
        "version_num VARCHAR(32) NOT NULL, "
        "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"
    ))
    connection.execute(text("DELETE FROM alembic_version"))
    connection.execute(
        text("INSERT INTO alembic_version (version_num) VALUES (:revision)"),
        {"revision": revision},
    )


def _base_revision() -> str:
    """Return the first Alembic revision.

    Legacy databases are stamped with the *base*, not head, so every follow-up
    migration (including schema normalization) still runs after stamping.
    """
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(_alembic_config())
    base = script.get_base()
    if not base:
        raise RuntimeError("Alembic boshlang'ich revision topilmadi")
    return base


def _upgrade_to_head() -> None:
    from alembic import command

    command.upgrade(_alembic_config(), "head")


async def init_db():
    """Apply Alembic migrations, stamping databases created before Alembic.

    The project previously used ``Base.metadata.create_all``.  Existing gym
    databases therefore have all application tables but no ``alembic_version``
    row.  Those databases are stamped with the initial revision so future
    migrations can be applied safely without recreating or losing data.
    """
    import app.models  # noqa: F401 — register tables on Base.metadata

    def _tables(sync_conn) -> set[str]:
        return set(inspect(sync_conn).get_table_names())

    async with engine.connect() as conn:
        tables = await conn.run_sync(_tables)

    if tables & APP_TABLES and "alembic_version" not in tables:
        missing = APP_TABLES - tables
        if missing:
            logger.warning("Eski bazada yetishmayotgan jadvallar yaratilmoqda: %s", ", ".join(sorted(missing)))
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        revision = await asyncio.to_thread(_base_revision)
        async with engine.begin() as conn:
            await conn.run_sync(_stamp_existing_database, revision)
        logger.info("Mavjud baza Alembic revision %s bilan belgilandi.", revision)

    await asyncio.to_thread(_upgrade_to_head)
    logger.info("Database migrations applied.")
