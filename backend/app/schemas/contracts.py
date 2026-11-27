"""Contract schemas (Phase 3.2.2.3)."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class ContractGenerate(BaseModel):
    """Optional non-commercial note recorded alongside the frozen agreement."""

    note: Optional[str] = Field(default=None, max_length=2000)


class ContractCancel(BaseModel):
    """Cancellation always requires an attributable reason."""

    reason: str = Field(min_length=1, max_length=500)


class ContractOut(BaseModel):
    id: int
    contract_code: str
    request_id: Optional[int] = None
    request_code: Optional[str] = None
    offer_id: Optional[int] = None
    offer_code: Optional[str] = None
    buyer_id: int
    buyer_organization: Optional[str] = None
    farmer_id: int
    farmer_name: Optional[str] = None
    crop_id: str
    crop_name: Optional[str] = None
    variety: Optional[str] = None
    grade: Optional[str] = None
    freshness_label: Optional[str] = None
    freshness_score: Optional[float] = None
    quantity_kg: float
    unit: Optional[str] = None
    agreed_price_per_kg: float
    gross_amount: float
    delivery_location: Optional[str] = None
    delivery_window: Optional[str] = None
    delivery_date: Optional[str] = None
    terms: Optional[str] = None
    notes: Optional[str] = None
    status: str
    buyer_confirmed: bool = False
    farmer_confirmed: bool = False
    buyer_confirmed_at: Optional[str] = None
    farmer_confirmed_at: Optional[str] = None
    cancelled_at: Optional[str] = None
    cancelled_by_role: Optional[str] = None
    cancellation_reason: Optional[str] = None
    signed_at: Optional[str] = None
    created_at: str
    updated_at: str


class ContractListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ContractOut]
