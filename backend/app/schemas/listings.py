"""Listing schemas (Stage 6.3 farmer produce listings)."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ListingCreate(BaseModel):
    # ---- Identity and produce ------------------------------------------------
    title: Optional[str] = Field(default=None, max_length=200)
    crop_id: str
    variety: Optional[str] = Field(default=None, max_length=120)
    quantity: float = Field(gt=0, le=1_000_000_000)
    unit: str = "kg"
    grade: Optional[str] = None  # A/B/C or None (not graded)
    freshness: Optional[str] = None  # Fresh/Moderate/Poor or None

    # ---- Price ---------------------------------------------------------------
    expected_price: Optional[float] = Field(default=None, ge=0, le=1_000_000_000)
    price_original: Optional[float] = Field(default=None, ge=0, le=1_000_000_000)
    price_unit: Optional[str] = None  # INR_per_kg / INR_per_quintal / INR_per_tonne

    # ---- Dates and location --------------------------------------------------
    harvest_date: Optional[date] = None
    available_from: Optional[date] = None
    available_until: Optional[date] = None
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    village: Optional[str] = Field(default=None, max_length=120)
    collection_location: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)

    # ---- Quality reference and images ---------------------------------------
    quality_analysis_id: Optional[int] = Field(default=None, ge=1)
    images: Optional[List[str]] = Field(default=None, max_length=8)

    # ``published`` is the default so the historical API remains a one-call
    # publish. A client explicitly asking for a draft sends ``status="draft"``.
    status: Optional[str] = "published"

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = value.strip().lower()
        if normalized == "active":  # legacy alias for a live listing
            return "published"
        if normalized not in ("draft", "published"):
            raise ValueError("Initial status must be 'draft' or 'published'.")
        return normalized


class ListingUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    crop_id: Optional[str] = None
    variety: Optional[str] = Field(default=None, max_length=120)
    quantity: Optional[float] = Field(default=None, gt=0, le=1_000_000_000)
    unit: Optional[str] = None
    grade: Optional[str] = None
    freshness: Optional[str] = None
    expected_price: Optional[float] = Field(default=None, ge=0, le=1_000_000_000)
    price_original: Optional[float] = Field(default=None, ge=0, le=1_000_000_000)
    price_unit: Optional[str] = None
    harvest_date: Optional[date] = None
    available_from: Optional[date] = None
    available_until: Optional[date] = None
    description: Optional[str] = Field(default=None, max_length=4000)
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    village: Optional[str] = Field(default=None, max_length=120)
    collection_location: Optional[str] = Field(default=None, max_length=255)
    quality_analysis_id: Optional[int] = Field(default=None, ge=1)
    images: Optional[List[str]] = Field(default=None, max_length=8)
    # Optimistic concurrency token. When supplied it must match the stored
    # version or the update is rejected with HTTP 409.
    version: Optional[int] = Field(default=None, ge=1)


class ListingTransitionRequest(BaseModel):
    version: Optional[int] = Field(default=None, ge=1)
    reason: Optional[str] = Field(default=None, max_length=500)


class ListingQualityOut(BaseModel):
    analysis_id: int
    analysis_code: str
    crop_id: str
    status: str
    source: str
    grade: Optional[str] = None
    freshness: Optional[str] = None
    detected_count: int = 0
    fresh_count: int = 0
    rotten_count: int = 0
    marketable_recovery_percentage: Optional[float] = None
    analysis_date: Optional[str] = None
    model_name: Optional[str] = None
    independently_verified: bool = False
    disclaimer: str


class ListingOut(BaseModel):
    id: int
    listing_code: str
    farmer_id: int
    title: Optional[str] = None
    crop_id: str
    variety: Optional[str] = None
    quantity_kg: float
    quantity: Optional[float] = None
    unit: str = "kg"
    grade: Optional[str] = None
    freshness_score: Optional[float] = None
    freshness_label: Optional[str] = None
    harvest_date: Optional[date] = None
    available_from: Optional[date] = None
    available_until: Optional[date] = None
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    collection_location: Optional[str] = None
    asking_price_per_kg: Optional[float] = None
    price_original: Optional[float] = None
    price_unit: str = "INR_per_kg"
    status: str
    notes: Optional[str] = None
    quality_analysis_id: Optional[int] = None
    quality: Optional[ListingQualityOut] = None
    image_paths: List[str] = Field(default_factory=list)
    published_at: Optional[str] = None
    withdrawn_at: Optional[str] = None
    expired_at: Optional[str] = None
    version: int = 1
    is_expired: bool = False
    created_at: str
    updated_at: str


class PublicListingOut(BaseModel):
    """Buyer-facing projection that intentionally omits private farmer data."""

    id: int
    listing_code: str
    title: Optional[str] = None
    crop_id: str
    variety: Optional[str] = None
    quantity_kg: float
    quantity: Optional[float] = None
    unit: str = "kg"
    grade: Optional[str] = None
    freshness_label: Optional[str] = None
    harvest_date: Optional[date] = None
    available_from: Optional[date] = None
    available_until: Optional[date] = None
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    collection_location: Optional[str] = None
    asking_price_per_kg: Optional[float] = None
    price_original: Optional[float] = None
    price_unit: str = "INR_per_kg"
    status: str
    notes: Optional[str] = None
    quality: Optional[ListingQualityOut] = None
    image_paths: List[str] = Field(default_factory=list)
    published_at: Optional[str] = None
    available_now: bool = True


class ListingListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[ListingOut]


class PublicListingListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[PublicListingOut]


class ListingEventOut(BaseModel):
    id: int
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    changes: Optional[str] = None
    created_at: str


class ListingHistoryResponse(BaseModel):
    listing_id: int
    total: int
    events: list[ListingEventOut]
