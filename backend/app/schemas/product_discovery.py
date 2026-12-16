"""Schemas for Stage 2.2 product discovery backend foundation.

These schemas deliberately keep the Phase 1 product-to-industry mapping
separate from eligible discovery results. Mapping categories are qualitative
guidance; an industry is only discoverable when it is active, VERIFIED,
non-demo, belongs to a mapped processing category, and has validated
product-scoped eligibility evidence.
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.schemas.common import ProvenanceType, VerificationStatus
from backend.app.schemas.product_industry_mapping import (
    INDUSTRY_CATEGORY_VALUES,
    MappingStatus,
    UnsupportedIndustryCategory,
)

EligibilityBasis = Literal[
    "documented_product_capability",
    "published_product_specific_requirement",
]


class ProductDiscoveryRequest(BaseModel):
    """Optional filters and pagination accepted by product discovery."""

    crop_id: Optional[str] = Field(default=None, max_length=64)
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    category: Optional[str] = Field(default=None, max_length=32)
    search: Optional[str] = Field(default=None, max_length=120)
    sort_by: Literal["industry_name", "state", "district", "category"] = "industry_name"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("crop_id", "state", "district", "category", "search", mode="before")
    @classmethod
    def _strip_optional_text(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class ProductEligibilityEvidence(BaseModel):
    """Validated product-scoped eligibility evidence for one industry.

    This is the internal contract between the discovery service and its
    evidence provider. It is never accepted from API clients. Stage 2.2 has no
    database fields for documented product capabilities or product-specific
    procurement requirements, so the production provider returns no evidence
    and the discovery endpoint honestly returns no eligible industries.
    """

    industry_id: int = Field(ge=1)
    basis: EligibilityBasis
    matched_category: str = Field(min_length=1)
    explanation: str = Field(min_length=1, max_length=500)
    requirement_id: Optional[int] = Field(default=None, ge=1)

    @field_validator("matched_category")
    @classmethod
    def _validate_matched_category(cls, value: str) -> str:
        if value not in INDUSTRY_CATEGORY_VALUES:
            raise ValueError(
                f"Unknown industry category '{value}'. "
                f"Allowed: {', '.join(INDUSTRY_CATEGORY_VALUES)}."
            )
        return value

    @model_validator(mode="after")
    def _validate_basis_reference(self) -> "ProductEligibilityEvidence":
        if self.basis == "published_product_specific_requirement":
            if self.requirement_id is None:
                raise ValueError(
                    "published_product_specific_requirement evidence requires requirement_id."
                )
        elif self.requirement_id is not None:
            raise ValueError(
                "documented_product_capability evidence must not carry requirement_id."
            )
        return self


class ProductDiscoveryFiltersApplied(BaseModel):
    """Filters that were actually applied to the discovery query."""

    crop_id: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    category: Optional[str] = None
    search: Optional[str] = None
    sort_by: str = "industry_name"


class ProductDiscoveryItem(BaseModel):
    """One eligible verified industry returned by product discovery."""

    industry_id: int
    industry_name: str
    industry_category: str
    description: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    eligibility_basis: EligibilityBasis
    matched_mapped_category: str
    requirement_id: Optional[int] = None
    explanation: str
    verification: str
    data_origin: str
    contact_available: bool = False


class ProductDiscoveryResponse(BaseModel):
    """Mapping context, explanations, filters and eligible industries."""

    product_id: str
    product_name: str
    product_category: str
    crop_id: str
    crop_name: str
    mapping_status: MappingStatus
    mapping_reason: str
    mapping_set_id: str
    mapping_source_catalogue: str
    mapping_verification_status: VerificationStatus
    mapping_provenance: ProvenanceType
    mapped_industry_categories: List[str] = []
    channel_industry_categories: List[str] = []
    unsupported_industry_categories: List[UnsupportedIndustryCategory] = []
    original_b2b_buyer_categories: List[str] = []
    explanations: List[str] = []
    eligibility_rules: List[str] = []
    raw_crop_requirements_used_for_eligibility: bool = False
    filters: ProductDiscoveryFiltersApplied
    total: int
    page: int
    page_size: int
    items: List[ProductDiscoveryItem] = []
    disclaimer: str
