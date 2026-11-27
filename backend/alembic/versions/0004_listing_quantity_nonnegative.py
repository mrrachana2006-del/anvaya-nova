"""Phase 3.2.1c: allow zero quantity (sold listings)."""
from __future__ import annotations

from alembic import op

revision = "0004_listing_quantity_nonnegative"
down_revision = "0003_listing_quantity_original"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("produce_listings") as batch_op:
        batch_op.drop_constraint("ck_listing_quantity_positive", type_="check")
        batch_op.create_check_constraint("ck_listing_quantity_positive", "quantity_kg >= 0")


def downgrade() -> None:
    with op.batch_alter_table("produce_listings") as batch_op:
        batch_op.drop_constraint("ck_listing_quantity_positive", type_="check")
        batch_op.create_check_constraint("ck_listing_quantity_positive", "quantity_kg > 0")