"""normalize legacy schema

Revision ID: 3496fe2dcde8
Revises: 07bb5fcd9020
Create Date: 2026-10-30 18:40:44.837229

The project originally created tables with ``Base.metadata.create_all`` and
some early column types differed from the current models.  Those databases are
stamped with the initial revision by ``init_db()``; this revision brings their
schema in line.  Fresh databases created by the initial migration already have
the target schema, so this migration is a no-op for them.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3496fe2dcde8'
down_revision: Union[str, None] = '07bb5fcd9020'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FK_NAME = "fk_subscriptions_deleted_by_admin_id"


def _column_types():
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "subscriptions" not in tables or "access_logs" not in tables:
        return None
    sub_cols = {c["name"]: c for c in inspector.get_columns("subscriptions")}
    log_cols = {c["name"]: c for c in inspector.get_columns("access_logs")}
    return (
        sub_cols.get("paid_amount", {}).get("type"),
        log_cols.get("event_type", {}).get("type"),
    )


def _is_legacy_schema() -> bool:
    """Detect the pre-Alembic schema (Float money columns / short event type)."""
    types = _column_types()
    if types is None:
        return False
    paid_type, event_type = types
    return (
        isinstance(paid_type, sa.Float)
        or getattr(event_type, "length", None) == 14
    )


def _is_normalized_schema() -> bool:
    """Detect the schema produced by ``upgrade`` so downgrade can reverse it."""
    types = _column_types()
    if types is None:
        return False
    paid_type, event_type = types
    return (
        isinstance(paid_type, sa.Numeric)
        and getattr(event_type, "length", None) == 50
    )


def upgrade() -> None:
    if not _is_legacy_schema():
        return

    with op.batch_alter_table('access_logs', schema=None) as batch_op:
        batch_op.alter_column('event_type',
               existing_type=sa.VARCHAR(length=14),
               type_=sa.String(length=50),
               existing_nullable=False)
        batch_op.create_index(batch_op.f('ix_access_logs_event_type'), ['event_type'], unique=False)
        batch_op.create_index(batch_op.f('ix_access_logs_member_id'), ['member_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_access_logs_timestamp'), ['timestamp'], unique=False)

    with op.batch_alter_table('freezes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_freezes_created_at'), ['created_at'], unique=False)

    # Backfill NULLs before tightening the columns to NOT NULL.
    op.execute("UPDATE members SET is_inside = 0 WHERE is_inside IS NULL")
    op.execute("UPDATE members SET sync_status = 'SYNCED' WHERE sync_status IS NULL")

    # The fresh schema has no server defaults on these columns (the ORM sets
    # them), and SQLite rejects the legacy parenthesised expression default.
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.alter_column('is_inside',
               existing_type=sa.BOOLEAN(),
               nullable=False,
               server_default=None)
        batch_op.alter_column('sync_status',
               existing_type=sa.VARCHAR(length=20),
               nullable=False,
               server_default=None)

    # Orphaned audit references would break the new foreign key.
    op.execute(
        "UPDATE subscriptions SET deleted_by_admin_id = NULL "
        "WHERE deleted_by_admin_id IS NOT NULL "
        "AND deleted_by_admin_id NOT IN (SELECT id FROM admins)"
    )

    with op.batch_alter_table('subscriptions', schema=None) as batch_op:
        batch_op.alter_column('discount_percent',
               existing_type=sa.REAL(),
               type_=sa.Numeric(precision=5, scale=2),
               existing_nullable=False,
               server_default='0')
        batch_op.alter_column('paid_amount',
               existing_type=sa.REAL(),
               type_=sa.Numeric(precision=12, scale=2),
               existing_nullable=False,
               server_default='0')
        batch_op.alter_column('payment_method',
               existing_type=sa.TEXT(),
               type_=sa.String(length=20),
               existing_nullable=False,
               server_default='CASH')
        batch_op.alter_column('is_deleted',
               existing_type=sa.INTEGER(),
               type_=sa.Boolean(),
               existing_nullable=False,
               server_default='0')
        batch_op.alter_column('deleted_at',
               existing_type=sa.TEXT(),
               type_=sa.DateTime(timezone=True),
               existing_nullable=True)
        batch_op.alter_column('deleted_by_admin_id',
               existing_type=sa.TEXT(),
               type_=sa.String(length=36),
               existing_nullable=True)
        batch_op.create_index(batch_op.f('ix_subscriptions_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_subscriptions_is_active'), ['is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_subscriptions_member_id'), ['member_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_subscriptions_tariff_id'), ['tariff_id'], unique=False)
        batch_op.create_foreign_key(FK_NAME, 'admins', ['deleted_by_admin_id'], ['id'])


def downgrade() -> None:
    if not _is_normalized_schema():
        return

    with op.batch_alter_table('subscriptions', schema=None) as batch_op:
        batch_op.drop_constraint(FK_NAME, type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_subscriptions_tariff_id'))
        batch_op.drop_index(batch_op.f('ix_subscriptions_member_id'))
        batch_op.drop_index(batch_op.f('ix_subscriptions_is_active'))
        batch_op.drop_index(batch_op.f('ix_subscriptions_created_at'))
        batch_op.alter_column('deleted_by_admin_id',
               existing_type=sa.String(length=36),
               type_=sa.TEXT(),
               existing_nullable=True)
        batch_op.alter_column('deleted_at',
               existing_type=sa.DateTime(timezone=True),
               type_=sa.TEXT(),
               existing_nullable=True)
        batch_op.alter_column('is_deleted',
               existing_type=sa.Boolean(),
               type_=sa.INTEGER(),
               existing_nullable=False,
               server_default='0')
        batch_op.alter_column('payment_method',
               existing_type=sa.String(length=20),
               type_=sa.TEXT(),
               existing_nullable=False,
               server_default='CASH')
        batch_op.alter_column('paid_amount',
               existing_type=sa.Numeric(precision=12, scale=2),
               type_=sa.REAL(),
               existing_nullable=False,
               server_default='0')
        batch_op.alter_column('discount_percent',
               existing_type=sa.Numeric(precision=5, scale=2),
               type_=sa.REAL(),
               existing_nullable=False,
               server_default='0')

    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.alter_column('sync_status',
               existing_type=sa.VARCHAR(length=20),
               nullable=True,
               server_default='SYNCED')
        batch_op.alter_column('is_inside',
               existing_type=sa.BOOLEAN(),
               nullable=True,
               server_default='0')

    with op.batch_alter_table('freezes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_freezes_created_at'))

    with op.batch_alter_table('access_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_access_logs_timestamp'))
        batch_op.drop_index(batch_op.f('ix_access_logs_member_id'))
        batch_op.drop_index(batch_op.f('ix_access_logs_event_type'))
        batch_op.alter_column('event_type',
               existing_type=sa.String(length=50),
               type_=sa.VARCHAR(length=14),
               existing_nullable=False)
