"""Phase B: per-requirement location and distance constraints."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014_industry_requirement_location"
down_revision = "0013_industry_discovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("industry_requirements") as batch_op:
        batch_op.add_column(sa.Column("preferred_state", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("preferred_district", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("max_distance_km", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("processing_purpose", sa.String(255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("industry_requirements") as batch_op:
        for col in ("processing_purpose", "max_distance_km", "preferred_district", "preferred_state"):
            batch_op.drop_column(col)
