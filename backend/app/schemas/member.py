from pydantic import BaseModel, Field, field_validator
from typing import Optional
from app.models.member import MemberStatus
from app.core.validation import normalize_phone
from app.schemas.common import UTCDatetime


def _clean_phone(value: str) -> str:
    return normalize_phone(value)


class MemberUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone: Optional[str] = None
    photo_url: Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("Full name cannot be null")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty")
        return cleaned

    @field_validator("phone")
    @classmethod
    def clean_optional_phone(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("Phone cannot be null")
        return _clean_phone(value)


class MemberResponse(BaseModel):
    id: str
    full_name: str
    phone: str
    photo_url: Optional[str]
    device_user_id: Optional[str]
    status: MemberStatus
    is_inside: bool = False
    last_entry_at: Optional[UTCDatetime] = None
    sync_status: str = "SYNCED"
    created_at: UTCDatetime
    updated_at: UTCDatetime

    model_config = {"from_attributes": True}
