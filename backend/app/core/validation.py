"""Shared input normalization helpers."""

import re

_PHONE_FORMAT = re.compile(r"^\+?[0-9 ()\-]+$")


def normalize_phone(value: str) -> str:
    """Strip formatting characters while keeping the leading + if present."""
    raw = (value or "").strip()
    phone = "".join(ch for ch in raw if ch not in " -()")
    if not _PHONE_FORMAT.fullmatch(raw) or sum(ch.isdigit() for ch in phone) < 5:
        raise ValueError("Telefon raqami faqat raqamlardan iborat bo'lishi kerak")
    if len(phone) > 30:
        raise ValueError("Telefon raqami juda uzun")
    return phone
