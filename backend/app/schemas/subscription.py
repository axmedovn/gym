from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import date
from typing import Optional
from app.models.subscription import FreezeStatus, PaymentMethod
from app.schemas.common import UTCDatetime


class SubscriptionCreate(BaseModel):
    member_id: str
    tariff_id: str
    start_date: date
    # Optional payment date for retroactive entry (history/reports use it).
    # When omitted, a past start_date is treated as the payment date so an old
    # subscription lands in the right month; otherwise today is used.
    payment_date: Optional[date] = None
    discount_percent: float = Field(default=0.0, ge=0, le=100)
    payment_method: str = "CASH"

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: str) -> str:
        normalized = (value or "CASH").upper()
        allowed = {method.value for method in PaymentMethod}
        if normalized not in allowed:
            raise ValueError(f"Noto'g'ri to'lov usuli. Ruxsat etilgan: {', '.join(sorted(allowed))}")
        return normalized


class FreezeCreate(BaseModel):
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self) -> "FreezeCreate":
        if self.end_date < self.start_date:
            raise ValueError("Muzlatish tugash sanasi boshlanish sanasidan oldin bo'lishi mumkin emas")
        return self


class AddVisitsCreate(BaseModel):
    visits: int = Field(gt=0, le=10000)
    note: Optional[str] = Field(default=None, max_length=1000)


class FreezeResponse(BaseModel):
    id: str
    subscription_id: str
    start_date: date
    end_date: date
    days_count: int
    status: FreezeStatus
    created_at: UTCDatetime

    model_config = {"from_attributes": True}


class SubscriptionResponse(BaseModel):
    id: str
    member_id: str
    tariff_id: str
    start_date: date
    end_date: date
    remaining_visits: Optional[int]
    is_active: bool
    discount_percent: float = 0.0
    paid_amount: float = 0.0
    payment_method: str = "CASH"
    created_at: UTCDatetime
    freezes: list[FreezeResponse] = Field(default_factory=list)
    # Enriched fields (populated at API layer)
    tariff_name: Optional[str] = None
    tariff_price: Optional[str] = None
    created_by_admin_id: Optional[str] = None
    created_by_admin_name: Optional[str] = None

    model_config = {"from_attributes": True}
