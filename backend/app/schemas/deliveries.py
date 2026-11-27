"""Delivery schemas (Phase 3.2.2.4)."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field


class DeliveryCreate(BaseModel):
    """A farmer creates a delivery against a contract that is already CONFIRMED."""

    contract_id: int = Field(ge=1, description="Confirmed contract the delivery belongs to.")
    quantity_kg: Optional[float] = Field(default=None, gt=0, description="Scheduled quantity; defaults to the contract quantity.")
    scheduled_date: Optional[date] = None
    expected_arrival_date: Optional[date] = None
    transport_reference: Optional[str] = Field(default=None, max_length=64)
    vehicle_number: Optional[str] = Field(default=None, max_length=32)
    driver_name: Optional[str] = Field(default=None, max_length=120)
    farmer_notes: Optional[str] = Field(default=None, max_length=2000)


class DeliverySchedule(BaseModel):
    """Schedule / dispatch-planning updates while the delivery is still schedulable."""

    scheduled_date: Optional[date] = None
    expected_arrival_date: Optional[date] = None
    transport_reference: Optional[str] = Field(default=None, max_length=64)
    vehicle_number: Optional[str] = Field(default=None, max_length=32)
    driver_name: Optional[str] = Field(default=None, max_length=120)
    quantity_kg: Optional[float] = Field(default=None, gt=0)


class DeliveryDispatch(BaseModel):
    """Dispatch details recorded when the delivery leaves for the buyer."""

    vehicle_number: Optional[str] = Field(default=None, max_length=32)
    driver_name: Optional[str] = Field(default=None, max_length=120)
    transport_reference: Optional[str] = Field(default=None, max_length=64)
    dispatch_evidence_path: Optional[str] = Field(default=None, max_length=255)
    farmer_notes: Optional[str] = Field(default=None, max_length=2000)


class DeliveryCancel(BaseModel):
    """Cancellation requires an attributable reason."""

    reason: str = Field(min_length=1, max_length=500)


class DeliveryAcknowledge(BaseModel):
    """Buyer receipt acknowledgement against a dispatched delivery."""

    received_kg: float = Field(ge=0, description="Quantity the buyer actually received.")
    rejected_kg: float = Field(default=0, ge=0, description="Quantity the buyer rejected.")
    buyer_notes: Optional[str] = Field(default=None, max_length=2000)
    receipt_evidence_path: Optional[str] = Field(default=None, max_length=255)
    verified_grade: Optional[str] = None


class DeliveryOut(BaseModel):
    id: int
    delivery_code: Optional[str] = None
    contract_id: int
    contract_code: Optional[str] = None
    status: str
    quantity_kg: Optional[float] = None
    unit: Optional[str] = None
    crop_id: Optional[str] = None
    crop_name: Optional[str] = None
    variety: Optional[str] = None
    agreed_grade: Optional[str] = None
    agreed_price_per_kg: Optional[float] = None
    gross_amount: Optional[float] = None
    delivery_location: Optional[str] = None
    scheduled_date: Optional[str] = None
    expected_arrival_date: Optional[str] = None
    dispatched_at: Optional[str] = None
    received_at: Optional[str] = None
    vehicle_number: Optional[str] = None
    driver_name: Optional[str] = None
    transport_reference: Optional[str] = None
    net_received_kg: Optional[float] = None
    buyer_notes: Optional[str] = None
    farmer_notes: Optional[str] = None
    dispatch_evidence_path: Optional[str] = None
    loading_evidence_path: Optional[str] = None
    receipt_evidence_path: Optional[str] = None
    created_at: str
    updated_at: str


class DeliveryHistoryEntry(BaseModel):
    delivery_id: int
    action: str
    status: Optional[str] = None
    previous_status: Optional[str] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    created_at: str


class DeliveryListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[DeliveryOut]
