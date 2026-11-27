"""Phase 3.2.2.5: settlement management reuses existing transaction/settlement tables."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_settlements_phase3225"
down_revision = "0010_delivery_acknowledgements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.add_column(
            sa.Column(
                "created_by_user_id",
                sa.Integer,
                sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_transactions_created_by_user"),
                nullable=True,
            )
        )
        batch_op.create_index("ix_transactions_created_by", ["created_by_user_id"])


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.drop_index("ix_transactions_created_by")
        batch_op.drop_column("created_by_user_id")