"""
Crop library, produce listings, AI analysis, post-harvest protocols and value-addition models.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.database.domain.base import CROP_FK, TimestampMixin, money, utcnow
from backend.app.database.domain.enums import (
    AnalysisSource,
    AnalysisStatus,
    ListingStatus,
    QualityGrade,
    StorageType,
    VerificationTier,
    enum_col,
)


class CropVariety(Base, TimestampMixin):
    __tablename__ = "crop_varieties"

    id = sa.Column(sa.Integer, primary_key=True)
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    variety_name = sa.Column(sa.String(120), nullable=False)
    region = sa.Column(sa.String(120), nullable=True)
    source_reference = sa.Column(sa.String(255), nullable=True)

    __table_args__ = (sa.UniqueConstraint("crop_id", "variety_name", name="uq_crop_variety"),)


class ProduceListing(Base, TimestampMixin):
    """A farmer's declared lot of produce ready for analysis / sale."""

    __tablename__ = "produce_listings"

    id = sa.Column(sa.Integer, primary_key=True)
    listing_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    variety = sa.Column(sa.String(120), nullable=True)
    quantity_kg = sa.Column(money(12), nullable=False)
    quantity_original = sa.Column(money(12), nullable=True)
    unit = sa.Column(sa.String(16), nullable=False, default="kg", server_default="kg")
    freshness_label = sa.Column(sa.String(24), nullable=True)
    grade = sa.Column(enum_col(QualityGrade, "listing_grade", 12), nullable=True, index=True)
    freshness_score = sa.Column(sa.Float, nullable=True)
    quality_analysis_id = sa.Column(
        sa.Integer, sa.ForeignKey("quality_analyses.id", ondelete="SET NULL"), nullable=True
    )
    harvest_date = sa.Column(sa.Date, nullable=True)
    state = sa.Column(sa.String(64), nullable=True, index=True)
    district = sa.Column(sa.String(64), nullable=True, index=True)
    asking_price_per_kg = sa.Column(money(10), nullable=True)
    status = sa.Column(
        enum_col(ListingStatus, "listing_status", 24),
        nullable=False,
        default=ListingStatus.DRAFT,
        index=True,
    )
    notes = sa.Column(sa.Text, nullable=True)

    # ---- Stage 6.3 listing detail, lifecycle and concurrency ----------------
    title = sa.Column(sa.String(200), nullable=True)
    price_original = sa.Column(money(12), nullable=True)
    price_unit = sa.Column(
        sa.String(16), nullable=False, default="INR_per_kg", server_default="INR_per_kg"
    )
    available_from = sa.Column(sa.Date, nullable=True)
    available_until = sa.Column(sa.Date, nullable=True, index=True)
    village = sa.Column(sa.String(120), nullable=True)
    collection_location = sa.Column(sa.String(255), nullable=True)
    image_paths = sa.Column(sa.Text, nullable=True)  # JSON array of relative media paths
    published_at = sa.Column(sa.DateTime, nullable=True)
    withdrawn_at = sa.Column(sa.DateTime, nullable=True)
    expired_at = sa.Column(sa.DateTime, nullable=True)
    version = sa.Column(
        sa.Integer, nullable=False, default=1, server_default="1"
    )

    quality_analysis = relationship(
        "QualityAnalysis",
        foreign_keys=[quality_analysis_id],
        lazy="joined",
    )
    events = relationship(
        "ProduceListingEvent",
        back_populates="listing",
        cascade="all, delete-orphan",
        order_by="ProduceListingEvent.id",
    )

    __table_args__ = (
        sa.CheckConstraint("quantity_kg >= 0", name="ck_listing_quantity_positive"),
        sa.CheckConstraint(
            "freshness_score IS NULL OR (freshness_score >= 0 AND freshness_score <= 100)",
            name="ck_listing_freshness_range",
        ),
    )


