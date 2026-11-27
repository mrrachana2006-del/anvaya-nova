"""Procurement request schemas."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field


class ProcurementRequestCreate(BaseModel):
    """A buyer expresses buying interest for an active farmer listing."""

    listing_id: int = Field(ge=1, description="ID of the farmer produce listing.")
    quantity_kg: float = Field(gt=0, description="Requested quantity in kilograms.")
    required_grade: Optional[str] = None  # A/B/C or not graded
    target_price_per_kg: Optional[float] = Field(default=None, ge=0)
    delivery_location: Optional[str] = None
    delivery_date: date = Field(description="Required delivery date.")
    notes: Optional[str] = None


class ProcurementRequestOut(BaseModel):
    id: int
    request_code: str
    farmer_id: int
    listing_id: int
    crop_id: str
    quantity_kg: float
    required_grade: Optional[str] = None
    target_price_per_kg: Optional[float] = None
    delivery_location: Optional[str] = None
    delivery_date: Optional[date] = None
    status: str
    decline_reason: Optional[str] = None
    buyer_organization: Optional[str] = None
    created_at: str
    updated_at: str


class ProcurementRequestListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ProcurementRequestOut]


class ProcurementRequestDecline(BaseModel):
    """Optional farmer decline reason for an incoming procurement request."""

    reason: Optional[str] = None
