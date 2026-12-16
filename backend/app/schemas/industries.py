"""Industry discovery schemas (Phase B / Stage 6.1)."""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")


class IndustryCreate(BaseModel):
    industry_name: str = Field(min_length=1, max_length=200)
    category: str
    description: Optional[str] = None
    address_line: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    pin_code: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    annual_capacity_mt: Optional[float] = Field(default=None, ge=0)
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    website: Optional[str] = None
    acceptable_defects: Optional[str] = None
    processing_purpose: Optional[str] = None
    pickup_available: Optional[bool] = None
    business_registration_number: Optional[str] = Field(default=None, max_length=128)
    business_registration_type: Optional[str] = Field(default=None, max_length=64)
    gstin: Optional[str] = Field(default=None, max_length=20)
    supported_commodities: Optional[List[str]] = None
    processing_capacity_note: Optional[str] = Field(default=None, max_length=255)

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        value = str(v).strip().upper()
        if not _GSTIN_RE.match(value):
            raise ValueError("Enter a valid 15-character GSTIN.")
        return value


class IndustryUpdate(BaseModel):
    industry_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = None
    description: Optional[str] = None
    address_line: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    pin_code: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    annual_capacity_mt: Optional[float] = Field(default=None, ge=0)
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    website: Optional[str] = None
    acceptable_defects: Optional[str] = None
    processing_purpose: Optional[str] = None
    pickup_available: Optional[bool] = None
    business_registration_number: Optional[str] = Field(default=None, max_length=128)
    business_registration_type: Optional[str] = Field(default=None, max_length=64)
    gstin: Optional[str] = Field(default=None, max_length=20)
    supported_commodities: Optional[List[str]] = None
    processing_capacity_note: Optional[str] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        value = str(v).strip().upper()
        if not _GSTIN_RE.match(value):
            raise ValueError("Enter a valid 15-character GSTIN.")
        return value


class IndustryRequirementCreate(BaseModel):
    crop_id: str = Field(min_length=1, max_length=64)
    variety: Optional[str] = None
    required_grades: str = "A,B"
    min_freshness_pct: Optional[float] = Field(default=None, ge=0, le=100)
    min_quantity_kg: float = Field(default=0, ge=0)
    max_quantity_kg: Optional[float] = Field(default=None, gt=0)
    offered_price_per_kg: Optional[float] = Field(default=None, gt=0)
    procurement_frequency: Optional[str] = None
    delivery_terms: Optional[str] = None
    preferred_state: Optional[str] = None
    preferred_district: Optional[str] = None
    max_distance_km: Optional[float] = Field(default=None, gt=0)
    processing_purpose: Optional[str] = None
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    is_active: bool = True

    # ---- Stage 6.2 procurement detail --------------------------------------
    # ``status`` defaults to published for backward compatibility with the
    # Phase B create endpoint. Send "draft" to save without publishing.
    status: Optional[str] = Field(default=None, pattern="^(draft|published)$")
    title: Optional[str] = Field(default=None, max_length=200)
    total_quantity_kg: Optional[float] = Field(default=None, gt=0)
    quantity_unit: str = Field(default="kg", max_length=16)
    currency: str = Field(default="INR", max_length=3)
    price_unit: str = Field(default="INR_per_kg", max_length=16)
    price_type: str = Field(default="indicative", pattern="^(indicative|confirmed)$")
    min_price_per_kg: Optional[float] = Field(default=None, ge=0)
    max_price_per_kg: Optional[float] = Field(default=None, ge=0)
    collection_location: Optional[str] = Field(default=None, max_length=255)
    quality_requirements: Optional[str] = Field(default=None, max_length=2000)
    moisture_max_pct: Optional[float] = Field(default=None, ge=0, le=100)


class IndustryRequirementUpdate(BaseModel):
    variety: Optional[str] = None
    required_grades: Optional[str] = None
    min_freshness_pct: Optional[float] = Field(default=None, ge=0, le=100)
    min_quantity_kg: Optional[float] = Field(default=None, ge=0)
    max_quantity_kg: Optional[float] = Field(default=None, gt=0)
    offered_price_per_kg: Optional[float] = Field(default=None, gt=0)
    procurement_frequency: Optional[str] = None
    delivery_terms: Optional[str] = None
    preferred_state: Optional[str] = None
    preferred_district: Optional[str] = None
    max_distance_km: Optional[float] = Field(default=None, gt=0)
    processing_purpose: Optional[str] = None
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    is_active: Optional[bool] = None

    # ---- Stage 6.2 editable detail -----------------------------------------
    title: Optional[str] = Field(default=None, max_length=200)
    total_quantity_kg: Optional[float] = Field(default=None, gt=0)
    quantity_unit: Optional[str] = Field(default=None, max_length=16)
    currency: Optional[str] = Field(default=None, max_length=3)
    price_unit: Optional[str] = Field(default=None, max_length=16)
    price_type: Optional[str] = Field(default=None, pattern="^(indicative|confirmed)$")
    min_price_per_kg: Optional[float] = Field(default=None, ge=0)
    max_price_per_kg: Optional[float] = Field(default=None, ge=0)
    collection_location: Optional[str] = Field(default=None, max_length=255)
    quality_requirements: Optional[str] = Field(default=None, max_length=2000)
    moisture_max_pct: Optional[float] = Field(default=None, ge=0, le=100)
    # Optimistic concurrency: supply the version last read.
    expected_version: Optional[int] = Field(default=None, ge=1)


