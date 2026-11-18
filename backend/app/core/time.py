"""Shared time helpers.

The gym operates in Uzbekistan (UTC+5, no DST).  All database timestamps are
stored in UTC, while business dates (subscription start/end, freezes) are
interpreted in local Tashkent time.  Keeping those two concepts separate avoids
off-by-one-day bugs when the server itself runs in UTC.
"""

from datetime import date, datetime, timedelta, timezone

# Uzbekistan has used a fixed UTC+5 offset since 1992 (no daylight saving).
TASHKENT_TZ = timezone(timedelta(hours=5))
UTC = timezone.utc


def now_utc() -> datetime:
    return datetime.now(UTC)


def today_local() -> date:
    """Today's date in Tashkent, regardless of the server timezone."""
    return datetime.now(TASHKENT_TZ).date()


def ensure_utc(value: datetime | None) -> datetime | None:
    """Attach UTC to naive datetimes (SQLite returns naive values)."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def iso_utc(value: datetime | None) -> str | None:
    value = ensure_utc(value)
    return value.isoformat() if value else None


def inclusive_days(start: date, end: date) -> int:
    """Number of calendar days covered by an inclusive [start, end] range."""
    if end < start:
        return 0
    return (end - start).days + 1


def local_day_bounds_utc(day: date | None = None) -> tuple[datetime, datetime]:
    """Return [start, end) of a Tashkent calendar day as UTC datetimes."""
    target = day or today_local()
    start_local = datetime(target.year, target.month, target.day, tzinfo=TASHKENT_TZ)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)