class QualityAnalysis(Base, TimestampMixin):
    """Persisted result of one image analysis (AI or farmer-declared fallback)."""

    __tablename__ = "quality_analyses"

    id = sa.Column(sa.Integer, primary_key=True)
    analysis_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id = sa.Column(
        sa.Integer, sa.ForeignKey("produce_listings.id", ondelete="SET NULL"), nullable=True
    )
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    source = sa.Column(enum_col(AnalysisSource, "analysis_source", 24), nullable=False, index=True)
    status = sa.Column(
        enum_col(AnalysisStatus, "analysis_status", 24),
        nullable=False,
        default=AnalysisStatus.COMPLETED,
        index=True,
    )
    image_path = sa.Column(sa.String(512), nullable=True)
    image_sha256 = sa.Column(sa.String(64), nullable=True)
    annotated_image_path = sa.Column(sa.String(512), nullable=True)
    model_name = sa.Column(sa.String(120), nullable=True)
    model_version = sa.Column(sa.String(48), nullable=True)
    weights_sha256 = sa.Column(sa.String(64), nullable=True)
    detection_count = sa.Column(sa.Integer, nullable=False, default=0)
    grade_a_count = sa.Column(sa.Integer, nullable=False, default=0)
    grade_b_count = sa.Column(sa.Integer, nullable=False, default=0)
    grade_c_count = sa.Column(sa.Integer, nullable=False, default=0)
    reject_count = sa.Column(sa.Integer, nullable=False, default=0)
    batch_grade = sa.Column(enum_col(QualityGrade, "analysis_batch_grade", 12), nullable=True)
    freshness_index = sa.Column(sa.Float, nullable=True)
    avg_confidence = sa.Column(sa.Float, nullable=True)
    inference_ms = sa.Column(sa.Integer, nullable=True)
    report_path = sa.Column(sa.String(512), nullable=True)
    payload_json = sa.Column(sa.Text, nullable=True)

    predictions = relationship(
        "AIPrediction", back_populates="analysis", cascade="all, delete-orphan"
    )


class AIPrediction(Base):
    """One detected specimen within an analysis."""

    __tablename__ = "ai_predictions"

    id = sa.Column(sa.Integer, primary_key=True)
    analysis_id = sa.Column(
        sa.Integer, sa.ForeignKey("quality_analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_index = sa.Column(sa.Integer, nullable=False)
    bbox_x1 = sa.Column(sa.Float, nullable=True)
    bbox_y1 = sa.Column(sa.Float, nullable=True)
    bbox_x2 = sa.Column(sa.Float, nullable=True)
    bbox_y2 = sa.Column(sa.Float, nullable=True)
    detector_confidence = sa.Column(sa.Float, nullable=True)
    freshness_label = sa.Column(sa.String(64), nullable=True)
    freshness_confidence = sa.Column(sa.Float, nullable=True)
    grade = sa.Column(enum_col(QualityGrade, "prediction_grade", 12), nullable=True)
    grade_confidence = sa.Column(sa.Float, nullable=True)
    visible_defects = sa.Column(sa.Text, nullable=True)  # JSON array of strings
    recommendation = sa.Column(sa.String(255), nullable=True)

    analysis = relationship("QualityAnalysis", back_populates="predictions")

    __table_args__ = (
        sa.UniqueConstraint("analysis_id", "item_index", name="uq_prediction_analysis_item"),
    )


class ProduceListingEvent(Base):
    """Append-only produce listing lifecycle and edit history (Stage 6.3)."""

    __tablename__ = "produce_listing_events"

    id = sa.Column(sa.Integer, primary_key=True)
    listing_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("produce_listings.id", ondelete="CASCADE"),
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
    changes = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    listing = relationship("ProduceListing", back_populates="events")


class StorageRecommendation(Base, TimestampMixin):
    """Crop-specific storage envelope with traceable citations."""

    __tablename__ = "storage_recommendations"

    id = sa.Column(sa.Integer, primary_key=True)
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    storage_type = sa.Column(
        enum_col(StorageType, "storage_type", 24), nullable=False, default=StorageType.COLD
    )
    label = sa.Column(sa.String(120), nullable=True)
    temp_min_c = sa.Column(sa.Float, nullable=True)
    temp_max_c = sa.Column(sa.Float, nullable=True)
    rh_min_pct = sa.Column(sa.Float, nullable=True)
    rh_max_pct = sa.Column(sa.Float, nullable=True)
    ventilation = sa.Column(sa.String(255), nullable=True)
    shelf_life_min_days = sa.Column(sa.Integer, nullable=True)
    shelf_life_max_days = sa.Column(sa.Integer, nullable=True)
    packaging = sa.Column(sa.String(255), nullable=True)
    notes = sa.Column(sa.Text, nullable=True)
    citations_json = sa.Column(sa.Text, nullable=True)
    verification_status = sa.Column(
        enum_col(VerificationTier, "storage_verification", 32),
        nullable=False,
        default=VerificationTier.PENDING_VERIFICATION,
    )


class PostHarvestProtocol(Base, TimestampMixin):
    """One row per crop: the full handling narrative plus citations."""

    __tablename__ = "post_harvest_protocols"

    id = sa.Column(sa.Integer, primary_key=True)
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), unique=True, nullable=False, index=True)
    harvest_maturity = sa.Column(sa.Text, nullable=True)
    sorting_grading = sa.Column(sa.Text, nullable=True)
    cleaning_handling = sa.Column(sa.Text, nullable=True)
    packaging = sa.Column(sa.Text, nullable=True)
    transport = sa.Column(sa.Text, nullable=True)
    precautions_json = sa.Column(sa.Text, nullable=True)
    common_losses_json = sa.Column(sa.Text, nullable=True)
    loss_prevention_json = sa.Column(sa.Text, nullable=True)
    citations_json = sa.Column(sa.Text, nullable=True)
    verification_status = sa.Column(
        enum_col(VerificationTier, "protocol_verification", 32),
        nullable=False,
        default=VerificationTier.PENDING_VERIFICATION,
    )


