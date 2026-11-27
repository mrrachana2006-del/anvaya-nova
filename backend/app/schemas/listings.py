"""Listing schemas."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ListingCreate(BaseModel):
    crop_id: str
    variety: Optional[str] = None
    quantity: float = Field(gt=0)
    unit: str = "kg"
    grade: Optional[str] = None  # A/B/C or None (not graded)
    freshness: Optional[str] = None  # Fresh/Moderate/Poor or None
    harvest_date: Optional[date] = None
    expected_price: Optional[float] = Field(default=None, ge=0)
    description: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    status: Optional[str] = "active"


class ListingUpdate(BaseModel):
    variety: Optional[str] = None
    quantity: Optional[float] = Field(default=None, gt=0)
    unit: Optional[str] = None
    grade: Optional[str] = None
    freshness: Optional[str] = None
    harvest_date: Optional[date] = None
    expected_price: Optional[float] = Field(default=None, ge=0)
    description: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None


class ListingOut(BaseModel):
    id: int
    listing_code: str
    farmer_id: int
    crop_id: str
    variety: Optional[str] = None
    quantity_kg: float
    quantity: Optional[float] = None
    unit: str = "kg"
    grade: Optional[str] = None
    freshness_score: Optional[float] = None
    freshness_label: Optional[str] = None
    harvest_date: Optional[date] = None
    state: Optional[str] = None
    district: Optional[str] = None
    asking_price_per_kg: Optional[float] = None
    status: str
    notes: Optional[str] = None
    quality_analysis_id: Optional[int] = None
    created_at: str
    updated_at: str


class ListingListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[ListingOut]