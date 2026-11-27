"""Phase C: B2C direct selling — retail price references and per-listing selling plans.

Both tables are additive. No existing table or row is modified, and the retail price table starts
empty because no verifiable retail source exists in this deployment.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015_b2c_direct_selling"
down_revision = "0014_industry_requirement_location"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "retail_price_references",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "crop_id",
            sa.String(64),
            sa.ForeignKey("crops.crop_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("variety", sa.String(120), nullable=True),
        sa.Column("grade", sa.String(12), nullable=True),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("state", sa.String(64), nullable=True),
        sa.Column("district", sa.String(64), nullable=True),
        sa.Column("price_per_kg", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="INR"),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("source_url", sa.String(512), nullable=True),
        sa.Column("observed_on", sa.Date, nullable=False),
        sa.Column("provenance", sa.String(32), nullable=False, server_default="VERIFIED_REFERENCE"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column(
            "created_by_user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_retail_price_references_crop", "retail_price_references", ["crop_id"])
    op.create_index("ix_retail_price_references_channel", "retail_price_references", ["channel"])
    op.create_index("ix_retail_price_references_active", "retail_price_references", ["is_active"])

    op.create_table(
        "b2c_selling_plans",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "listing_id",
            sa.Integer,
            sa.ForeignKey("produce_listings.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "farmer_id",
            sa.Integer,
            sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(32), nullable=False, server_default="direct_consumer"),
        sa.Column("selling_quantity_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column("expected_retail_price_per_kg", sa.Numeric(12, 2), nullable=True),
        sa.Column(
            "retail_price_reference_id",
            sa.Integer,
            sa.ForeignKey("retail_price_references.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("wastage_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.Column("packaging_type", sa.String(120), nullable=True),
        sa.Column("packaging_cost_per_kg", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("transport_cost_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("marketing_cost_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("labour_cost_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("other_cost_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("commission_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_b2c_selling_plans_listing", "b2c_selling_plans", ["listing_id"])
    op.create_index("ix_b2c_selling_plans_farmer", "b2c_selling_plans", ["farmer_id"])


def downgrade() -> None:
    op.drop_index("ix_b2c_selling_plans_farmer", table_name="b2c_selling_plans")
    op.drop_index("ix_b2c_selling_plans_listing", table_name="b2c_selling_plans")
    op.drop_table("b2c_selling_plans")

    op.drop_index("ix_retail_price_references_active", table_name="retail_price_references")
    op.drop_index("ix_retail_price_references_channel", table_name="retail_price_references")
    op.drop_index("ix_retail_price_references_crop", table_name="retail_price_references")
    op.drop_table("retail_price_references")
