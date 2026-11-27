"""Offer and negotiation schemas (Phase 3.2.2.2)."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class OfferCreate(BaseModel):
    """Initial buyer offer against a pending procurement request."""

    offered_price_per_kg: float = Field(gt=0, description="Buyer's offered price per kg.")
    quantity_kg: float = Field(gt=0, description="Offered quantity in kilograms.")
    delivery_terms: Optional[str] = Field(default=None, max_length=255)
    pickup_arranged: bool = False
    message: Optional[str] = Field(default=None, max_length=2000)


class OfferCounter(BaseModel):
    """A counteroffer from either participant. Quantity defaults to the parent offer."""

    offered_price_per_kg: float = Field(gt=0)
    quantity_kg: Optional[float] = Field(default=None, gt=0)
    delivery_terms: Optional[str] = Field(default=None, max_length=255)
    message: Optional[str] = Field(default=None, max_length=2000)


class OfferDecline(BaseModel):
    """Optional reason attached to a decline response."""

    reason: Optional[str] = Field(default=None, max_length=500)


class OfferOut(BaseModel):
    id: int
    offer_code: str
    request_id: int
    request_code: str
    listing_id: Optional[int] = None
    crop_id: str
    request_quantity_kg: float
    offered_price_per_kg: float
    quantity_kg: float
    delivery_terms: Optional[str] = None
    pickup_arranged: bool = False
    message: Optional[str] = None
    response_note: Optional[str] = None
    parent_offer_id: Optional[int] = None
    actor_user_id: Optional[int] = None
    actor_role: str
    status: str
    buyer_organization: Optional[str] = None
    created_at: str
    updated_at: str


class OfferListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[OfferOut]


class OfferHistoryResponse(BaseModel):
    request_id: int
    offer_id: int
    items: List[OfferOut]
