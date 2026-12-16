"""
Stage 6.6 — negotiation and procurement agreement request/response contracts.

Accepted proposals record negotiated terms. A confirmed agreement is a recorded
arrangement only: these contracts never contain payment, delivery, settlement or
legal-execution claims. Farmer phone/email are never projected.
"""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field

NEGOTIATION_DISCLAIMER = (
    "A negotiation records proposals and counterproposals between the farmer and "
    "the industry. Accepting a proposal does not create an agreement until one is "
    "created explicitly, and no payment or delivery is confirmed."
)

AGREEMENT_DISCLAIMER = (
    "A confirmed agreement is a recorded procurement arrangement only. It is not "
    "proof of payment, physical delivery, settlement, quality acceptance or legal "
    "execution."
)


class ProposalCreate(BaseModel):
    """One new proposal or counterproposal. Terms are immutable after creation."""

    quantity: float = Field(gt=0, le=1_000_000_000)
    unit: str = Field(default="kg", min_length=1, max_length=16)
    price_per_unit: float = Field(gt=0, le=100_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    collection_or_delivery_date: Optional[date] = None
    location: Optional[str] = Field(default=None, max_length=255)
    terms: Optional[str] = Field(default=None, max_length=2000)
    parent_proposal_id: Optional[int] = Field(default=None, ge=1)


class NegotiationCreate(BaseModel):
    """Start a negotiation from one accepted enquiry."""

    enquiry_id: int = Field(ge=1)
    message: Optional[str] = Field(default=None, max_length=2000)
    expires_at: Optional[str] = Field(default=None, max_length=40)
    initial_proposal: Optional[ProposalCreate] = None


class NegotiationActionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=2000)
    message: Optional[str] = Field(default=None, max_length=2000)
    expected_version: Optional[int] = Field(default=None, ge=1)


class ProposalActionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=2000)
    message: Optional[str] = Field(default=None, max_length=2000)
    expected_version: Optional[int] = Field(default=None, ge=1)


class AgreementCreate(BaseModel):
    negotiation_id: int = Field(ge=1)
    note: Optional[str] = Field(default=None, max_length=2000)
    expected_version: Optional[int] = Field(default=None, ge=1)


class AgreementStatusUpdate(BaseModel):
    status: str = Field(min_length=1, max_length=24)
    reason: Optional[str] = Field(default=None, max_length=2000)
    message: Optional[str] = Field(default=None, max_length=2000)
    expected_version: Optional[int] = Field(default=None, ge=1)


class ProposalOut(BaseModel):
    id: int
    proposal_code: str
    negotiation_id: int
    parent_proposal_id: Optional[int] = None
    actor_user_id: Optional[int] = None
    actor_role: str
    quantity: float
    unit: str
    quantity_kg: float
    price_per_unit: float
    price_per_kg: float
    currency: str
    total_value: float
    collection_or_delivery_date: Optional[str] = None
    location: Optional[str] = None
    terms: Optional[str] = None
    status: str
    status_changed_at: Optional[str] = None
    created_at: str


class NegotiationOut(BaseModel):
    id: int
    negotiation_code: str
    status: str
    is_terminal: bool = False
    awaiting_party: Optional[str] = None
    version: int = 1

    enquiry_id: int
    enquiry_code: Optional[str] = None
    farmer_id: int
    farmer_name: Optional[str] = None
    farmer_code: Optional[str] = None
    listing_id: int
    listing_code: str
    listing_title: Optional[str] = None
    industry_id: int
    industry_name: Optional[str] = None
    buyer_id: int
    buyer_organization: Optional[str] = None
    requirement_id: int
    requirement_title: Optional[str] = None
    crop_id: str

    initiation_note: Optional[str] = None
    expires_at: Optional[str] = None
    agreed_at: Optional[str] = None
    rejected_at: Optional[str] = None
    expired_at: Optional[str] = None
    cancelled_at: Optional[str] = None
    cancelled_by_role: Optional[str] = None
    cancellation_reason: Optional[str] = None
    proposal_count: int = 0
    proposals: List[ProposalOut] = []
    latest_proposal: Optional[ProposalOut] = None
    agreement_id: Optional[int] = None
    agreement_code: Optional[str] = None

    created_at: str
    updated_at: str
    disclaimer: str = NEGOTIATION_DISCLAIMER


class NegotiationEventOut(BaseModel):
    id: int
    negotiation_id: int
    proposal_id: Optional[int] = None
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    message: Optional[str] = None
    created_at: str


class NegotiationListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[NegotiationOut] = []
    status_counts: dict[str, int] = {}


class NegotiationHistoryResponse(BaseModel):
    negotiation_id: int
    total: int
    items: List[NegotiationEventOut] = []


class AgreementOut(BaseModel):
    id: int
    agreement_code: str
    status: str
    is_terminal: bool = False
    version: int = 1

    negotiation_id: int
    negotiation_code: Optional[str] = None
    accepted_proposal_id: int
    proposal_code: Optional[str] = None
    enquiry_id: int
    enquiry_code: Optional[str] = None
    farmer_id: int
    farmer_name: Optional[str] = None
    farmer_code: Optional[str] = None
    listing_id: int
    listing_code: str
    industry_id: int
    industry_name: Optional[str] = None
    buyer_id: int
    buyer_organization: Optional[str] = None
    requirement_id: int
    crop_id: str

    quantity: float
    unit: str
    quantity_kg: float
    price_per_unit: float
    price_per_kg: float
    currency: str
    total_value: float
    collection_or_delivery_date: Optional[str] = None
    location: Optional[str] = None
    terms: Optional[str] = None

    confirmed_at: Optional[str] = None
    in_progress_at: Optional[str] = None
    completed_at: Optional[str] = None
    cancelled_at: Optional[str] = None
    disputed_at: Optional[str] = None
    cancelled_by_role: Optional[str] = None
    cancellation_reason: Optional[str] = None
    dispute_reason: Optional[str] = None
    created_at: str
    updated_at: str
    disclaimer: str = AGREEMENT_DISCLAIMER


class AgreementEventOut(BaseModel):
    id: int
    agreement_id: int
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    message: Optional[str] = None
    created_at: str


class AgreementListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[AgreementOut] = []
    status_counts: dict[str, int] = {}


class AgreementHistoryResponse(BaseModel):
    agreement_id: int
    total: int
    items: List[AgreementEventOut] = []
