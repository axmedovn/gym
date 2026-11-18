import asyncio
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import DBAPIError
from app.core.config import settings

logger = logging.getLogger(__name__)

# Neon suspends free databases after inactivity; the first connection might
# arrive while Postgres is still starting ("the database system is starting
# up").  Those errors are transient, unlike bad credentials or a wrong host.
_RETRYABLE_DB_MARKERS = (
    "starting up",
    "connection refused",
    "could not connect",
    "connection timeout",
    "timeout expired",
    "server closed the connection",
    "terminating connection",
    "connection reset",
)


def _is_retryable_db_error(exc: Exception) -> bool:
    message = str(getattr(exc, "orig", exc)).lower()
    return any(marker in message for marker in _RETRYABLE_DB_MARKERS)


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

    async def _read_tables(attempts: int = 15, delay: float = 2.0) -> set[str]:
        """Wait for a cold/suspended database instead of crash-looping.

        Neon wakes up on the first connection; Render restarts the container if
        startup raises, so retrying for ~30 seconds turns a cold start into a
        slightly slower boot rather than a failed deploy.
        """
        for attempt in range(1, attempts + 1):
            try:
                async with engine.connect() as conn:
                    return await conn.run_sync(_tables)
            except DBAPIError as exc:
                if attempt == attempts or not _is_retryable_db_error(exc):
                    raise
                logger.warning(
                    "Baza hali tayyor emas (%s). %.0f soniyadan keyin qayta urinish (%s/%s).",
                    getattr(exc, "orig", exc), delay, attempt, attempts,
                )
                await asyncio.sleep(delay)
        raise RuntimeError("Bazaga ulanib bo'lmadi")

    tables = await _read_tables()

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
