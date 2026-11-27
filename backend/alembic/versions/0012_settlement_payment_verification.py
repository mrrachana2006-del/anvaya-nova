"""Phase 3.2.2.5 (follow-up): payment verification separation."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012_settlement_payment_verification"
down_revision = "0011_settlements_phase3225"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("settlements") as batch_op:
        batch_op.add_column(sa.Column("payment_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("verified_at", sa.DateTime(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "verified_by_user_id",
                sa.Integer,
                sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_settlements_verified_by_user"),
                nullable=True,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("settlements") as batch_op:
        batch_op.drop_column("verified_by_user_id")
        batch_op.drop_column("verified_at")
        batch_op.drop_column("payment_verified")