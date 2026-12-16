"""
Identity, access and buyer-organisation models.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship, validates

from backend.app.database.session import Base
from backend.app.database.domain.base import CROP_FK, TimestampMixin, money, utcnow
from backend.app.database.domain.enums import (
    DataOrigin,
    IndustryCategory,
    RequirementStatus,
    UserRole,
    VerificationStatus,
    enum_col,
)


class User(Base, TimestampMixin):
    """Single account table for every actor; the role decides the workspace."""

    __tablename__ = "users"

    id = sa.Column(sa.Integer, primary_key=True)
    email = sa.Column(sa.String(255), unique=True, nullable=False, index=True)
    phone = sa.Column(sa.String(20), unique=True, nullable=True, index=True)
    password_hash = sa.Column(sa.String(255), nullable=False)
    role = sa.Column(enum_col(UserRole, "user_role", 16), nullable=False, index=True)
    full_name = sa.Column(sa.String(160), nullable=False)
    is_active = sa.Column(sa.Boolean, nullable=False, default=True)
    is_verified = sa.Column(sa.Boolean, nullable=False, default=False)
    last_login_at = sa.Column(sa.DateTime, nullable=True)

    farmer_profile = relationship(
        "FarmerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    buyer_profile = relationship(
        "BuyerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="BuyerProfile.user_id",
    )

    __table_args__ = (sa.Index("ix_users_role_active", "role", "is_active"),)


class RefreshToken(Base):
    """Server-side refresh-token registry so sessions can be revoked."""

    __tablename__ = "refresh_tokens"

    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    family_id = sa.Column(sa.String(64), nullable=False, index=True)
    jti = sa.Column(sa.String(64), unique=True, nullable=False, index=True)
    token_fingerprint = sa.Column(sa.String(64), nullable=False, index=True)
    issued_at = sa.Column(sa.DateTime, nullable=False, default=utcnow)
    expires_at = sa.Column(sa.DateTime, nullable=False)
    revoked_at = sa.Column(sa.DateTime, nullable=True)
    user_agent = sa.Column(sa.String(255), nullable=True)
    ip_address = sa.Column(sa.String(64), nullable=True)

    user = relationship("User")

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None and self.expires_at > utcnow()


class FarmerProfile(Base, TimestampMixin):
    __tablename__ = "farmer_profiles"

    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    farmer_code = sa.Column(sa.String(32), unique=True, nullable=False, index=True)
    state = sa.Column(sa.String(64), nullable=True, index=True)
    district = sa.Column(sa.String(64), nullable=True, index=True)
    taluk = sa.Column(sa.String(64), nullable=True)
    village = sa.Column(sa.String(96), nullable=True)
    pin_code = sa.Column(sa.String(10), nullable=True)
    land_area_acres = sa.Column(sa.Float, nullable=True)
    farming_type = sa.Column(sa.String(64), nullable=True)
    notes = sa.Column(sa.Text, nullable=True)

    user = relationship("User", back_populates="farmer_profile")
    crops = relationship("FarmerCrop", back_populates="farmer", cascade="all, delete-orphan")


class FarmerCrop(Base):
    __tablename__ = "farmer_crops"

    id = sa.Column(sa.Integer, primary_key=True)
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    season = sa.Column(sa.String(32), nullable=False, default="Kharif")
    area_acres = sa.Column(sa.Float, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow)

    farmer = relationship("FarmerProfile", back_populates="crops")

    __table_args__ = (
        sa.UniqueConstraint("farmer_id", "crop_id", "season", name="uq_farmer_crop_season"),
    )


class BuyerProfile(Base, TimestampMixin):
    """Organisation-level buyer record; requires administrator approval before trading."""

    __tablename__ = "buyer_profiles"

    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    buyer_code = sa.Column(sa.String(32), unique=True, nullable=False, index=True)
    organization_name = sa.Column(sa.String(200), nullable=False)
    organization_type = sa.Column(sa.String(96), nullable=True)
    gstin = sa.Column(sa.String(20), nullable=True)
    contact_person = sa.Column(sa.String(160), nullable=True)
    contact_phone = sa.Column(sa.String(20), nullable=True)
    contact_email = sa.Column(sa.String(255), nullable=True)
    website = sa.Column(sa.String(255), nullable=True)
    verification = sa.Column(
        enum_col(VerificationStatus, "buyer_verification", 16),
        nullable=False,
        default=VerificationStatus.PENDING,
        index=True,
    )
    is_approved = sa.Column(sa.Boolean, nullable=False, default=False, index=True)
    approved_by = sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = sa.Column(sa.DateTime, nullable=True)
    rejection_reason = sa.Column(sa.Text, nullable=True)

    user = relationship("User", back_populates="buyer_profile", foreign_keys=[user_id])
    industries = relationship("Industry", back_populates="buyer", cascade="all, delete-orphan")
    approver = relationship("User", foreign_keys=[approved_by])

    @validates("is_approved")
    def _sync_verification_on_approval(self, key, value):
        # Keep is_approved and verification from contradicting each other.
        if value is True:
            self.verification = VerificationStatus.VERIFIED
            self.rejection_reason = None
        elif value is False and getattr(self, "verification", None) == VerificationStatus.VERIFIED:
            self.verification = VerificationStatus.PENDING
        return value


class Industry(Base, TimestampMixin):
    """A physical processing/wholesale facility owned by a buyer organisation."""

    __tablename__ = "industries"

    id = sa.Column(sa.Integer, primary_key=True)
    buyer_id = sa.Column(
        sa.Integer, sa.ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    industry_name = sa.Column(sa.String(200), nullable=False, index=True)
    category = sa.Column(
        enum_col(IndustryCategory, "industry_category", 32), nullable=False, index=True
    )
    address_line = sa.Column(sa.String(255), nullable=True)
    city = sa.Column(sa.String(120), nullable=True)
    state = sa.Column(sa.String(64), nullable=True, index=True)
    district = sa.Column(sa.String(64), nullable=True, index=True)
    pin_code = sa.Column(sa.String(10), nullable=True)
    latitude = sa.Column(sa.Float, nullable=True)
    longitude = sa.Column(sa.Float, nullable=True)
    annual_capacity_mt = sa.Column(sa.Float, nullable=True)
    description = sa.Column(sa.Text, nullable=True)
    contact_person = sa.Column(sa.String(120), nullable=True)
    contact_phone = sa.Column(sa.String(32), nullable=True)
    contact_email = sa.Column(sa.String(255), nullable=True)
    website = sa.Column(sa.String(255), nullable=True)
    acceptable_defects = sa.Column(sa.String(255), nullable=True)
    processing_purpose = sa.Column(sa.String(255), nullable=True)
    pickup_available = sa.Column(sa.Boolean, nullable=True)
    # Stage 6.1 registry fields. Business identifiers are owner/admin-only in the API.
    business_registration_number = sa.Column(sa.String(128), nullable=True)
    business_registration_type = sa.Column(sa.String(64), nullable=True)
    gstin = sa.Column(sa.String(20), nullable=True)
    supported_commodities = sa.Column(sa.Text, nullable=True)
    processing_capacity_note = sa.Column(sa.String(255), nullable=True)
    data_origin = sa.Column(
        enum_col(DataOrigin, "industry_data_origin", 20),
        nullable=False,
        default=DataOrigin.USER_REGISTERED,
        index=True,
    )
    verification = sa.Column(
        enum_col(VerificationStatus, "industry_verification", 16),
        nullable=False,
        default=VerificationStatus.PENDING,
    )
    # Workflow detail. ``VerificationStatus`` keeps its historical four values;
    # UNDER_REVIEW is derived from a non-null ``review_started_at`` so no enum
    # CHECK rewrite is needed on existing databases.
    review_started_at = sa.Column(sa.DateTime, nullable=True)
    reviewed_at = sa.Column(sa.DateTime, nullable=True)
    reviewed_by = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verification_note = sa.Column(sa.Text, nullable=True)
    suspended_at = sa.Column(sa.DateTime, nullable=True)
    is_active = sa.Column(sa.Boolean, nullable=False, default=True)

    buyer = relationship("BuyerProfile", back_populates="industries")
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    requirements = relationship(
        "IndustryRequirement", back_populates="industry", cascade="all, delete-orphan"
    )
    verification_events = relationship(
        "IndustryVerificationEvent",
        back_populates="industry",
        cascade="all, delete-orphan",
        order_by="IndustryVerificationEvent.id",
    )

    @property
    def is_demonstration(self) -> bool:
        return self.data_origin == DataOrigin.DEMONSTRATION


class IndustryRequirement(Base, TimestampMixin):
    """What an industry will buy: crop, grade band, quantity band and offered price."""

    __tablename__ = "industry_requirements"

    id = sa.Column(sa.Integer, primary_key=True)
    industry_id = sa.Column(
        sa.Integer, sa.ForeignKey("industries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    variety = sa.Column(sa.String(96), nullable=True)
    required_grades = sa.Column(sa.String(32), nullable=False, default="A,B")
    min_freshness_pct = sa.Column(sa.Float, nullable=True)
    min_quantity_kg = sa.Column(money(12), nullable=False, default=0)
    max_quantity_kg = sa.Column(money(12), nullable=True)
    offered_price_per_kg = sa.Column(money(10), nullable=True)
    procurement_frequency = sa.Column(sa.String(64), nullable=True)
    delivery_terms = sa.Column(sa.String(255), nullable=True)
    preferred_state = sa.Column(sa.String(64), nullable=True)
    preferred_district = sa.Column(sa.String(64), nullable=True)
    max_distance_km = sa.Column(sa.Float, nullable=True)
    processing_purpose = sa.Column(sa.String(255), nullable=True)
    valid_from = sa.Column(sa.Date, nullable=True)
    valid_to = sa.Column(sa.Date, nullable=True)
    is_active = sa.Column(sa.Boolean, nullable=False, default=True, index=True)

    # ---- Stage 6.2 lifecycle and procurement detail -------------------------
    # ``status`` is the authoritative lifecycle state. ``is_active`` is kept in
    # sync for historical callers and matching queries: only PUBLISHED rows are
    # active. Drafts are private and never matchable.
    status = sa.Column(
        enum_col(RequirementStatus, "requirement_status", 16),
        nullable=False,
        default=RequirementStatus.DRAFT,
        server_default=RequirementStatus.DRAFT.value,
        index=True,
    )
    title = sa.Column(sa.String(200), nullable=True)
    total_quantity_kg = sa.Column(money(12), nullable=True)
    quantity_unit = sa.Column(
        sa.String(16), nullable=False, default="kg", server_default="kg"
    )
    currency = sa.Column(sa.String(3), nullable=False, default="INR", server_default="INR")
    price_unit = sa.Column(
        sa.String(16), nullable=False, default="INR_per_kg", server_default="INR_per_kg"
    )
    price_type = sa.Column(
        sa.String(16), nullable=False, default="indicative", server_default="indicative"
    )
    min_price_per_kg = sa.Column(money(10), nullable=True)
    max_price_per_kg = sa.Column(money(10), nullable=True)
    price_updated_at = sa.Column(sa.DateTime, nullable=True)
    collection_location = sa.Column(sa.String(255), nullable=True)
    quality_requirements = sa.Column(sa.Text, nullable=True)
    moisture_max_pct = sa.Column(sa.Float, nullable=True)
    published_at = sa.Column(sa.DateTime, nullable=True)
    paused_at = sa.Column(sa.DateTime, nullable=True)
    closed_at = sa.Column(sa.DateTime, nullable=True)
    expired_at = sa.Column(sa.DateTime, nullable=True)
    created_by = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # Optimistic concurrency token: clients may send the version they read and
    # the update is refused when another writer has already moved it forward.
    version = sa.Column(
        sa.Integer, nullable=False, default=1, server_default="1"
    )

    industry = relationship("Industry", back_populates="requirements")
    events = relationship(
        "IndustryRequirementEvent",
        back_populates="requirement",
        cascade="all, delete-orphan",
        order_by="IndustryRequirementEvent.id",
    )

    __table_args__ = (
        sa.CheckConstraint(
            "max_quantity_kg IS NULL OR max_quantity_kg >= min_quantity_kg",
            name="ck_industry_requirement_qty_range",
        ),
        sa.CheckConstraint(
            "offered_price_per_kg IS NULL OR offered_price_per_kg > 0",
            name="ck_industry_requirement_price_positive",
        ),
    )

    @property
    def grade_list(self) -> list[str]:
        return [g.strip() for g in (self.required_grades or "").split(",") if g.strip()]


class IndustryRequirementEvent(Base):
    """Append-only procurement requirement lifecycle history.

    It records every state transition and material edit (quantity, price) with
    the actor and reason. Ordinary users cannot edit or delete these rows.
    """

    __tablename__ = "industry_requirement_events"

    id = sa.Column(sa.Integer, primary_key=True)
    requirement_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("industry_requirements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action = sa.Column(sa.String(32), nullable=False, index=True)
    from_status = sa.Column(sa.String(16), nullable=True)
    to_status = sa.Column(sa.String(16), nullable=True)
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    reason = sa.Column(sa.Text, nullable=True)
    changes = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    requirement = relationship("IndustryRequirement", back_populates="events")
    actor = relationship("User", foreign_keys=[actor_user_id])


class IndustryVerificationEvent(Base):
    """Append-only approval/verification evidence history for an industry.

    Rows are never edited or deleted by the application. They record who changed a
    workflow state, why, and which evidence supported the decision. This is the
    approval-history source of truth; the audit log remains the platform-wide trail.
    """

    __tablename__ = "industry_verification_events"

    id = sa.Column(sa.Integer, primary_key=True)
    industry_id = sa.Column(
        sa.Integer, sa.ForeignKey("industries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action = sa.Column(sa.String(32), nullable=False, index=True)
    from_state = sa.Column(sa.String(32), nullable=True)
    to_state = sa.Column(sa.String(32), nullable=True)
    actor_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role = sa.Column(sa.String(16), nullable=True)
    reason = sa.Column(sa.Text, nullable=True)
    evidence_type = sa.Column(sa.String(64), nullable=True)
    evidence_reference = sa.Column(sa.String(255), nullable=True)
    notes = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    industry = relationship("Industry", back_populates="verification_events")
    actor = relationship("User", foreign_keys=[actor_user_id])
