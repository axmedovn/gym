"""drop shifts table

Shift tracking was removed from the application, so the ``shifts`` table is
no longer part of the schema.  Historical access logs keep their
``admin_on_duty_id`` column; only the shift records themselves are discarded.

Revision ID: 33a7defd7f14
Revises: 3496fe2dcde8
Create Date: 2026-10-30 19:24:19.392843

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '33a7defd7f14'
down_revision: Union[str, None] = '3496fe2dcde8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(name: str) -> bool:
    return name in sa.inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    if _table_exists("shifts"):
        op.drop_table("shifts")


def downgrade() -> None:
    if not _table_exists("shifts"):
        op.create_table(
            "shifts",
            sa.Column("id", sa.VARCHAR(length=36), nullable=False),
            sa.Column("admin_id", sa.VARCHAR(length=36), nullable=False),
            sa.Column("opened_at", sa.DATETIME(), nullable=False),
            sa.Column("closed_at", sa.DATETIME(), nullable=True),
            sa.Column("is_active", sa.BOOLEAN(), nullable=False),
            sa.ForeignKeyConstraint(["admin_id"], ["admins.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
