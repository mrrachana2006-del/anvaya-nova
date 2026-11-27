"""Phase 3.2.2.1: buyer-attributed procurement requests, delivery date/location and decline reason."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_procurement_phase3221"
down_revision = "0004_listing_quantity_nonnegative"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Additive-only changes on the procurement_requests table (currently empty).
    with op.batch_alter_table("procurement_requests") as batch_op:
        batch_op.add_column(sa.Column("buyer_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            constraint_name="fk_procurement_buyer",
            referent_table="buyer_profiles",
            local_cols=["buyer_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )
        batch_op.add_column(sa.Column("delivery_location", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("delivery_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("decline_reason", sa.String(length=255), nullable=True))
        batch_op.create_index("ix_procurement_buyer_id", ["buyer_id"])


def downgrade() -> None:
    with op.batch_alter_table("procurement_requests") as batch_op:
        batch_op.drop_index("ix_procurement_buyer_id")
        batch_op.drop_constraint("fk_procurement_buyer", type_="foreignkey")
        batch_op.drop_column("decline_reason")
        batch_op.drop_column("delivery_date")
        batch_op.drop_column("delivery_location")
        batch_op.drop_column("buyer_id")
