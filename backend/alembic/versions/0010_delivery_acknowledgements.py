from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_delivery_acknowledgements"
down_revision = "0009_deliveries_phase3224_ack"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "delivery_acknowledgements",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "delivery_id",
            sa.Integer,
            sa.ForeignKey("deliveries.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("received_kg", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("rejected_kg", sa.Numeric(precision=12, scale=2), nullable=False, server_default="0"),
        sa.Column("buyer_notes", sa.Text(), nullable=True),
        sa.Column("receipt_evidence_path", sa.String(length=255), nullable=True),
        sa.Column("verified_grade", sa.String(length=12), nullable=True),
        sa.Column(
            "actor_user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("actor_role", sa.String(length=16), nullable=True),
        sa.Column("is_correction", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_delivery_acknowledgements_delivery_created",
        "delivery_acknowledgements",
        ["delivery_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_delivery_acknowledgements_delivery_created", table_name="delivery_acknowledgements")
    op.drop_table("delivery_acknowledgements")