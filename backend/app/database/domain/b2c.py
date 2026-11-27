"""B2C direct-selling tables (Phase C).

Two additive tables:

* ``retail_price_references`` — cited retail observations entered by an administrator. The table
  ships empty on purpose: no verifiable retail source exists in this deployment, and inventing a
  price would breach the platform's data-integrity rules.
* ``b2c_selling_plans`` — the farmer's cost inputs for one listing. Only inputs are stored;
  revenue and net return are recomputed on every request so stored figures can never drift.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.domain.base import CROP_FK, TimestampMixin, money
from backend.app.database.domain.enums import (
    RetailChannel,
    RetailPriceProvenance,
    enum_col,
)
from backend.app.database.session import Base


class RetailPriceReference(Base, TimestampMixin):
    """A retail price observation with a mandatory source and observation date."""

    __tablename__ = "retail_price_references"

    id = sa.Column(sa.Integer, primary_key=True)
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK, ondelete="CASCADE"), nullable=False, index=True)
    variety = sa.Column(sa.String(120), nullable=True)
    grade = sa.Column(sa.String(12), nullable=True, index=True)
    channel = sa.Column(
        enum_col(RetailChannel, "retail_channel", 32), nullable=False, index=True
    )
    state = sa.Column(sa.String(64), nullable=True, index=True)
    district = sa.Column(sa.String(64), nullable=True, index=True)
    price_per_kg = sa.Column(money(12), nullable=False)
    currency = sa.Column(sa.String(8), nullable=False, default="INR", server_default="INR")
    source_name = sa.Column(sa.String(255), nullable=False)
    source_url = sa.Column(sa.String(512), nullable=True)
    observed_on = sa.Column(sa.Date, nullable=False, index=True)
    provenance = sa.Column(
        enum_col(RetailPriceProvenance, "retail_price_provenance", 32),
        nullable=False,
        default=RetailPriceProvenance.VERIFIED_REFERENCE,
        server_default=RetailPriceProvenance.VERIFIED_REFERENCE.value,
    )
    is_active = sa.Column(sa.Boolean, nullable=False, default=True, server_default="1", index=True)
    notes = sa.Column(sa.Text, nullable=True)
    created_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    crop = relationship("CropModel")


class B2CSellingPlan(Base, TimestampMixin):
    """Inputs for estimating a direct-selling return on one produce listing."""

    __tablename__ = "b2c_selling_plans"

    id = sa.Column(sa.Integer, primary_key=True)
    listing_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("produce_listings.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    farmer_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel = sa.Column(
        enum_col(RetailChannel, "retail_channel", 32),
        nullable=False,
        default=RetailChannel.DIRECT_CONSUMER,
        server_default=RetailChannel.DIRECT_CONSUMER.value,
    )
    selling_quantity_kg = sa.Column(money(12), nullable=True)
    expected_retail_price_per_kg = sa.Column(money(12), nullable=True)
    retail_price_reference_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("retail_price_references.id", ondelete="SET NULL"),
        nullable=True,
    )
    wastage_pct = sa.Column(sa.Numeric(5, 2), nullable=False, default=0, server_default="0")
    packaging_type = sa.Column(sa.String(120), nullable=True)
    packaging_cost_per_kg = sa.Column(money(12), nullable=False, default=0, server_default="0")
    transport_cost_total = sa.Column(money(12), nullable=False, default=0, server_default="0")
    marketing_cost_total = sa.Column(money(12), nullable=False, default=0, server_default="0")
    labour_cost_total = sa.Column(money(12), nullable=False, default=0, server_default="0")
    other_cost_total = sa.Column(money(12), nullable=False, default=0, server_default="0")
    commission_pct = sa.Column(sa.Numeric(5, 2), nullable=False, default=0, server_default="0")
    notes = sa.Column(sa.Text, nullable=True)

    listing = relationship("ProduceListing")
    farmer = relationship("FarmerProfile")
    retail_price_reference = relationship("RetailPriceReference")
