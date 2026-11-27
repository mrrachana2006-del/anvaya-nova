"""Phase 3.2.1: widen listing status + add unit and freshness_label columns."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_listing_phase321"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Widen status column to fit new enum values (e.g. partially_available).
    with op.batch_alter_table("produce_listings") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=16),
            type_=sa.String(length=24),
            existing_nullable=False,
        )
        batch_op.add_column(sa.Column("unit", sa.String(length=16), nullable=True, server_default="kg"))
        batch_op.add_column(sa.Column("freshness_label", sa.String(length=24), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("produce_listings") as batch_op:
        batch_op.drop_column("freshness_label")
        batch_op.drop_column("unit")
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=24),
            type_=sa.String(length=16),
            existing_nullable=False,
        )