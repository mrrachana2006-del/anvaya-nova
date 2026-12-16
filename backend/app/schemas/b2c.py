"""B2C direct-selling schemas (Phase C)."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

RETAIL_CHANNEL_VALUES = (
    "direct_consumer",
    "local_retailer",
    "supermarket",
    "online_marketplace",
    "farm_gate",
)


def _check_channel(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    if value not in RETAIL_CHANNEL_VALUES:
        raise ValueError(
            "Unknown channel. Allowed: " + ", ".join(RETAIL_CHANNEL_VALUES)
        )
    return value


class RetailReferenceCreate(BaseModel):
    crop_id: str = Field(min_length=1, max_length=64)
    variety: Optional[str] = Field(default=None, max_length=120)
    grade: Optional[str] = Field(default=None, max_length=12)
    channel: str = "direct_consumer"
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    price_per_kg: float = Field(gt=0, le=100000)
    currency: str = Field(default="INR", max_length=8)
    source_name: str = Field(min_length=3, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=512)
    observed_on: date
    notes: Optional[str] = None

    @field_validator("channel")
    @classmethod
    def validate_channel(cls, value: str) -> str:
        return _check_channel(value) or "direct_consumer"

    @field_validator("observed_on")
    @classmethod
    def validate_observed_on(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("observed_on cannot be in the future.")
        return value

    @field_validator("grade")
    @classmethod
    def normalise_grade(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned:
            return None
        if cleaned not in {"A", "B", "C", "NOT_GRADED"}:
            raise ValueError("grade must be A, B, C or NOT_GRADED.")
        return cleaned


class RetailReferenceOut(BaseModel):
    id: int
    crop_id: str
    crop_name: Optional[str] = None
    variety: Optional[str] = None
    grade: Optional[str] = None
    channel: str
    state: Optional[str] = None
    district: Optional[str] = None
    price_per_kg: float
    currency: str
    source_name: str
    source_url: Optional[str] = None
    observed_on: str
    provenance: str
    is_active: bool
    notes: Optional[str] = None
    created_at: str
    updated_at: str


class RetailReferenceListResponse(BaseModel):
    total: int
    items: List[RetailReferenceOut]
    note: Optional[str] = None


class ChannelOut(BaseModel):
    value: str
    label: str
    description: str
    typical_buyer: str
    requires_packaging: bool


class ChannelListResponse(BaseModel):
    items: List[ChannelOut]
    note: str


class SellingPlanUpsert(BaseModel):
    channel: Optional[str] = None
    selling_quantity_kg: Optional[float] = Field(default=None, gt=0, le=1_000_000)
    expected_retail_price_per_kg: Optional[float] = Field(default=None, gt=0, le=100_000)
    retail_price_reference_id: Optional[int] = Field(default=None, gt=0)
    wastage_pct: Optional[float] = Field(default=None, ge=0, lt=100)
    packaging_type: Optional[str] = Field(default=None, max_length=120)
    packaging_cost_per_kg: Optional[float] = Field(default=None, ge=0, le=100_000)
    transport_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    marketing_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    labour_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    other_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    commission_pct: Optional[float] = Field(default=None, ge=0, lt=100)
    notes: Optional[str] = None

    @field_validator("channel")
    @classmethod
    def validate_channel(cls, value: Optional[str]) -> Optional[str]:
        return _check_channel(value)


class SellingPlanOut(BaseModel):
    listing_id: int
    channel: str
    selling_quantity_kg: Optional[float] = None
    expected_retail_price_per_kg: Optional[float] = None
    retail_price_reference_id: Optional[int] = None
    wastage_pct: float
    packaging_type: Optional[str] = None
    packaging_cost_per_kg: float
    transport_cost_total: float
    marketing_cost_total: float
    labour_cost_total: float
    other_cost_total: float
    commission_pct: float
    notes: Optional[str] = None
    updated_at: Optional[str] = None


class EstimateRequest(BaseModel):
    """Optional overrides; anything omitted falls back to the saved plan."""

    channel: Optional[str] = None
    selling_quantity_kg: Optional[float] = Field(default=None, gt=0, le=1_000_000)
    expected_retail_price_per_kg: Optional[float] = Field(default=None, gt=0, le=100_000)
    retail_price_reference_id: Optional[int] = Field(default=None, gt=0)
    wastage_pct: Optional[float] = Field(default=None, ge=0, lt=100)
    packaging_type: Optional[str] = Field(default=None, max_length=120)
    packaging_cost_per_kg: Optional[float] = Field(default=None, ge=0, le=100_000)
    transport_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    marketing_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    labour_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    other_cost_total: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    commission_pct: Optional[float] = Field(default=None, ge=0, lt=100)

    @field_validator("channel")
    @classmethod
    def validate_channel(cls, value: Optional[str]) -> Optional[str]:
        return _check_channel(value)


class EstimateOut(BaseModel):
    listing_id: int
    listing_code: str
    crop_id: str
    channel: str
    channel_label: str

    quantity_kg: float
    wastage_pct: float
    sellable_quantity_kg: float

    retail_price_per_kg: float
    price_source_label: str
    price_provenance: str
    reference_id: Optional[int] = None
    reference_source_name: Optional[str] = None
    reference_observed_on: Optional[str] = None

    gross_revenue: float
    packaging_cost: float
    commission_amount: float
    fixed_costs: float
    total_expenses: float
    net_return: float
    net_per_kg: float
    break_even_price_per_kg: float

    assumptions: List[str]
    provenance: str = "ESTIMATE"
    disclaimer: str


class CatalogueEntry(BaseModel):
    listing_id: int
    listing_code: str
    crop_id: str
    crop_name: Optional[str] = None
    variety: Optional[str] = None
    grade: Optional[str] = None
    freshness_score: Optional[float] = None
    freshness_label: Optional[str] = None
    quantity_kg: float
    asking_price_per_kg: Optional[float] = None
    state: Optional[str] = None
    district: Optional[str] = None
    harvest_date: Optional[str] = None
    status: str
    references: List[RetailReferenceOut] = []
    plan: Optional[SellingPlanOut] = None
    note: Optional[str] = None


class CatalogueResponse(BaseModel):
    total: int
    page: int = 1
    page_size: int = 20
    items: List[CatalogueEntry]
    note: Optional[str] = None


# --------------------------------------------------------------------------- #
# Phase D: B2B vs B2C comparison
# --------------------------------------------------------------------------- #
class B2BComparisonInput(BaseModel):
    """Bulk/institutional route. The price must be the farmer's own figure.

    ``extra="forbid"`` is deliberate: a retail reference must never be smuggled in as a B2B
    price.
    """

    model_config = ConfigDict(extra="forbid")

    price_per_kg: float = Field(gt=0, le=100000)
    wastage_pct: float = Field(default=0, ge=0, lt=100)
    packaging_cost_per_kg: float = Field(default=0, ge=0, le=100000)
    transport_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    marketing_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    labour_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    other_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    commission_pct: float = Field(default=0, ge=0, lt=100)


class B2CComparisonInput(BaseModel):
    """Direct-to-consumer route. Exactly one price source: a cited reference or own input."""

    model_config = ConfigDict(extra="forbid")

    price_per_kg: Optional[float] = Field(default=None, gt=0, le=100000)
    retail_price_reference_id: Optional[int] = Field(default=None, gt=0)
    wastage_pct: float = Field(default=0, ge=0, lt=100)
    packaging_cost_per_kg: float = Field(default=0, ge=0, le=100000)
    transport_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    marketing_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    labour_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    other_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    commission_pct: float = Field(default=0, ge=0, lt=100)


class ComparisonRequest(BaseModel):
    """Inputs for one B2B-versus-B2C comparison.

    ``listing_id`` is optional. When supplied it must belong to the caller and supplies the crop,
    quantity, grade and location defaults; explicit fields override them.
    """

    listing_id: Optional[int] = Field(default=None, gt=0)
    crop_id: Optional[str] = Field(default=None, min_length=1, max_length=64)
    quantity_kg: Optional[float] = Field(default=None, gt=0, le=1_000_000)
    grade: Optional[str] = Field(default=None, max_length=12)
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    b2b: B2BComparisonInput
    b2c: B2CComparisonInput


class ComparisonSideOut(BaseModel):
    route: str
    route_label: str
    price_per_kg: float
    price_source_label: str
    price_provenance: str
    reference_id: Optional[int] = None
    reference_source_name: Optional[str] = None
    reference_observed_on: Optional[str] = None
    quantity_kg: float
    wastage_pct: float
    sellable_quantity_kg: float
    gross_revenue: float
    packaging_cost: float
    commission_amount: float
    fixed_costs: float
    total_expenses: float
    net_return: float
    net_per_kg: float
    cost_per_kg: float
    break_even_price_per_kg: float
    assumptions: List[str] = []


class ComparisonDifferenceOut(BaseModel):
    net_return_difference: float
    net_per_kg_difference: float
    higher_net_return: str
    higher_net_return_label: str
    note: str


class ComparisonOut(BaseModel):
    crop_id: str
    crop_name: Optional[str] = None
    grade: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    quantity_kg: float
    b2b: ComparisonSideOut
    b2c: ComparisonSideOut
    difference: ComparisonDifferenceOut
    assumptions: List[str]
    provenance: str = "ESTIMATE"
    disclaimer: str
