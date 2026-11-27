"""Phase 3.2.2.4: delivery lifecycle, scheduling, dispatch, acknowledgement and evidence paths."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_deliveries_phase3224"
down_revision = "0007_contracts_phase3223"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("deliveries") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=16),
            type_=sa.String(length=32),
            existing_nullable=False,
        )

        batch_op.add_column(sa.Column("delivery_code", sa.String(length=48), nullable=True))
        batch_op.create_index("ix_deliveries_delivery_code", ["delivery_code"], unique=True)

        batch_op.add_column(sa.Column("quantity_kg", sa.Numeric(precision=12, scale=2), nullable=True))
        batch_op.add_column(sa.Column("expected_arrival_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("transport_reference", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("dispatch_evidence_path", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("loading_evidence_path", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("receipt_evidence_path", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("buyer_notes", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("deliveries") as batch_op:
        batch_op.drop_column("buyer_notes")
        batch_op.drop_column("receipt_evidence_path")
        batch_op.drop_column("loading_evidence_path")
        batch_op.drop_column("dispatch_evidence_path")
        batch_op.drop_column("transport_reference")
        batch_op.drop_column("expected_arrival_date")
        batch_op.drop_column("quantity_kg")
        batch_op.drop_index("ix_deliveries_delivery_code")
        batch_op.drop_column("delivery_code")
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=32),
            type_=sa.String(length=16),
            existing_nullable=False,
        )
