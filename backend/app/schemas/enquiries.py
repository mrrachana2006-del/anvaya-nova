"""
Stage 6.5 — enquiry request/response contracts.

The output projections deliberately do not include farmer phone numbers or
e-mail addresses. Industry users receive the minimum identity needed to act on
the enquiry (farmer display name and farmer code); farmers receive the public
industry identity and requirement detail already visible through matching.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

# Accepted enquiries are an expression of interest, not a purchase.
ENQUIRY_DISCLAIMER = (
    "An accepted enquiry records buyer interest only. It is not a purchase, "
    "procurement agreement, contract, committed quantity, payment or delivery."
)


class EnquiryCreate(BaseModel):
    """Farmer request: enquiry about one valid matching opportunity."""

    listing_code: str = Field(min_length=1, max_length=48)
    requirement_id: int = Field(ge=1)
    message: Optional[str] = Field(default=None, max_length=2000)


class EnquiryActionRequest(BaseModel):
    """Shared payload for lifecycle actions.

    ``reason`` is mandatory when rejecting or requesting information.
    ``message`` is mandatory for a plain response and for farmer information.
    ``expected_version`` enables optimistic concurrency.
    """

    reason: Optional[str] = Field(default=None, max_length=2000)
    message: Optional[str] = Field(default=None, max_length=2000)
    expected_version: Optional[int] = Field(default=None, ge=1)


class EnquiryListingSnapshot(BaseModel):
    listing_id: int
    listing_code: str
    title: Optional[str] = None
    crop_id: str
    variety: Optional[str] = None
    grade: Optional[str] = None
    quantity_kg: Optional[float] = None
    unit: str = "kg"
    available_from: Optional[str] = None
    available_until: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    collection_location: Optional[str] = None
    asking_price_per_kg: Optional[float] = None
    price_unit: str = "INR_per_kg"
    status: str


class EnquiryRequirementSnapshot(BaseModel):
    requirement_id: int
    industry_id: int
    title: Optional[str] = None
    crop_id: str
    variety: Optional[str] = None
    required_grades: str = "A,B"
    min_quantity_kg: float = 0
    max_quantity_kg: Optional[float] = None
    offered_price_per_kg: Optional[float] = None
    price_unit: str = "INR_per_kg"
    price_type: str = "indicative"
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    status: str


class EnquiryOut(BaseModel):
    id: int
    enquiry_code: str
    status: str
    is_terminal: bool = False
    awaits_farmer_response: bool = False
    message: Optional[str] = None
    last_response: Optional[str] = None
    last_farmer_message: Optional[str] = None
    version: int = 1

    farmer_id: int
    farmer_name: Optional[str] = None
    farmer_code: Optional[str] = None
    listing_id: int
    listing_code: str
    industry_id: int
    industry_name: Optional[str] = None
    industry_category: Optional[str] = None
    buyer_id: int
    requirement_id: int
    crop_id: str
    quantity_kg: Optional[float] = None

    listing: EnquiryListingSnapshot
    requirement: EnquiryRequirementSnapshot

    submitted_at: Optional[str] = None
    review_started_at: Optional[str] = None
    information_requested_at: Optional[str] = None
    accepted_at: Optional[str] = None
    rejected_at: Optional[str] = None
    withdrawn_at: Optional[str] = None
    created_at: str
    updated_at: str
    disclaimer: str = ENQUIRY_DISCLAIMER


class EnquiryEventOut(BaseModel):
    id: int
    enquiry_id: int
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    message: Optional[str] = None
    created_at: str


class EnquiryListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[EnquiryOut] = []
    status_counts: dict[str, int] = {}


class EnquiryHistoryResponse(BaseModel):
    enquiry_id: int
    total: int
    items: List[EnquiryEventOut] = []
