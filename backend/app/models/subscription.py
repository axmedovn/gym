import uuid
from datetime import datetime, date, timezone
from sqlalchemy import String, Integer, Boolean, Date, DateTime, Enum as SAEnum, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import enum


class FreezeStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"


class PaymentMethod(str, enum.Enum):
    CASH = "CASH"
    CARD = "CARD"
    CLICK = "CLICK"
    PAYME = "PAYME"
    OTHER = "OTHER"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), nullable=False, index=True)
    tariff_id: Mapped[str] = mapped_column(String(36), ForeignKey("tariffs.id"), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    remaining_visits: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    discount_percent: Mapped[float] = mapped_column(Numeric(5, 2), default=0.0, nullable=False, server_default="0")
    # Stores the actual amount paid at the time of purchase (financial integrity)
    paid_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False, server_default="0")
    payment_method: Mapped[str] = mapped_column(String(20), default="CASH", nullable=False, server_default="CASH")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    created_by_admin_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("admins.id"), nullable=True)
    # Soft delete
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default="0")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_by_admin_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("admins.id"), nullable=True)

    member = relationship("Member", back_populates="subscriptions")
    tariff = relationship("Tariff", back_populates="subscriptions")
    freezes = relationship("Freeze", back_populates="subscription", lazy="selectin")
    created_by_admin = relationship("Admin", foreign_keys=[created_by_admin_id], lazy="selectin")
    deleted_by_admin = relationship("Admin", foreign_keys=[deleted_by_admin_id], lazy="selectin")


class Freeze(Base):
    __tablename__ = "freezes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    subscription_id: Mapped[str] = mapped_column(String(36), ForeignKey("subscriptions.id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    days_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[FreezeStatus] = mapped_column(SAEnum(FreezeStatus), default=FreezeStatus.ACTIVE)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    subscription = relationship("Subscription", back_populates="freezes")
