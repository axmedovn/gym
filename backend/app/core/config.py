from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Runtime
    ENVIRONMENT: str = "development"  # development | production

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./gym.db"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Accept the URL exactly as Neon/Render hand it out.

        Those dashboards copy ``postgresql://...?sslmode=require`` (a libpq
        URL).  SQLAlchemy needs the ``+asyncpg`` driver, and asyncpg spells the
        option ``ssl=`` instead of ``sslmode=``.  Normalising here means the
        user can paste the string without editing it.
        """
        if not isinstance(value, str) or not value:
            return value
        value = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                value = "postgresql+asyncpg://" + value[len(prefix):]
                break
        if not value.startswith("postgresql+asyncpg://"):
            return value

        parts = urlsplit(value)
        pairs = parse_qsl(parts.query, keep_blank_values=True)
        sslmode = next((v for k, v in pairs if k == "sslmode"), None)
        kept = [(k, v) for k, v in pairs if k not in {"sslmode", "channel_binding"}]
        if sslmode and not any(k == "ssl" for k, _ in kept):
            kept.append(("ssl", sslmode))
        elif not sslmode and (parts.hostname or "").endswith((".neon.tech", ".render.com")):
            kept.append(("ssl", "require"))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")


    # Security
    SECRET_KEY: str = "dev-secret-key-change-in-production-min-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    # "Remember me" on a personal phone.  365 days: one login per device per
    # year.  Emergency revoke: change SECRET_KEY in Render, which invalidates
    # every existing token at once.
    REMEMBER_ME_EXPIRE_MINUTES: int = 60 * 24 * 365
    # Comma separated list. Use "*" only if you really know what you are doing.
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:3001"
    # First-run bootstrap credentials.  Passwords/PINs are never hardcoded:
    # when empty, strong random values are generated and printed once in the
    # startup logs.  Set them in the hosting dashboard to choose your own.
    INITIAL_ADMIN_USERNAME: str = "admin"
    INITIAL_ADMIN_PASSWORD: str = ""
    INITIAL_PROFIT_PIN: str = ""

    # Hikvision
    HIKVISION_HOST: str = "192.168.1.64"
    HIKVISION_PORT: int = 80
    HIKVISION_USERNAME: str = "admin"
    HIKVISION_PASSWORD: str = "Admin12345"
    HIKVISION_MOCK_MODE: bool = True
    # Optional shared secret. When set, the device webhook must send it in the
    # X-Webhook-Secret header (or ?secret= query parameter).
    HIKVISION_WEBHOOK_SECRET: str = ""
    # Generate realistic attendance for the current day while no real
    # turnstile is connected (production demo data).  Set to false once a
    # physical terminal is wired up so real events are not mixed with simulated.
    SIMULATE_VISITS: bool = True

    # Gym
    GYM_CAPACITY: int = 100

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ALERT_CHAT_ID: str = ""

    # Storage
    STATIC_DIR: str = "./static"
    SNAPSHOT_DIR: str = "./static/snapshots"

    @property
    def HIKVISION_BASE_URL(self) -> str:
        return f"http://{self.HIKVISION_HOST}:{self.HIKVISION_PORT}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
