"""Phase 3.2.1b: add quantity_original to preserve farmer-entered quantity."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_listing_quantity_original"
down_revision = "0002_listing_phase321"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("produce_listings") as batch_op:
        batch_op.add_column(sa.Column("quantity_original", sa.Numeric(12, 2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("produce_listings") as batch_op:
        batch_op.drop_column("quantity_original")