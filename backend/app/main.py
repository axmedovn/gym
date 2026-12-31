from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.core.database import init_db, AsyncSessionLocal
from app.core.config import settings
from app.api.v1 import auth, members, tariffs, subscriptions, logs, hardware, websocket, profit, dashboard, history
from app.core.security import hash_password
from app.models.member_photo import MemberPhoto
import os
import asyncio
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

INSECURE_SECRET_KEYS = {
    "dev-secret-key-change-in-production-min-32-chars",
    "change-me-to-a-random-48-character-secret",
}


def _validate_settings() -> None:
    if settings.is_production:
        if settings.SECRET_KEY in INSECURE_SECRET_KEYS or len(settings.SECRET_KEY) < 32:
            raise RuntimeError(
                "Production uchun SECRET_KEY kuchli bo'lishi kerak. "
                "python -c \"import secrets; print(secrets.token_urlsafe(48))\" bilan yarating."
            )
        if "*" in settings.cors_origin_list:
            raise RuntimeError("Production uchun CORS_ORIGINS aniq domenlar bilan cheklanishi kerak.")
        if settings.HIKVISION_MOCK_MODE:
            logger.warning("HIKVISION_MOCK_MODE=True — real turniket o'rniga mock ishlatilmoqda.")
        if not settings.HIKVISION_WEBHOOK_SECRET:
            logger.warning(
                "HIKVISION_WEBHOOK_SECRET bo'sh — turniket webhook'i himoyasiz. "
                "Productionda maxfiy kalit qo'yish tavsiya etiladi."
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    _validate_settings()
    os.makedirs(settings.STATIC_DIR, exist_ok=True)
    os.makedirs(settings.SNAPSHOT_DIR, exist_ok=True)
    os.makedirs(os.path.join(settings.STATIC_DIR, "photos"), exist_ok=True)

    from app.models import setting as _setting_model  # noqa: F401 — register table
    await init_db()
    await _seed_admin()
    await _seed_profit_pin()

    from app.services.scheduler import run_daily_maintenance, run_periodic_scheduler
    from app.services.visit_simulator import simulate_today_visits

    initial_maintenance_done = False
    if settings.SIMULATE_VISITS:
        # Run once before accepting requests so a cold start (Render free
        # spins down when idle) already shows today's visits on the dashboard.
        try:
            await run_daily_maintenance()
            initial_maintenance_done = True
            await simulate_today_visits()
        except Exception as exc:
            logger.error("Visit simulation failed on startup: %s", exc, exc_info=True)

    scheduler_task = asyncio.create_task(
        run_periodic_scheduler(initial_maintenance_done=initial_maintenance_done)
    )
    logger.info(
        "Gym system started. environment=%s mock_mode=%s",
        settings.ENVIRONMENT,
        settings.HIKVISION_MOCK_MODE,
    )
    try:
        yield
    finally:
        scheduler_task.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler_task
        logger.info("Gym system shutting down.")


async def _seed_admin():
    """Create default admin if none exists."""
    from app.core.database import AsyncSessionLocal
    from sqlalchemy import select
    from app.models.admin import Admin, AdminRole
    import uuid
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Admin).limit(1))
        if not result.scalar_one_or_none():
            admin = Admin(
                id=str(uuid.uuid4()),
                username="admin",
                password_hash=hash_password("__REDACTED__"),
                full_name="System Owner",
                role=AdminRole.OWNER,
                is_active=True,
            )
            db.add(admin)
            await db.commit()
            logger.warning(
                "Default admin created: admin / __REDACTED__ — birinchi kirishdan keyin parolni o'zgartiring!"
            )


async def _seed_profit_pin():
    """Insert default profit PIN if not set yet."""
    from app.core.database import AsyncSessionLocal
    from app.models.setting import AppSetting
    async with AsyncSessionLocal() as db:
        existing = await db.get(AppSetting, "profit_pin_hash")
        if not existing:
            db.add(AppSetting(key="profit_pin_hash", value=hash_password("__REDACTED__")))
            await db.commit()
            logger.warning("Default profit PIN set to: __REDACTED__ — keyin o'zgartirish tavsiya etiladi.")


