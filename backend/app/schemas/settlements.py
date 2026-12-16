"""Settlement schemas (Phase 3.2.2.5)."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field, model_validator


class SettlementCreate(BaseModel):
    """Initiate a settlement from a delivered (or partially received) delivery."""

    delivery_id: int = Field(ge=1)
    transport_charge: float = Field(default=0, ge=0)
    processing_charge: float = Field(default=0, ge=0)
    other_deductions: float = Field(default=0, ge=0)
    remarks: Optional[str] = Field(default=None, max_length=2000)


class SettlementUpdate(BaseModel):
    """Bookkeeping update before payment is recorded."""

    transport_charge: Optional[float] = Field(default=None, ge=0)
    processing_charge: Optional[float] = Field(default=None, ge=0)
    other_deductions: Optional[float] = Field(default=None, ge=0)
    remarks: Optional[str] = Field(default=None, max_length=2000)


class SettlementPaymentUpdate(BaseModel):
    """Buyer-recorded payment bookkeeping (no money movement).

    A payment may only be recorded as ``paid`` with a usable reference and date;
    an incomplete record is rejected before it can change settlement state.
    """

    payment_status: str = Field(pattern="^(pending|processing|paid|failed)$")
    payment_reference: Optional[str] = Field(default=None, max_length=96)
    payment_date: Optional[str] = None

    @model_validator(mode="after")
    def _validate_paid_record(self) -> "SettlementPaymentUpdate":
        from datetime import datetime

        if self.payment_status != "paid":
            return self
        if not self.payment_reference or not self.payment_reference.strip():
            raise ValueError("payment_reference is required when recording a payment as paid.")
        if not self.payment_date or not self.payment_date.strip():
            raise ValueError("payment_date is required when recording a payment as paid.")
        try:
            datetime.fromisoformat(self.payment_date.strip())
        except ValueError as exc:
            raise ValueError("payment_date must be a valid ISO date or datetime.") from exc
        return self


class TransactionOut(BaseModel):
    id: int
    transaction_code: str
    contract_id: int
    delivery_id: Optional[int] = None
    quantity_kg: float
    gross_amount: float
    transport_charge: float
    processing_charge: float
    other_deductions: float
    deductions_total: float
    net_payable: float
    status: str
    settled_at: Optional[str] = None
    created_at: str
    updated_at: str


class SettlementOut(BaseModel):
    id: int
    settlement_code: str
    transaction_id: int
    transaction_code: Optional[str] = None
    farmer_id: int
    buyer_id: int
    farmer_name: Optional[str] = None
    buyer_organization: Optional[str] = None
    quantity_received_kg: float
    grade_breakdown_json: Optional[str] = None
    agreed_price_per_kg: float
    gross_amount: float
    transport_charge: float
    processing_charge: float
    other_deductions: float
    deductions_total: float
    net_payable: float
    payment_status: str
    payment_reference: Optional[str] = None
    payment_date: Optional[str] = None
    payment_verified: bool = False
    verified_at: Optional[str] = None
    verified_by_user_id: Optional[int] = None
    settlement_date: Optional[str] = None
    remarks: Optional[str] = None
    contract_code: Optional[str] = None
    delivery_code: Optional[str] = None
    crop_name: Optional[str] = None
    created_at: str
    updated_at: str


class SettlementListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[SettlementOut]