class IndustryRequirementOut(BaseModel):
    id: int
    industry_id: int
    crop_id: str
    variety: Optional[str] = None
    required_grades: str
    min_freshness_pct: Optional[float] = None
    min_quantity_kg: float
    max_quantity_kg: Optional[float] = None
    offered_price_per_kg: Optional[float] = None
    procurement_frequency: Optional[str] = None
    delivery_terms: Optional[str] = None
    preferred_state: Optional[str] = None
    preferred_district: Optional[str] = None
    max_distance_km: Optional[float] = None
    processing_purpose: Optional[str] = None
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    is_active: bool
    is_currently_valid: bool = True
    # ---- Stage 6.2 ---------------------------------------------------------
    status: str = "published"
    title: Optional[str] = None
    total_quantity_kg: Optional[float] = None
    quantity_unit: str = "kg"
    currency: str = "INR"
    price_unit: str = "INR_per_kg"
    price_type: str = "indicative"
    min_price_per_kg: Optional[float] = None
    max_price_per_kg: Optional[float] = None
    price_updated_at: Optional[str] = None
    collection_location: Optional[str] = None
    quality_requirements: Optional[str] = None
    moisture_max_pct: Optional[float] = None
    published_at: Optional[str] = None
    paused_at: Optional[str] = None
    closed_at: Optional[str] = None
    expired_at: Optional[str] = None
    created_by: Optional[int] = None
    version: int = 1
    created_at: str
    updated_at: str


class IndustryRequirementListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[IndustryRequirementOut] = []


class RequirementTransitionRequest(BaseModel):
    """Reason and optimistic-concurrency token for a lifecycle action."""

    reason: Optional[str] = Field(default=None, max_length=2000)
    expected_version: Optional[int] = Field(default=None, ge=1)


class IndustryRequirementEventOut(BaseModel):
    id: int
    requirement_id: int
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    changes: Optional[str] = None
    created_at: str


class IndustryRequirementHistoryResponse(BaseModel):
    requirement_id: int
    total: int
    items: List[IndustryRequirementEventOut] = []


class IndustryOut(BaseModel):
    id: int
    buyer_id: int
    industry_name: str
    category: str
    description: Optional[str] = None
    address_line: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    pin_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    annual_capacity_mt: Optional[float] = None
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    website: Optional[str] = None
    acceptable_defects: Optional[str] = None
    processing_purpose: Optional[str] = None
    pickup_available: Optional[bool] = None
    business_registration_number: Optional[str] = None
    business_registration_type: Optional[str] = None
    gstin: Optional[str] = None
    supported_commodities: List[str] = []
    processing_capacity_note: Optional[str] = None
    data_origin: str
    verification: str
    workflow_state: str
    review_started_at: Optional[str] = None
    reviewed_at: Optional[str] = None
    reviewed_by: Optional[int] = None
    verification_note: Optional[str] = None
    suspended_at: Optional[str] = None
    is_active: bool
    is_demonstration: bool
    contact_visible: bool = False
    requirements: List[IndustryRequirementOut] = []
    created_at: str
    updated_at: str


class IndustryListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[IndustryOut]


DEFAULT_MATCH_WEIGHTS: Dict[str, float] = {
    "commodity": 0.30,
    "quality": 0.20,
    "quantity": 0.15,
    "location": 0.12,
    "distance": 0.08,
    "price": 0.10,
    "availability": 0.05,
}


class MatchWeights(BaseModel):
    """Configurable factor weights for the explainable matching score.

    Weights do not have to add up to one; the service normalises them over the
    factors that could be evaluated. A zero weight removes a factor from the
    score without removing its explanation.
    """

    commodity: float = Field(default=0.30, ge=0, le=1)
    quality: float = Field(default=0.20, ge=0, le=1)
    quantity: float = Field(default=0.15, ge=0, le=1)
    location: float = Field(default=0.12, ge=0, le=1)
    distance: float = Field(default=0.08, ge=0, le=1)
    price: float = Field(default=0.10, ge=0, le=1)
    availability: float = Field(default=0.05, ge=0, le=1)

    @model_validator(mode="after")
    def _at_least_one_weight(self) -> "MatchWeights":
        if sum(self.model_dump().values()) <= 0:
            raise ValueError("At least one matching weight must be greater than zero.")
        return self


