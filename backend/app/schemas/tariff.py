from pydantic import BaseModel, Field, model_validator
from decimal import Decimal
from typing import Optional
from app.models.tariff import TariffType
from app.schemas.common import UTCDatetime


class TariffCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    type: TariffType
    duration_days: int = Field(gt=0, le=3650)
    visit_limit: Optional[int] = Field(default=None, gt=0, le=100000)
    price: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def validate_visit_limit(self) -> "TariffCreate":
        if self.type == TariffType.LIMITED_VISITS and not self.visit_limit:
            raise ValueError("Tashriflar soni cheklangan tarif uchun visit_limit majburiy")
        if self.type == TariffType.UNLIMITED_DAYS:
            self.visit_limit = None
        return self


class TariffUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    price: Optional[Decimal] = Field(default=None, ge=0)
    is_active: Optional[bool] = None
    visit_limit: Optional[int] = Field(default=None, gt=0, le=100000)
    duration_days: Optional[int] = Field(default=None, gt=0, le=3650)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "TariffUpdate":
        for field in ("name", "price", "is_active", "duration_days"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class TariffResponse(BaseModel):
    id: str
    name: str
    type: TariffType
    duration_days: int
    visit_limit: Optional[int]
    price: Decimal
    is_active: bool
    created_at: UTCDatetime

    model_config = {"from_attributes": True}
