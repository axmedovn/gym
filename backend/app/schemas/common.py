"""Shared Pydantic helpers."""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import BeforeValidator


def _attach_utc(value: object) -> object:
    """SQLite stores tz-aware columns as naive values; expose them as UTC."""
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


# Use this type for every datetime that is returned by the API.  It guarantees
# an explicit offset (e.g. 2026-10-30T09:00:00+00:00) so JavaScript clients do
# not accidentally interpret UTC values as local time.
UTCDatetime = Annotated[datetime, BeforeValidator(_attach_utc)]