class MatchRequest(BaseModel):
    """Farmer-side matching input. A saved listing may be used instead of manual fields."""

    listing_code: Optional[str] = None
    crop_id: Optional[str] = None
    variety: Optional[str] = None
    grade: Optional[str] = None
    freshness_score: Optional[float] = Field(default=None, ge=0, le=100)
    defects_pct: Optional[float] = Field(default=None, ge=0, le=100)
    quantity_kg: Optional[float] = Field(default=None, gt=0)
    asking_price_per_kg: Optional[float] = Field(default=None, gt=0)
    state: Optional[str] = None
    district: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    max_distance_km: Optional[float] = Field(default=None, gt=0)

    # ---- Stage 6.4 presentation and provenance ------------------------------
    # ``quality_source`` is informational: a grade from an attached AI scan is
    # labelled AI-assisted, never presented as a laboratory certificate.
    quality_source: Optional[str] = None
    quality_certified: bool = False
    sort_by: str = Field(default="score", pattern="^(score|distance)$")
    eligible_only: bool = False
    min_score: Optional[float] = Field(default=None, ge=0, le=100)
    weights: Optional[MatchWeights] = None


class MatchCriterion(BaseModel):
    criterion: str
    matched: bool
    detail: str


class MatchScoreFactor(BaseModel):
    """One weighted factor behind a matching score.

    ``status`` is ``matched``, ``unmet``, ``missing`` or ``not_applicable``.
    Missing information is never converted into a silent success.
    """

    factor: str
    label: str
    weight: float
    status: str
    contribution: float
    detail: str


class MatchResult(BaseModel):
    industry_id: int
    industry_name: str
    requirement_id: int
    industry_category: str
    state: Optional[str] = None
    district: Optional[str] = None
    match_status: str
    match_score: Optional[float] = None
    matched_criteria: List[MatchCriterion] = []
    unmatched_criteria: List[MatchCriterion] = []
    missing_information: List[str] = []
    reasons: List[str] = []
    rejection_reasons: List[str] = []
    verification: str
    data_origin: str
    source: str
    contact_available: bool
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    website: Optional[str] = None
    disclaimer: str

    # ---- Stage 6.4 explainability and requirement detail --------------------
    eligible: bool = True
    score_breakdown: List[MatchScoreFactor] = []
    unmet_requirements: List[str] = []
    explanation: str = ""
    distance_km: Optional[float] = None
    quantity_kg: Optional[float] = None
    required_min_quantity_kg: Optional[float] = None
    required_max_quantity_kg: Optional[float] = None
    remaining_capacity_kg: Optional[float] = None
    required_grades: Optional[str] = None
    min_freshness_pct: Optional[float] = None
    max_distance_km: Optional[float] = None
    offered_price_per_kg: Optional[float] = None
    price_type: Optional[str] = None
    price_note: Optional[str] = None
    quality_source: Optional[str] = None
    quality_certified: bool = False


class ListingMatchResult(BaseModel):
    """Industry-side projection of a matching farmer listing.

    The projection deliberately omits farmer identity, phone numbers, e-mail
    addresses and exact coordinates. Industry users only see the commodity lot
    and the region the farmer chose to publish.
    """

    listing_id: int
    listing_code: str
    title: Optional[str] = None
    crop_id: str
    variety: Optional[str] = None
    grade: Optional[str] = None
    freshness_label: Optional[str] = None
    freshness_score: Optional[float] = None
    quantity_kg: float
    unit: str = "kg"
    available_from: Optional[str] = None
    available_until: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    collection_location: Optional[str] = None
    asking_price_per_kg: Optional[float] = None
    price_unit: str = "INR_per_kg"
    quality_source: Optional[str] = None
    quality_certified: bool = False
    distance_km: Optional[float] = None
    match_status: str
    match_score: Optional[float] = None
    eligible: bool = True
    matched_criteria: List[MatchCriterion] = []
    unmatched_criteria: List[MatchCriterion] = []
    missing_information: List[str] = []
    reasons: List[str] = []
    rejection_reasons: List[str] = []
    unmet_requirements: List[str] = []
    score_breakdown: List[MatchScoreFactor] = []
    explanation: str = ""
    disclaimer: str


class RequirementMatchListResponse(BaseModel):
    requirement_id: int
    industry_id: int
    total: int
    eligible_total: int
    sort_by: str = "score"
    items: List[ListingMatchResult] = []


class ContactDetailsOut(BaseModel):
    industry_id: int
    industry_name: str
    verification: str
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    website: Optional[str] = None
    note: str


# --------------------------------------------------------------------------- #
# Stage 6.1 — verification workflow
# --------------------------------------------------------------------------- #
class VerificationDecision(BaseModel):
    """Administrator decision payload. Evidence is mandatory for approval."""

    reason: Optional[str] = Field(default=None, max_length=2000)
    evidence_type: Optional[str] = Field(default=None, max_length=64)
    evidence_reference: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = Field(default=None, max_length=2000)


class SuspendIndustryRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=2000)


class ReinstateIndustryRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=2000)


class IndustryVerificationEventOut(BaseModel):
    id: int
    industry_id: int
    action: str
    from_state: Optional[str] = None
    to_state: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    evidence_type: Optional[str] = None
    evidence_reference: Optional[str] = None
    notes: Optional[str] = None
    created_at: str


class IndustryVerificationHistoryResponse(BaseModel):
    industry_id: int
    total: int
    items: List[IndustryVerificationEventOut] = []


class IndustryVerificationEventListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[IndustryVerificationEventOut] = []
