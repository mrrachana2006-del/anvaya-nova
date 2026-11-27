"""Phase E: farmer storage records and inspections (storage monitoring).

Additive only. No existing table or row is modified.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016_farmer_storage_records"
down_revision = "0015_b2c_direct_selling"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "farmer_storage_records",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("record_code", sa.String(48), nullable=False, unique=True),
        sa.Column(
            "farmer_id",
            sa.Integer,
            sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "listing_id",
            sa.Integer,
            sa.ForeignKey("produce_listings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "crop_id",
            sa.String(64),
            sa.ForeignKey("crops.crop_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("variety", sa.String(120), nullable=True),
        sa.Column("quantity_kg", sa.Numeric(12, 2), nullable=False),
        sa.Column("harvest_date", sa.Date, nullable=True),
        sa.Column("storage_start_date", sa.Date, nullable=False),
        sa.Column("storage_facility", sa.String(120), nullable=True),
        sa.Column("storage_type", sa.String(24), nullable=True),
        sa.Column("observed_temperature_c", sa.Float, nullable=True),
        sa.Column("observed_rh_pct", sa.Float, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("remaining_quantity_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column("damaged_quantity_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_farmer_storage_records_farmer", "farmer_storage_records", ["farmer_id"])
    op.create_index("ix_farmer_storage_records_crop", "farmer_storage_records", ["crop_id"])

    op.create_table(
        "storage_inspections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "record_id",
            sa.Integer,
            sa.ForeignKey("farmer_storage_records.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("inspection_date", sa.Date, nullable=False),
        sa.Column("observed_quality", sa.String(255), nullable=True),
        sa.Column("damaged_quantity_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column("remaining_quantity_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_storage_inspections_record", "storage_inspections", ["record_id"])


def downgrade() -> None:
    op.drop_index("ix_storage_inspections_record", table_name="storage_inspections")
    op.drop_table("storage_inspections")
    op.drop_index("ix_farmer_storage_records_crop", table_name="farmer_storage_records")
    op.drop_index("ix_farmer_storage_records_farmer", table_name="farmer_storage_records")
    op.drop_table("farmer_storage_records")