class ValueAddedProduct(Base, TimestampMixin):
    """A crop-wise processing opportunity with an honest regulatory status."""

    __tablename__ = "value_added_products"

    id = sa.Column(sa.Integer, primary_key=True)
    product_code = sa.Column(sa.String(64), unique=True, nullable=False, index=True)
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    product_name = sa.Column(sa.String(160), nullable=False)
    category = sa.Column(sa.String(64), nullable=True)
    raw_material = sa.Column(sa.String(255), nullable=True)
    processing_method = sa.Column(sa.String(255), nullable=True)
    equipment_json = sa.Column(sa.Text, nullable=True)
    steps_json = sa.Column(sa.Text, nullable=True)
    yield_note = sa.Column(sa.String(255), nullable=True)
    packaging = sa.Column(sa.String(255), nullable=True)
    storage = sa.Column(sa.String(255), nullable=True)
    fssai_reference = sa.Column(sa.String(255), nullable=True)
    fssai_verification_status = sa.Column(
        enum_col(VerificationTier, "vas_fssai_verification", 32),
        nullable=False,
        default=VerificationTier.PENDING_VERIFICATION,
    )
    potential_buyers_json = sa.Column(sa.Text, nullable=True)
    market_opportunity = sa.Column(sa.Text, nullable=True)
    provenance_tier = sa.Column(
        enum_col(VerificationTier, "vas_provenance_tier", 32),
        nullable=False,
        default=VerificationTier.PROCESS_RECOMMENDATION,
    )
    source_url = sa.Column(sa.String(512), nullable=True)
class FarmerStorageRecord(Base, TimestampMixin):
    """A farmer's record of produce placed in storage (Phase E)."""

    __tablename__ = "farmer_storage_records"

    id = sa.Column(sa.Integer, primary_key=True)
    record_code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)
    farmer_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id = sa.Column(
        sa.Integer, sa.ForeignKey("produce_listings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # The deployed 0016 migration and every migrated database declare this
    # foreign key as ON DELETE CASCADE. The metadata previously omitted the
    # action, which made head verification demand an impossible SQLite table
    # rebuild on otherwise-valid databases. Cascade is the historical truth.
    crop_id = sa.Column(
        sa.String(64), sa.ForeignKey(CROP_FK, ondelete="CASCADE"), nullable=False, index=True
    )
    variety = sa.Column(sa.String(120), nullable=True)
    quantity_kg = sa.Column(money(12), nullable=False)
    harvest_date = sa.Column(sa.Date, nullable=True)
    storage_start_date = sa.Column(sa.Date, nullable=False)
    storage_facility = sa.Column(sa.String(120), nullable=True)
    storage_type = sa.Column(
        enum_col(StorageType, "storage_record_type", 24), nullable=True
    )
    observed_temperature_c = sa.Column(sa.Float, nullable=True)
    observed_rh_pct = sa.Column(sa.Float, nullable=True)
    notes = sa.Column(sa.Text, nullable=True)
    remaining_quantity_kg = sa.Column(money(12), nullable=True)
    damaged_quantity_kg = sa.Column(money(12), nullable=True)
    status = sa.Column(sa.String(24), nullable=False, default="active", server_default="active")

    inspections = relationship(
        "StorageInspection", back_populates="record", cascade="all, delete-orphan"
    )


class StorageInspection(Base, TimestampMixin):
    """An inspection entry against a farmer storage record (Phase E)."""

    __tablename__ = "storage_inspections"

    id = sa.Column(sa.Integer, primary_key=True)
    record_id = sa.Column(
        sa.Integer, sa.ForeignKey("farmer_storage_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inspection_date = sa.Column(sa.Date, nullable=False)
    observed_quality = sa.Column(sa.String(255), nullable=True)
    damaged_quantity_kg = sa.Column(money(12), nullable=True)
    remaining_quantity_kg = sa.Column(money(12), nullable=True)
    notes = sa.Column(sa.Text, nullable=True)

    record = relationship("FarmerStorageRecord", back_populates="inspections")
