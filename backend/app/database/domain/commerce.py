"""
Commercial workflow: decision scenarios, procurement, offers, contracts, deliveries,
transactions and settlements.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.database.domain.base import CROP_FK, TimestampMixin, money, utcnow
from backend.app.database.domain.enums import (
    ContractStatus,
    DeliveryStatus,
    OfferStatus,
    PaymentStatus,
    ProcurementStatus,
    QualityGrade,
    enum_col,
)


class DecisionScenario(Base, TimestampMixin):
    """A saved decision-support run so a farmer can revisit and export it."""

    __tablename__ = "decision_scenarios"

    id = sa.Column(sa.Integer, primary_key=True)
    scenario_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id = sa.Column(
        sa.Integer, sa.ForeignKey("produce_listings.id", ondelete="SET NULL"), nullable=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    quantity_kg = sa.Column(money(12), nullable=False)
    grade = sa.Column(enum_col(QualityGrade, "scenario_grade", 12), nullable=True)
    freshness_score = sa.Column(sa.Float, nullable=True)
    state = sa.Column(sa.String(64), nullable=True)
    district = sa.Column(sa.String(64), nullable=True)
    inputs_json = sa.Column(sa.Text, nullable=False)
    results_json = sa.Column(sa.Text, nullable=False)
    recommended_strategy = sa.Column(sa.String(48), nullable=True)
    is_estimate = sa.Column(sa.Boolean, nullable=False, default=True)
    data_basis = sa.Column(sa.String(32), nullable=False, default="no_market_data")


class ProcurementRequest(Base, TimestampMixin):
    """A farmer offer-to-sell that buyers can quote against."""

    __tablename__ = "procurement_requests"

    id = sa.Column(sa.Integer, primary_key=True)
    request_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id = sa.Column(
        sa.Integer, sa.ForeignKey("produce_listings.id", ondelete="SET NULL"), nullable=True
    )
    buyer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    quantity_kg = sa.Column(money(12), nullable=False)
    required_grade = sa.Column(enum_col(QualityGrade, "request_grade", 12), nullable=True)
    target_price_per_kg = sa.Column(money(10), nullable=True)
    state = sa.Column(sa.String(64), nullable=True)
    district = sa.Column(sa.String(64), nullable=True)
    delivery_window = sa.Column(sa.String(120), nullable=True)
    delivery_location = sa.Column(sa.String(120), nullable=True)
    delivery_date = sa.Column(sa.Date, nullable=True)
    decline_reason = sa.Column(sa.String(255), nullable=True)
    notes = sa.Column(sa.Text, nullable=True)
    status = sa.Column(
        enum_col(ProcurementStatus, "procurement_status", 20),
        nullable=False,
        default=ProcurementStatus.PENDING,
        index=True,
    )
    expires_at = sa.Column(sa.DateTime, nullable=True)

    farmer = relationship("FarmerProfile", foreign_keys=[farmer_id])
    buyer = relationship("BuyerProfile", foreign_keys=[buyer_id])
    offers = relationship("BuyerOffer", back_populates="request", cascade="all, delete-orphan")


class BuyerOffer(Base, TimestampMixin):
    __tablename__ = "buyer_offers"

    id = sa.Column(sa.Integer, primary_key=True)
    offer_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    request_id = sa.Column(
        sa.Integer, sa.ForeignKey("procurement_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    industry_id = sa.Column(
        sa.Integer, sa.ForeignKey("industries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offered_price_per_kg = sa.Column(money(10), nullable=False)
    quantity_kg = sa.Column(money(12), nullable=False)
    delivery_terms = sa.Column(sa.String(255), nullable=True)
    pickup_arranged = sa.Column(sa.Boolean, nullable=False, default=False)
    valid_until = sa.Column(sa.DateTime, nullable=True)
    parent_offer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_offers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    response_note = sa.Column(sa.String(500), nullable=True)
    status = sa.Column(
        enum_col(OfferStatus, "offer_status", 16),
        nullable=False,
        default=OfferStatus.PENDING,
        index=True,
    )
    message = sa.Column(sa.Text, nullable=True)

    request = relationship("ProcurementRequest", back_populates="offers")
    parent = relationship(
        "BuyerOffer",
        remote_side=[id],
        foreign_keys=[parent_offer_id],
        back_populates="children",
    )
    children = relationship(
        "BuyerOffer",
        foreign_keys=[parent_offer_id],
        back_populates="parent",
    )

    __table_args__ = (
        sa.CheckConstraint("offered_price_per_kg > 0", name="ck_offer_price_positive"),
        sa.CheckConstraint("quantity_kg > 0", name="ck_offer_quantity_positive"),
        sa.Index("ix_offers_request_status", "request_id", "status"),
        # One live negotiation turn and one accepted agreement per procurement request.
        sa.Index(
            "uq_offer_active_pending",
            "request_id",
            unique=True,
            sqlite_where=sa.text("status = 'pending'"),
        ),
        sa.Index(
            "uq_offer_accepted",
            "request_id",
            unique=True,
            sqlite_where=sa.text("status = 'accepted'"),
        ),
    )


class Contract(Base, TimestampMixin):
    """A frozen agreement generated from one accepted buyer offer.

    Generation snapshots the agreed commercial terms and the descriptive context (crop, variety,
    grade, freshness, delivery). Later listing or profile edits therefore cannot silently rewrite a
    signed agreement. Amendment is deliberately out of scope for Phase 3.2.2.3.
    """

    __tablename__ = "contracts"

    id = sa.Column(sa.Integer, primary_key=True)
    contract_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    request_id = sa.Column(
        sa.Integer, sa.ForeignKey("procurement_requests.id", ondelete="SET NULL"), nullable=True
    )
    offer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_offers.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    industry_id = sa.Column(
        sa.Integer, sa.ForeignKey("industries.id", ondelete="SET NULL"), nullable=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    quantity_kg = sa.Column(money(12), nullable=False)
    grade = sa.Column(enum_col(QualityGrade, "contract_grade", 12), nullable=True)
    agreed_price_per_kg = sa.Column(money(10), nullable=False)
    gross_amount = sa.Column(money(14), nullable=False)
    terms = sa.Column(sa.Text, nullable=True)
    status = sa.Column(
        enum_col(ContractStatus, "contract_status", 32),
        nullable=False,
        default=ContractStatus.DRAFT,
        index=True,
    )
    signed_at = sa.Column(sa.DateTime, nullable=True)
    notes = sa.Column(sa.Text, nullable=True)

    # ---- immutable snapshots captured at generation -------------------------
    crop_name = sa.Column(sa.String(120), nullable=True)
    variety = sa.Column(sa.String(120), nullable=True)
    unit = sa.Column(sa.String(16), nullable=True)
    freshness_label = sa.Column(sa.String(24), nullable=True)
    freshness_score = sa.Column(sa.Float, nullable=True)
    delivery_location = sa.Column(sa.String(160), nullable=True)
    delivery_window = sa.Column(sa.String(120), nullable=True)
    delivery_date = sa.Column(sa.Date, nullable=True)
    listing_code = sa.Column(sa.String(48), nullable=True)
    request_code = sa.Column(sa.String(48), nullable=True)
    offer_code = sa.Column(sa.String(48), nullable=True)
    buyer_organization = sa.Column(sa.String(200), nullable=True)
    farmer_name = sa.Column(sa.String(160), nullable=True)

    # ---- explicit two-party confirmation ------------------------------------
    buyer_confirmed_at = sa.Column(sa.DateTime, nullable=True)
    buyer_confirmed_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    farmer_confirmed_at = sa.Column(sa.DateTime, nullable=True)
    farmer_confirmed_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # ---- cancellation attribution -------------------------------------------
    cancelled_at = sa.Column(sa.DateTime, nullable=True)
    cancelled_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    cancelled_by_role = sa.Column(sa.String(16), nullable=True)
    cancellation_reason = sa.Column(sa.String(500), nullable=True)

    offer = relationship("BuyerOffer", foreign_keys=[offer_id])
    request = relationship("ProcurementRequest", foreign_keys=[request_id])
    buyer = relationship("BuyerProfile", foreign_keys=[buyer_id])
    farmer = relationship("FarmerProfile", foreign_keys=[farmer_id])
    deliveries = relationship("Delivery", back_populates="contract", cascade="all, delete-orphan")

    __table_args__ = (
        sa.CheckConstraint("quantity_kg > 0", name="ck_contract_quantity_positive"),
        sa.CheckConstraint("agreed_price_per_kg > 0", name="ck_contract_price_positive"),
        sa.CheckConstraint(
            "freshness_score IS NULL OR (freshness_score >= 0 AND freshness_score <= 100)",
            name="ck_contract_freshness_range",
        ),
    )


class Delivery(Base, TimestampMixin):
    """A delivery against one confirmed contract.

    Phase 3.2.2.4 additive evolution: per-delivery scheduled quantity (partial deliveries allowed
    against a single contract), expected arrival date, transport reference, optional evidence paths and
    buyer acknowledgement notes. Commercial terms always come from the parent contract snapshot.
    """

    __tablename__ = "deliveries"

    id = sa.Column(sa.Integer, primary_key=True)
    contract_id = sa.Column(
        sa.Integer, sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    delivery_code = sa.Column(sa.String(48), unique=True, nullable=True, index=True)
    quantity_kg = sa.Column(money(12), nullable=True)
    scheduled_date = sa.Column(sa.Date, nullable=True)
    expected_arrival_date = sa.Column(sa.Date, nullable=True)
    dispatched_at = sa.Column(sa.DateTime, nullable=True)
    received_at = sa.Column(sa.DateTime, nullable=True)
    vehicle_number = sa.Column(sa.String(32), nullable=True)
    driver_name = sa.Column(sa.String(120), nullable=True)
    transport_reference = sa.Column(sa.String(64), nullable=True)
    weighbridge_gross_kg = sa.Column(money(12), nullable=True)
    weighbridge_tare_kg = sa.Column(money(12), nullable=True)
    net_received_kg = sa.Column(money(12), nullable=True)
    verified_grade = sa.Column(enum_col(QualityGrade, "delivery_grade", 12), nullable=True)
    dispatch_evidence_path = sa.Column(sa.String(255), nullable=True)
    loading_evidence_path = sa.Column(sa.String(255), nullable=True)
    receipt_evidence_path = sa.Column(sa.String(255), nullable=True)
    buyer_notes = sa.Column(sa.Text, nullable=True)
    rejected_kg = sa.Column(money(12), nullable=True)
    status = sa.Column(
        enum_col(DeliveryStatus, "delivery_status", 32),
        nullable=False,
        default=DeliveryStatus.SCHEDULED,
        index=True,
    )
    notes = sa.Column(sa.Text, nullable=True)

    contract = relationship("Contract", back_populates="deliveries")

    __table_args__ = (
        sa.CheckConstraint(
            "weighbridge_gross_kg IS NULL OR weighbridge_tare_kg IS NULL "
            "OR weighbridge_gross_kg >= weighbridge_tare_kg",
            name="ck_delivery_weights",
        ),
    )


class DeliveryAcknowledgement(Base, TimestampMixin):
    """Append-only record of a buyer acknowledgement or correction against a delivery."""

    __tablename__ = "delivery_acknowledgements"

    id = sa.Column(sa.Integer, primary_key=True)
    delivery_id = sa.Column(
        sa.Integer, sa.ForeignKey("deliveries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    received_kg = sa.Column(money(12), nullable=False)
    rejected_kg = sa.Column(money(12), nullable=False, default=0)
    buyer_notes = sa.Column(sa.Text, nullable=True)
    receipt_evidence_path = sa.Column(sa.String(255), nullable=True)
    verified_grade = sa.Column(sa.String(12), nullable=True)
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    is_correction = sa.Column(sa.Boolean, nullable=False, default=False)
    # created_at provided by TimestampMixin

    delivery = relationship("Delivery", backref="acknowledgements")
class Transaction(Base, TimestampMixin):
    __tablename__ = "transactions"

    id = sa.Column(sa.Integer, primary_key=True)
    transaction_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    contract_id = sa.Column(
        sa.Integer, sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    delivery_id = sa.Column(
        sa.Integer, sa.ForeignKey("deliveries.id", ondelete="SET NULL"), nullable=True, index=True
    )
    quantity_kg = sa.Column(money(12), nullable=False)
    gross_amount = sa.Column(money(14), nullable=False)
    transport_charge = sa.Column(money(12), nullable=False, default=0)
    processing_charge = sa.Column(money(12), nullable=False, default=0)
    other_deductions = sa.Column(money(12), nullable=False, default=0)
    deductions_total = sa.Column(money(12), nullable=False, default=0)
    net_payable = sa.Column(money(14), nullable=False)
    status = sa.Column(
        enum_col(TransactionStatus if False else None, "transaction_status", 16) if False else sa.String(16),
        nullable=False,
        default="pending",
        index=True,
    )
    settled_at = sa.Column(sa.DateTime, nullable=True)
    created_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    contract = relationship("Contract", foreign_keys=[contract_id])
    delivery = relationship("Delivery", foreign_keys=[delivery_id])


class Settlement(Base, TimestampMixin):
    __tablename__ = "settlements"

    id = sa.Column(sa.Integer, primary_key=True)
    settlement_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    transaction_id = sa.Column(
        sa.Integer, sa.ForeignKey("transactions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity_received_kg = sa.Column(money(12), nullable=False)
    grade_breakdown_json = sa.Column(sa.Text, nullable=True)
    agreed_price_per_kg = sa.Column(money(10), nullable=False)
    gross_amount = sa.Column(money(14), nullable=False)
    transport_charge = sa.Column(money(12), nullable=False, default=0)
    processing_charge = sa.Column(money(12), nullable=False, default=0)
    other_deductions = sa.Column(money(12), nullable=False, default=0)
    deductions_total = sa.Column(money(12), nullable=False, default=0)
    net_payable = sa.Column(money(14), nullable=False)
    payment_status = sa.Column(
        enum_col(PaymentStatus, "settlement_payment_status", 16),
        nullable=False,
        default=PaymentStatus.PENDING,
        index=True,
    )
    payment_reference = sa.Column(sa.String(96), nullable=True)
    payment_date = sa.Column(sa.DateTime, nullable=True)
    payment_verified = sa.Column(sa.Boolean, nullable=False, default=False)
    verified_at = sa.Column(sa.DateTime, nullable=True)
    verified_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    settlement_date = sa.Column(sa.Date, nullable=False, default=lambda: utcnow().date())
    remarks = sa.Column(sa.Text, nullable=True)
    pdf_path = sa.Column(sa.String(512), nullable=True)

    __table_args__ = (
        sa.CheckConstraint("net_payable >= 0", name="ck_settlement_net_non_negative"),
        sa.CheckConstraint("quantity_received_kg > 0", name="ck_settlement_quantity_positive"),
    )
