"""
Stage 6.6 — negotiation and procurement agreement tracking.

These tables extend the Stage 6.5 accepted-enquiry workflow. They are distinct
from the Phase 3.2.2 ``procurement_requests`` / ``buyer_offers`` / ``contracts``
flow: that workflow starts from a farmer offer-to-sell and buyer quotes, while a
Stage 6.6 negotiation always starts from an accepted enquiry about a published
listing and an industry requirement.

Every proposal and counterproposal is preserved as its own row. Term fields are
never updated after creation; only the receiving party may mark a proposal
countered, accepted or rejected. Negotiation and agreement events are
append-only audit history.

An accepted proposal and a confirmed agreement are recorded arrangements only.
They are not payment, physical delivery, settlement or legal execution.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.database.domain.base import CROP_FK, TimestampMixin, money, utcnow
from backend.app.database.domain.enums import (
    AgreementStatus,
    NegotiationStatus,
    ProposalStatus,
    enum_col,
)

_UNIT_SQL = "unit IN ('kg', 'quintal', 'tonne')"
_CURRENCY_SQL = "currency = 'INR'"


class EnquiryNegotiation(Base, TimestampMixin):
    """One negotiation thread attached to an accepted Stage 6.5 enquiry."""

    __tablename__ = "enquiry_negotiations"

    id = sa.Column(sa.Integer, primary_key=True)
    negotiation_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)

    enquiry_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("industry_enquiries.id", ondelete="CASCADE"),
        nullable=False,
    )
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

    status = sa.Column(
        enum_col(NegotiationStatus, "negotiation_status", 24),
        nullable=False,
        default=NegotiationStatus.INITIATED,
        server_default=NegotiationStatus.INITIATED.value,
        index=True,
    )
    initiation_note = sa.Column(sa.Text, nullable=True)
    expires_at = sa.Column(sa.DateTime, nullable=True, index=True)
    agreed_at = sa.Column(sa.DateTime, nullable=True)
    rejected_at = sa.Column(sa.DateTime, nullable=True)
    expired_at = sa.Column(sa.DateTime, nullable=True)
    cancelled_at = sa.Column(sa.DateTime, nullable=True)
    cancelled_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    cancelled_by_role = sa.Column(sa.String(16), nullable=True)
    cancellation_reason = sa.Column(sa.Text, nullable=True)

    version = sa.Column(sa.Integer, nullable=False, default=1, server_default="1")

    enquiry = relationship("IndustryEnquiry")
    farmer = relationship("FarmerProfile")
    listing = relationship("ProduceListing")
    industry = relationship("Industry")
    buyer = relationship("BuyerProfile")
    requirement = relationship("IndustryRequirement")
    proposals = relationship(
        "EnquiryProposal",
        back_populates="negotiation",
        cascade="all, delete-orphan",
        order_by="EnquiryProposal.id",
    )
    events = relationship(
        "EnquiryNegotiationEvent",
        back_populates="negotiation",
        cascade="all, delete-orphan",
        order_by="EnquiryNegotiationEvent.id",
    )
    agreement = relationship(
        "ProcurementAgreement",
        back_populates="negotiation",
        uselist=False,
    )

    __table_args__ = (
        sa.UniqueConstraint("enquiry_id", name="uq_enquiry_negotiations_enquiry"),
        sa.Index("ix_enquiry_negotiations_farmer_status", "farmer_id", "status"),
        sa.Index("ix_enquiry_negotiations_industry_status", "industry_id", "status"),
        sa.CheckConstraint("version >= 1", name="ck_negotiation_version_positive"),
    )


class EnquiryProposal(Base, TimestampMixin):
    """An immutable proposal turn. Only its status/response fields may change."""

    __tablename__ = "enquiry_proposals"

    id = sa.Column(sa.Integer, primary_key=True)
    proposal_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    negotiation_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("enquiry_negotiations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_proposal_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("enquiry_proposals.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=False, index=True)

    quantity_value = sa.Column(money(14), nullable=False)
    unit = sa.Column(sa.String(16), nullable=False, default="kg")
    quantity_kg = sa.Column(money(14), nullable=False)
    price_per_unit = sa.Column(money(12), nullable=False)
    price_per_kg = sa.Column(money(12), nullable=False)
    currency = sa.Column(sa.String(3), nullable=False, default="INR")
    total_value = sa.Column(money(14), nullable=False)

    collection_or_delivery_date = sa.Column(sa.Date, nullable=True)
    location = sa.Column(sa.String(255), nullable=True)
    terms = sa.Column(sa.Text, nullable=True)

    status = sa.Column(
        enum_col(ProposalStatus, "proposal_status", 16),
        nullable=False,
        default=ProposalStatus.PENDING,
        server_default=ProposalStatus.PENDING.value,
        index=True,
    )
    status_changed_at = sa.Column(sa.DateTime, nullable=True)
    status_changed_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status_changed_by_role = sa.Column(sa.String(16), nullable=True)

    negotiation = relationship("EnquiryNegotiation", back_populates="proposals")
    parent = relationship(
        "EnquiryProposal",
        remote_side=[id],
        foreign_keys=[parent_proposal_id],
        back_populates="children",
    )
    children = relationship(
        "EnquiryProposal",
        foreign_keys=[parent_proposal_id],
        back_populates="parent",
    )

    __table_args__ = (
        sa.CheckConstraint(
            "quantity_value > 0 AND quantity_kg > 0",
            name="ck_enquiry_proposal_quantity_positive",
        ),
        sa.CheckConstraint(
            "price_per_unit > 0 AND price_per_kg > 0",
            name="ck_enquiry_proposal_price_positive",
        ),
        sa.CheckConstraint("total_value > 0", name="ck_enquiry_proposal_total_positive"),
        sa.CheckConstraint(_UNIT_SQL, name="ck_enquiry_proposal_unit"),
        sa.CheckConstraint(_CURRENCY_SQL, name="ck_enquiry_proposal_currency"),
        sa.Index("ix_enquiry_proposals_negotiation_status", "negotiation_id", "status"),
    )


class EnquiryNegotiationEvent(Base):
    """Append-only negotiation history (never edited or deleted)."""

    __tablename__ = "enquiry_negotiation_events"

    id = sa.Column(sa.Integer, primary_key=True)
    negotiation_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("enquiry_negotiations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    proposal_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("enquiry_proposals.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = sa.Column(sa.String(32), nullable=False, index=True)
    from_status = sa.Column(sa.String(24), nullable=True)
    to_status = sa.Column(sa.String(24), nullable=True)
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    reason = sa.Column(sa.Text, nullable=True)
    message = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    negotiation = relationship("EnquiryNegotiation", back_populates="events")
    proposal = relationship("EnquiryProposal")


class ProcurementAgreement(Base, TimestampMixin):
    """A recorded arrangement created from one agreed negotiation/proposal."""

    __tablename__ = "procurement_agreements"

    id = sa.Column(sa.Integer, primary_key=True)
    agreement_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)

    negotiation_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("enquiry_negotiations.id", ondelete="CASCADE"),
        nullable=False,
    )
    accepted_proposal_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("enquiry_proposals.id", ondelete="CASCADE"),
        nullable=False,
    )
    enquiry_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("industry_enquiries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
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
    listing_code = sa.Column(sa.String(48), nullable=False)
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

    quantity_value = sa.Column(money(14), nullable=False)
    unit = sa.Column(sa.String(16), nullable=False, default="kg")
    quantity_kg = sa.Column(money(14), nullable=False)
    price_per_unit = sa.Column(money(12), nullable=False)
    price_per_kg = sa.Column(money(12), nullable=False)
    currency = sa.Column(sa.String(3), nullable=False, default="INR")
    total_value = sa.Column(money(14), nullable=False)
    collection_or_delivery_date = sa.Column(sa.Date, nullable=True)
    location = sa.Column(sa.String(255), nullable=True)
    terms = sa.Column(sa.Text, nullable=True)

    # Immutable descriptive snapshots, so later profile/listing edits cannot
    # silently rewrite what the parties recorded.
    farmer_name = sa.Column(sa.String(160), nullable=True)
    farmer_code = sa.Column(sa.String(32), nullable=True)
    industry_name = sa.Column(sa.String(200), nullable=True)
    buyer_organization = sa.Column(sa.String(200), nullable=True)
    enquiry_code = sa.Column(sa.String(48), nullable=True)
    negotiation_code = sa.Column(sa.String(48), nullable=True)
    proposal_code = sa.Column(sa.String(48), nullable=True)

    status = sa.Column(
        enum_col(AgreementStatus, "agreement_status", 24),
        nullable=False,
        default=AgreementStatus.DRAFT,
        server_default=AgreementStatus.DRAFT.value,
        index=True,
    )
    confirmed_at = sa.Column(sa.DateTime, nullable=True)
    in_progress_at = sa.Column(sa.DateTime, nullable=True)
    completed_at = sa.Column(sa.DateTime, nullable=True)
    cancelled_at = sa.Column(sa.DateTime, nullable=True)
    disputed_at = sa.Column(sa.DateTime, nullable=True)
    cancelled_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    cancelled_by_role = sa.Column(sa.String(16), nullable=True)
    cancellation_reason = sa.Column(sa.Text, nullable=True)
    # Reason recorded for a dispute (kept separate from cancellation).
    dispute_reason = sa.Column(sa.Text, nullable=True)

    version = sa.Column(sa.Integer, nullable=False, default=1, server_default="1")

    negotiation = relationship("EnquiryNegotiation", back_populates="agreement")
    accepted_proposal = relationship("EnquiryProposal")
    enquiry = relationship("IndustryEnquiry")
    farmer = relationship("FarmerProfile")
    listing = relationship("ProduceListing")
    industry = relationship("Industry")
    buyer = relationship("BuyerProfile")
    requirement = relationship("IndustryRequirement")
    events = relationship(
        "ProcurementAgreementEvent",
        back_populates="agreement",
        cascade="all, delete-orphan",
        order_by="ProcurementAgreementEvent.id",
    )

    __table_args__ = (
        sa.UniqueConstraint(
            "negotiation_id", name="uq_procurement_agreements_negotiation"
        ),
        sa.UniqueConstraint(
            "accepted_proposal_id", name="uq_procurement_agreements_proposal"
        ),
        sa.CheckConstraint(
            "quantity_value > 0 AND quantity_kg > 0",
            name="ck_procurement_agreement_quantity_positive",
        ),
        sa.CheckConstraint(
            "price_per_unit > 0 AND price_per_kg > 0",
            name="ck_procurement_agreement_price_positive",
        ),
        sa.CheckConstraint(
            "total_value > 0", name="ck_procurement_agreement_total_positive"
        ),
        sa.CheckConstraint(_UNIT_SQL, name="ck_procurement_agreement_unit"),
        sa.CheckConstraint(_CURRENCY_SQL, name="ck_procurement_agreement_currency"),
        sa.Index(
            "ix_procurement_agreements_farmer_status", "farmer_id", "status"
        ),
        sa.Index(
            "ix_procurement_agreements_industry_status", "industry_id", "status"
        ),
        sa.CheckConstraint("version >= 1", name="ck_procurement_agreement_version"),
    )


class ProcurementAgreementEvent(Base):
    """Append-only agreement status/audit history (never edited or deleted)."""

    __tablename__ = "procurement_agreement_events"

    id = sa.Column(sa.Integer, primary_key=True)
    agreement_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("procurement_agreements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action = sa.Column(sa.String(32), nullable=False, index=True)
    from_status = sa.Column(sa.String(24), nullable=True)
    to_status = sa.Column(sa.String(24), nullable=True)
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    reason = sa.Column(sa.Text, nullable=True)
    message = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    agreement = relationship("ProcurementAgreement", back_populates="events")
