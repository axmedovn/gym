"""add member photos

Revision ID: 8f2c1d4e6a90
Revises: 1514e225e453
Create Date: 2026-11-18 10:00:00.000000

Stores optimized member photos inside the database so the application does not
depend on a persistent disk (Render/Koyeb free tiers only provide ephemeral
storage).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8f2c1d4e6a90'
down_revision: Union[str, None] = '1514e225e453'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "member_photos" in inspector.get_table_names():
        return
    op.create_table(
        "member_photos",
        sa.Column("member_id", sa.String(length=36), nullable=False),
        sa.Column("mime_type", sa.String(length=30), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["member_id"], ["members.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("member_id"),
    )


def downgrade() -> None:
    op.drop_table("member_photos")