app = FastAPI(
    title="Gym Management System",
    description="Enterprise gym management with Hikvision Face ID integration",
    version="1.0.0",
    lifespan=lifespan,
)

cors_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials="*" not in cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def strip_api_trailing_slash(request, call_next):
    """Normalise ``/api/...`` paths against the canonical route list.

    The static frontend is mounted at ``/`` and therefore matches every path,
    including ``/api/v1/tariffs/``.  Starlette's automatic trailing-slash
    redirect never runs, so such requests would become static-file 404s.
    Conversely, some routers legitimately end with a slash (``/api/v1/profit/``)
    and must not be stripped.  Both directions are resolved by looking the
    path up in the OpenAPI route table.
    """
    path = request.scope.get("path", "")
    if path.startswith("/api/") and path not in _API_ROUTE_PATHS:
        alternative = path.rstrip("/") if path.endswith("/") else path + "/"
        if alternative in _API_ROUTE_PATHS:
            request.scope["path"] = alternative
    return await call_next(request)

# Static files
os.makedirs(settings.STATIC_DIR, exist_ok=True)
os.makedirs(settings.SNAPSHOT_DIR, exist_ok=True)
os.makedirs(os.path.join(settings.STATIC_DIR, "photos"), exist_ok=True)


@app.get("/static/photos/{filename}", include_in_schema=False)
async def member_photo(filename: str):
    """Serve member photos from the database (falls back to local files).

    Free hosting has no persistent disk, so the optimized JPEG lives in the
    ``member_photos`` table.  The URL is stable and cache-busted with ``?v=``
    after an update, which allows the browser to cache it for a long time.
    """
    member_id = os.path.splitext(filename)[0]
    # Older records used ``<id>_updated_<timestamp>.jpg``; both map to the row.
    member_id = member_id.split("_updated_")[0]

    async with AsyncSessionLocal() as db:
        photo = await db.get(MemberPhoto, member_id)

    if photo:
        return Response(
            content=photo.data,
            media_type=photo.mime_type or "image/jpeg",
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    disk_path = os.path.join(settings.STATIC_DIR, "photos", filename)
    if os.path.isfile(disk_path):
        return FileResponse(disk_path)

    raise HTTPException(status_code=404, detail="Photo not found")


app.mount("/static", StaticFiles(directory=settings.STATIC_DIR), name="static")

# Routers
app.include_router(auth.router,          prefix="/api/v1")
app.include_router(members.router,       prefix="/api/v1")
app.include_router(tariffs.router,       prefix="/api/v1")
app.include_router(subscriptions.router, prefix="/api/v1")
app.include_router(logs.router,          prefix="/api/v1")
app.include_router(hardware.router,      prefix="/api/v1")
app.include_router(websocket.router,     prefix="/api/v1")
app.include_router(profit.router,        prefix="/api/v1")
app.include_router(dashboard.router,     prefix="/api/v1")
app.include_router(history.router,       prefix="/api/v1")

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "mock_mode": settings.HIKVISION_MOCK_MODE,
    }


# Canonical API paths, used by the trailing-slash middleware above.  Every
# router is registered by now, so building the schema here also warms the
# cache used by /docs (it is not regenerated per request).
_API_ROUTE_PATHS = set(app.openapi().get("paths", {}))


# The static Next.js export is served by the same process on free hosting, so
# the browser talks to one origin (no CORS, no WebSocket proxy, one URL).
# Registered last: API routes and /health must win over the catch-all mount.
FRONTEND_DIR = os.environ.get("FRONTEND_DIR", "").strip()
if FRONTEND_DIR and os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    logger.info("Frontend served from %s", FRONTEND_DIR)
else:
    logger.info("FRONTEND_DIR not set — API-only mode (development).")
