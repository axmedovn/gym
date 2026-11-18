from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class MemberPhoto(Base):
    """Optimized member photo stored in the database.

    Free hosting platforms (Render, Koyeb) do not provide a persistent disk.
    Keeping the JPEG bytes next to the member row makes the database the single
    source of truth, so photos survive restarts and redeploys.
    """

    __tablename__ = "member_photos"

    member_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("members.id", ondelete="CASCADE"),
        primary_key=True,
    )
    mime_type: Mapped[str] = mapped_column(String(30), default="image/jpeg", nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
