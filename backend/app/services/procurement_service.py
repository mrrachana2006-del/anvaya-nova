"""Procurement request service (Phase 3.2.2.1).

A procurement request is an expression of buying interest only. Submitting one never marks a
listing sold, never reduces available quantity and never creates a contract or transaction.
"""
from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.core.audit import record_audit
from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.commerce import ProcurementRequest
from backend.app.database.domain.enums import ProcurementStatus, QualityGrade
from backend.app.database.domain.identity import BuyerProfile, FarmerProfile
from backend.app.schemas.procurement import ProcurementRequestCreate, ProcurementRequestOut, ProcurementRequestListResponse


class ProcurementNotFoundError(LookupError):
    """Requested resource does not exist or is not visible to the caller."""


class ProcurementInvalidError(ValueError):
    """Business validation failed for a procurement request."""


def _code() -> str:
    return f"PR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _buyer_profile(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


def _grade_value(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = value.strip().upper()
    if v in ("A", "B", "C"):
        return v
    if v in ("NOT_GRADED", "NONE", "UNGRADED"):
        return None
    try:
        return QualityGrade(v).value
    except ValueError:
        return None


def _status_value(value: Optional[str]) -> Optional[ProcurementStatus]:
    if not value:
        return None
    try:
        return ProcurementStatus(value.strip().lower())
    except ValueError:
        return None


class ProcurementService:
    # ------------------------------------------------------------------ buyer --

    @staticmethod
    def create_request(db: Session, user, payload: ProcurementRequestCreate) -> ProcurementRequest:
        """An approved buyer expresses interest on an available farmer listing."""
        buyer_profile = _buyer_profile(db, user.id)
        if buyer_profile is None:
            raise ProcurementInvalidError("Buyer profile not found.")

        listing = db.query(ProduceListing).filter(ProduceListing.id == payload.listing_id).first()
        if listing is None:
            raise ProcurementNotFoundError("Listing not found.")
        listing_status = getattr(listing.status, "value", listing.status)
        if listing_status not in ("published", "active", "partially_available"):
            raise ProcurementInvalidError("This listing is not open for procurement right now.")
        if listing.quantity_kg is None or float(listing.quantity_kg) <= 0:
            raise ProcurementInvalidError("This listing has no available quantity.")
        if float(payload.quantity_kg) > float(listing.quantity_kg):
            raise ProcurementInvalidError("Requested quantity exceeds the available listing quantity.")
        if listing.farmer_id is not None:
            owner = db.query(FarmerProfile).filter(FarmerProfile.id == listing.farmer_id).first()
            if owner is not None and owner.user_id == user.id:
                raise ProcurementInvalidError("You cannot submit a procurement request for your own listing.")
        if payload.delivery_date < date.today():
            raise ProcurementInvalidError("Delivery date cannot be in the past.")

        request = ProcurementRequest(
            request_code=_code(),
            farmer_id=listing.farmer_id,
            buyer_id=buyer_profile.id,
            listing_id=listing.id,
            crop_id=listing.crop_id,
            quantity_kg=float(payload.quantity_kg),
            required_grade=_grade_value(payload.required_grade),
            target_price_per_kg=payload.target_price_per_kg,
            delivery_location=payload.delivery_location,
            delivery_date=payload.delivery_date,
            notes=payload.notes,
            status=ProcurementStatus.PENDING,
        )
        db.add(request)
        db.commit()
        db.refresh(request)
        return request

    @staticmethod
    def list_mine(db: Session, user_id: int, page: int = 1, page_size: int = 20, status: Optional[str] = None) -> Tuple[int, List[ProcurementRequest]]:
        buyer = _buyer_profile(db, user_id)
        if buyer is None:
            return 0, []
        q = db.query(ProcurementRequest).filter(ProcurementRequest.buyer_id == buyer.id)
        value = _status_value(status)
        if value is not None:
            q = q.filter(ProcurementRequest.status == value)
        total = q.count()
        items = (
            q.order_by(ProcurementRequest.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, request_id: int) -> Optional[ProcurementRequest]:
        buyer = _buyer_profile(db, user_id)
        if buyer is None:
            return None
        return (
            db.query(ProcurementRequest)
            .filter(ProcurementRequest.id == request_id, ProcurementRequest.buyer_id == buyer.id)
            .first()
        )

    @staticmethod
    def withdraw(db: Session, user_id: int, request_id: int) -> Optional[ProcurementRequest]:
        buyer = _buyer_profile(db, user_id)
        if buyer is None:
            return None
        request = (
            db.query(ProcurementRequest)
            .filter(ProcurementRequest.id == request_id, ProcurementRequest.buyer_id == buyer.id)
            .first()
        )
        if request is None:
            return None
        if request.status != ProcurementStatus.PENDING:
            raise ProcurementInvalidError("Only pending procurement requests can be withdrawn.")
        request.status = ProcurementStatus.WITHDRAWN
        db.commit()
        db.refresh(request)
        return request

    # ----------------------------------------------------------------- farmer --

    @staticmethod
    def list_incoming(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        listing_id: Optional[int] = None,
    ) -> Tuple[int, List[ProcurementRequest]]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return 0, []
        q = db.query(ProcurementRequest).filter(ProcurementRequest.farmer_id == farmer.id)
        value = _status_value(status)
        if value is not None:
            q = q.filter(ProcurementRequest.status == value)
        if listing_id is not None:
            q = q.filter(ProcurementRequest.listing_id == listing_id)
        total = q.count()
        items = (
            q.order_by(ProcurementRequest.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_incoming(db: Session, user_id: int, request_id: int) -> Optional[ProcurementRequest]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return None
        return (
            db.query(ProcurementRequest)
            .filter(ProcurementRequest.id == request_id, ProcurementRequest.farmer_id == farmer.id)
            .first()
        )

    @staticmethod
    def decline(db: Session, user_id: int, request_id: int, reason: Optional[str]) -> Optional[ProcurementRequest]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return None
        request = (
            db.query(ProcurementRequest)
            .filter(ProcurementRequest.id == request_id, ProcurementRequest.farmer_id == farmer.id)
            .first()
        )
        if request is None:
            return None
        if request.status != ProcurementStatus.PENDING:
            raise ProcurementInvalidError("Only pending procurement requests can be declined.")
        request.status = ProcurementStatus.DECLINED
        request.decline_reason = reason
        db.commit()
        db.refresh(request)
        return request

    # ----------------------------------------------------------------- output --

    @staticmethod
    def to_out(db: Session, request: ProcurementRequest) -> ProcurementRequestOut:
        buyer_organization: Optional[str] = None
        if request.buyer_id is not None:
            buyer = db.query(BuyerProfile).filter(BuyerProfile.id == request.buyer_id).first()
            if buyer is not None:
                buyer_organization = buyer.organization_name
        return ProcurementRequestOut(
            id=request.id,
            request_code=request.request_code,
            farmer_id=request.farmer_id,
            listing_id=request.listing_id,
            crop_id=request.crop_id,
            quantity_kg=float(request.quantity_kg or 0),
            required_grade=_grade_value(request.required_grade.value if request.required_grade is not None else None),
            target_price_per_kg=float(request.target_price_per_kg) if request.target_price_per_kg is not None else None,
            delivery_location=request.delivery_location,
            delivery_date=request.delivery_date,
            status=request.status.value if request.status is not None and hasattr(request.status, "value") else str(request.status or ""),
            decline_reason=request.decline_reason,
            buyer_organization=buyer_organization,
            created_at=request.created_at.isoformat() if request.created_at else "",
            updated_at=request.updated_at.isoformat() if request.updated_at else "",
        )
