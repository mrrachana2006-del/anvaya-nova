"""Phase 3.2.2.4 (follow-up): persist rejected quantity on delivery acknowledgements."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_deliveries_phase3224_ack"
down_revision = "0008_deliveries_phase3224"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("deliveries") as batch_op:
        batch_op.add_column(sa.Column("rejected_kg", sa.Numeric(precision=12, scale=2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("deliveries") as batch_op:
        batch_op.drop_column("rejected_kg")
