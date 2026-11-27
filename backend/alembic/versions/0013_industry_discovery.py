"""Phase B: industry discovery detail columns."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0013_industry_discovery"
down_revision = "0012_settlement_payment_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("industries") as batch_op:
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("city", sa.String(120), nullable=True))
        batch_op.add_column(sa.Column("contact_person", sa.String(120), nullable=True))
        batch_op.add_column(sa.Column("contact_phone", sa.String(32), nullable=True))
        batch_op.add_column(sa.Column("contact_email", sa.String(255), nullable=True))
        batch_op.add_column(sa.Column("website", sa.String(255), nullable=True))
        batch_op.add_column(sa.Column("acceptable_defects", sa.String(255), nullable=True))
        batch_op.add_column(sa.Column("processing_purpose", sa.String(255), nullable=True))
        batch_op.add_column(sa.Column("pickup_available", sa.Boolean(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("industries") as batch_op:
        for col in ("pickup_available", "processing_purpose", "acceptable_defects", "website", "contact_email", "contact_phone", "contact_person", "city", "description"):
            batch_op.drop_column(col)