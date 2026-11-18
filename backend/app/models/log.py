import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Enum as SAEnum, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import enum


class EventType(str, enum.Enum):
    # Turnstile / access events
    FACE_VERIFIED = "FACE_VERIFIED"
    MANUAL_BUTTON = "MANUAL_BUTTON"
    DENIED_EXPIRED = "DENIED_EXPIRED"
    DENIED_UNKNOWN = "DENIED_UNKNOWN"
    # Subscription events
    SUBSCRIPTION_CREATED = "SUBSCRIPTION_CREATED"
    SUBSCRIPTION_DELETED = "SUBSCRIPTION_DELETED"
    SUBSCRIPTION_FROZEN = "SUBSCRIPTION_FROZEN"
    SUBSCRIPTION_UNFROZEN = "SUBSCRIPTION_UNFROZEN"
    # Visit management
    MANUAL_VISIT_ADD = "MANUAL_VISIT_ADD"
    # Member events
    MEMBER_CREATED = "MEMBER_CREATED"
    MEMBER_UPDATED = "MEMBER_UPDATED"
    MEMBER_DELETED = "MEMBER_DELETED"


class Direction(str, enum.Enum):
    IN = "IN"
    OUT = "OUT"
    UNKNOWN = "UNKNOWN"


class AccessLog(Base):
    __tablename__ = "access_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    direction: Mapped[Direction] = mapped_column(SAEnum(Direction), default=Direction.UNKNOWN)
    device_id: Mapped[str] = mapped_column(String(100), nullable=False, default="system")
    # Use String instead of SAEnum so we can add new event types without DB migration
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    member_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("members.id"), nullable=True, index=True)
    snapshot_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    admin_on_duty_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("admins.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    member = relationship("Member", back_populates="access_logs")
    admin_on_duty = relationship("Admin", back_populates="access_logs")

