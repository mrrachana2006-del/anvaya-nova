"""Industry discovery schemas (Phase B)."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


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
    is_active: Optional[bool] = None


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
    created_at: str
    updated_at: str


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
    data_origin: str
    verification: str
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


class MatchCriterion(BaseModel):
    criterion: str
    matched: bool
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


class ContactDetailsOut(BaseModel):
    industry_id: int
    industry_name: str
    verification: str
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    website: Optional[str] = None
    note: str
