"""
Stage 6.5 — farmer enquiries and industry responses.

An enquiry is a controlled communication record linking one of a farmer's
published produce listings to a published industry procurement requirement that
Stage 6.4 has already evaluated as eligible. It is deliberately *not* a purchase
offer, agreement, contract or committed quantity: no payment, delivery,
negotiation or allocation data is stored here.

``industry_enquiry_events`` is append-only history. Application code only ever
inserts rows; it never updates or deletes them.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.database.domain.base import CROP_FK, TimestampMixin, money, utcnow
from backend.app.database.domain.enums import EnquiryStatus, enum_col

# Statuses that block a second enquiry for the same listing/requirement pair.
# ``accepted`` is included because a duplicate after acceptance would confuse
# the very workflow it represents, even though accepted is already terminal.
_ACTIVE_ENQUIRY_SQL = (
    "status IN ('submitted', 'under_review', 'information_requested', 'accepted')"
)


class IndustryEnquiry(Base, TimestampMixin):
    """One farmer enquiry about a valid Stage 6.4 matching opportunity."""

    __tablename__ = "industry_enquiries"

    id = sa.Column(sa.Integer, primary_key=True)
    enquiry_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)

    # Parties. ``farmer_id`` is the listing owner and ``buyer_id`` is the
    # organisation that owns the industry. Both are denormalised so an enquiry
    # can never leak into another organisation's inbox.
    farmer_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    listing_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("produce_listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Snapshot of the public listing code keeps the record readable even if the
    # listing is later withdrawn. No private farmer contact data is snapshotted.
    listing_code = sa.Column(sa.String(48), nullable=False, index=True)
    industry_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("industries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    buyer_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("buyer_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requirement_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("industry_requirements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop_id = sa.Column(
        sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True
    )
    quantity_kg = sa.Column(money(12), nullable=True)

    status = sa.Column(
        enum_col(EnquiryStatus, "enquiry_status", 24),
        nullable=False,
        default=EnquiryStatus.SUBMITTED,
        server_default=EnquiryStatus.SUBMITTED.value,
        index=True,
    )
    # Farmer's initial message and the industry's most recent public response.
    message = sa.Column(sa.Text, nullable=True)
    last_response = sa.Column(sa.Text, nullable=True)
    # The most recent additional information the farmer supplied on request.
    last_farmer_message = sa.Column(sa.Text, nullable=True)

    submitted_at = sa.Column(sa.DateTime, nullable=False, default=utcnow)
    review_started_at = sa.Column(sa.DateTime, nullable=True)
    information_requested_at = sa.Column(sa.DateTime, nullable=True)
    accepted_at = sa.Column(sa.DateTime, nullable=True)
    rejected_at = sa.Column(sa.DateTime, nullable=True)
    withdrawn_at = sa.Column(sa.DateTime, nullable=True)

    # Optimistic concurrency token, consistent with listings and requirements.
    version = sa.Column(sa.Integer, nullable=False, default=1, server_default="1")

    farmer = relationship("FarmerProfile")
    listing = relationship("ProduceListing")
    industry = relationship("Industry")
    buyer = relationship("BuyerProfile")
    requirement = relationship("IndustryRequirement")
    events = relationship(
        "IndustryEnquiryEvent",
        back_populates="enquiry",
        cascade="all, delete-orphan",
        order_by="IndustryEnquiryEvent.id",
    )

    __table_args__ = (
        sa.CheckConstraint(
            "quantity_kg IS NULL OR quantity_kg > 0",
            name="ck_industry_enquiry_quantity_positive",
        ),
        sa.Index(
            "ix_industry_enquiries_industry_status",
            "industry_id",
            "status",
        ),
        sa.Index(
            "ix_industry_enquiries_farmer_status",
            "farmer_id",
            "status",
        ),
        # A farmer may not open a second live enquiry for the same listing and
        # requirement. Rejected/withdrawn enquiries are terminal but do not
        # block a later, deliberate resubmission.
        sa.Index(
            "uq_industry_enquiries_active",
            "farmer_id",
            "listing_id",
            "requirement_id",
            unique=True,
            sqlite_where=sa.text(_ACTIVE_ENQUIRY_SQL),
            postgresql_where=sa.text(_ACTIVE_ENQUIRY_SQL),
        ),
    )


class IndustryEnquiryEvent(Base):
    """Append-only enquiry workflow history (never edited or deleted)."""

    __tablename__ = "industry_enquiry_events"

    id = sa.Column(sa.Integer, primary_key=True)
    enquiry_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("industry_enquiries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action = sa.Column(sa.String(32), nullable=False, index=True)
    from_status = sa.Column(sa.String(24), nullable=True)
    to_status = sa.Column(sa.String(24), nullable=True)
    actor_user_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    reason = sa.Column(sa.Text, nullable=True)
    message = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    enquiry = relationship("IndustryEnquiry", back_populates="events")
    actor = relationship("User", foreign_keys=[actor_user_id])
