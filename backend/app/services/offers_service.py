"""Offer negotiation service (Phase 3.2.2.2).

Offers are append-only negotiation turns. A counteroffer creates a new row linked to its parent;
earlier prices are never overwritten. Accepting an offer records commercial agreement only — no
stock is reserved and no contract or transaction is created.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.commerce import BuyerOffer, ProcurementRequest
from backend.app.database.domain.enums import OfferStatus, ProcurementStatus
from backend.app.database.domain.identity import BuyerProfile, FarmerProfile, Industry
from backend.app.schemas.offers import (
    OfferCounter,
    OfferCreate,
    OfferHistoryResponse,
    OfferListResponse,
    OfferOut,
)


class OfferNotFoundError(LookupError):
    """Offer does not exist or is not visible to the authenticated actor."""


class OfferInvalidError(ValueError):
    """Offer business validation or lifecycle transition failed."""


_OPEN_LISTING_STATUSES = ("published", "active", "partially_available")


def _code() -> str:
    return f"OF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _buyer(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _industry(db: Session, buyer_id: int) -> Optional[Industry]:
    return db.query(Industry).filter(Industry.buyer_id == buyer_id).order_by(Industry.id.asc()).first()


def _status_value(value: Optional[str]) -> Optional[OfferStatus]:
    if not value:
        return None
    try:
        return OfferStatus(value.strip().lower())
    except ValueError:
        return None


def _status_text(offer: BuyerOffer) -> str:
    return offer.status.value if hasattr(offer.status, "value") else str(offer.status or "")


def _listing_for_request(db: Session, request: ProcurementRequest) -> ProduceListing:
    if request.listing_id is None:
        raise OfferInvalidError("The linked listing is no longer available.")
    listing = db.query(ProduceListing).filter(ProduceListing.id == request.listing_id).first()
    if listing is None:
        raise OfferInvalidError("The linked listing is no longer available.")
    return listing


def _ensure_request_pending(request: ProcurementRequest) -> None:
    if request.status != ProcurementStatus.PENDING:
        raise OfferInvalidError("This procurement request is not open for offers.")


def _ensure_listing_available(listing: ProduceListing) -> None:
    if str(listing.status.value if hasattr(listing.status, "value") else listing.status) not in _OPEN_LISTING_STATUSES:
        raise OfferInvalidError("The linked listing is no longer available for negotiation.")
    if listing.quantity_kg is None or float(listing.quantity_kg) <= 0:
        raise OfferInvalidError("The linked listing has no available quantity.")


def _terms(
    request: ProcurementRequest,
    listing: ProduceListing,
    price: float,
    quantity: Optional[float],
) -> Tuple[float, float]:
    """Validate and normalise a price/quantity pair against request and listing limits."""
    try:
        price_value = round(float(price), 2)
        quantity_value = round(float(quantity if quantity is not None else request.quantity_kg), 2)
    except (TypeError, ValueError) as exc:
        raise OfferInvalidError("Price and quantity must be numeric.") from exc

    if price_value <= 0:
        raise OfferInvalidError("Offered price must be greater than zero.")
    if quantity_value <= 0:
        raise OfferInvalidError("Offered quantity must be greater than zero.")

    request_limit = float(request.quantity_kg or 0)
    listing_limit = float(listing.quantity_kg or 0)
    if quantity_value > request_limit + 1e-9:
        raise OfferInvalidError("Offered quantity exceeds the procurement request quantity.")
    if quantity_value > listing_limit + 1e-9:
        raise OfferInvalidError("Offered quantity exceeds the available listing quantity.")
    return price_value, quantity_value


def _request_for_buyer(db: Session, buyer_id: int, request_id: int) -> ProcurementRequest:
    request = (
        db.query(ProcurementRequest)
        .filter(ProcurementRequest.id == request_id, ProcurementRequest.buyer_id == buyer_id)
        .first()
    )
    if request is None:
        raise OfferNotFoundError("Procurement request not found.")
    return request


def _request_for_farmer(db: Session, farmer_id: int, request_id: int) -> ProcurementRequest:
    request = (
        db.query(ProcurementRequest)
        .filter(ProcurementRequest.id == request_id, ProcurementRequest.farmer_id == farmer_id)
        .first()
    )
    if request is None:
        raise OfferNotFoundError("Procurement request not found.")
    return request


def _scoped_offer(
    db: Session, user_id: int, offer_id: int, scope: str
) -> BuyerOffer:
    if scope == "buyer":
        buyer = _buyer(db, user_id)
        if buyer is None:
            raise OfferNotFoundError("Offer not found.")
        offer = (
            db.query(BuyerOffer)
            .join(ProcurementRequest, BuyerOffer.request_id == ProcurementRequest.id)
            .filter(BuyerOffer.id == offer_id, ProcurementRequest.buyer_id == buyer.id)
            .first()
        )
    else:
        farmer = _farmer(db, user_id)
        if farmer is None:
            raise OfferNotFoundError("Offer not found.")
        offer = (
            db.query(BuyerOffer)
            .join(ProcurementRequest, BuyerOffer.request_id == ProcurementRequest.id)
            .filter(BuyerOffer.id == offer_id, ProcurementRequest.farmer_id == farmer.id)
            .first()
        )
    if offer is None:
        raise OfferNotFoundError("Offer not found.")
    return offer


def _validate_response_context(
    db: Session, offer: BuyerOffer, responding_actor: str
) -> Tuple[ProcurementRequest, ProduceListing]:
    """Common checks for accept/decline/counter responses."""
    if _status_text(offer) != OfferStatus.PENDING.value and offer.status != OfferStatus.PENDING:
        raise OfferInvalidError("Only a pending offer can be answered.")
    if offer.actor_role != responding_actor:
        raise OfferInvalidError("This offer is not awaiting your response.")

    request = offer.request
    if request is None:
        raise OfferInvalidError("The linked procurement request is no longer available.")
    _ensure_request_pending(request)
    listing = _listing_for_request(db, request)
    _ensure_listing_available(listing)
    return request, listing


def _apply_status(db: Session, offer_id: int, new_status: OfferStatus, **values) -> int:
    """Compare-and-set a pending offer so concurrent responses cannot both win."""
    rows = (
        db.query(BuyerOffer)
        .filter(BuyerOffer.id == offer_id, BuyerOffer.status == OfferStatus.PENDING)
        .update({BuyerOffer.status: new_status, **values}, synchronize_session=False)
    )
    return int(rows or 0)


class OfferService:
    # ------------------------------------------------------------------ buyer --

    @staticmethod
    def create_offer(db: Session, user, request_id: int, payload: OfferCreate) -> BuyerOffer:
        buyer = _buyer(db, user.id)
        if buyer is None:
            raise OfferNotFoundError("Buyer profile not found.")
        request = _request_for_buyer(db, buyer.id, request_id)
        _ensure_request_pending(request)
        listing = _listing_for_request(db, request)
        _ensure_listing_available(listing)

        existing = (
            db.query(BuyerOffer)
            .filter(
                BuyerOffer.request_id == request.id,
                BuyerOffer.status.in_([OfferStatus.PENDING, OfferStatus.ACCEPTED]),
            )
            .first()
        )
        if existing is not None:
            if existing.status == OfferStatus.ACCEPTED:
                raise OfferInvalidError("An offer has already been accepted for this request.")
            raise OfferInvalidError("An active offer already exists for this request.")

        industry = _industry(db, buyer.id)
        if industry is None:
            raise OfferInvalidError("Buyer industry profile not found.")

        price, quantity = _terms(request, listing, payload.offered_price_per_kg, payload.quantity_kg)
        offer = BuyerOffer(
            offer_code=_code(),
            request_id=request.id,
            industry_id=industry.id,
            buyer_id=buyer.id,
            actor_user_id=user.id,
            actor_role="buyer",
            offered_price_per_kg=price,
            quantity_kg=quantity,
            delivery_terms=payload.delivery_terms,
            pickup_arranged=payload.pickup_arranged,
            message=payload.message,
            status=OfferStatus.PENDING,
        )
        db.add(offer)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise OfferInvalidError("An active offer already exists for this request.") from exc
        db.refresh(offer)
        return offer

    @staticmethod
    def list_mine(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        request_id: Optional[int] = None,
    ) -> Tuple[int, List[BuyerOffer]]:
        buyer = _buyer(db, user_id)
        if buyer is None:
            return 0, []
        q = (
            db.query(BuyerOffer)
            .join(ProcurementRequest, BuyerOffer.request_id == ProcurementRequest.id)
            .filter(ProcurementRequest.buyer_id == buyer.id)
        )
        value = _status_value(status)
        if value is not None:
            q = q.filter(BuyerOffer.status == value)
        if request_id is not None:
            q = q.filter(BuyerOffer.request_id == request_id)
        total = q.count()
        items = (
            q.order_by(BuyerOffer.created_at.desc(), BuyerOffer.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, offer_id: int) -> BuyerOffer:
        return _scoped_offer(db, user_id, offer_id, "buyer")

    @staticmethod
    def withdraw(db: Session, user_id: int, offer_id: int) -> BuyerOffer:
        offer = _scoped_offer(db, user_id, offer_id, "buyer")
        if offer.actor_role != "buyer":
            raise OfferInvalidError("Only your own offer can be withdrawn.")
        if offer.status != OfferStatus.PENDING:
            raise OfferInvalidError("Only a pending offer can be withdrawn.")
        if _apply_status(db, offer.id, OfferStatus.WITHDRAWN) != 1:
            db.rollback()
            raise OfferInvalidError("Only a pending offer can be withdrawn.")
        db.commit()
        db.refresh(offer)
        return offer

    # ----------------------------------------------------------------- farmer --

    @staticmethod
    def list_incoming(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        request_id: Optional[int] = None,
    ) -> Tuple[int, List[BuyerOffer]]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return 0, []
        q = (
            db.query(BuyerOffer)
            .join(ProcurementRequest, BuyerOffer.request_id == ProcurementRequest.id)
            .filter(ProcurementRequest.farmer_id == farmer.id)
        )
        value = _status_value(status)
        if value is not None:
            q = q.filter(BuyerOffer.status == value)
        if request_id is not None:
            q = q.filter(BuyerOffer.request_id == request_id)
        total = q.count()
        items = (
            q.order_by(BuyerOffer.created_at.desc(), BuyerOffer.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_incoming(db: Session, user_id: int, offer_id: int) -> BuyerOffer:
        return _scoped_offer(db, user_id, offer_id, "farmer")

    # ----------------------------------------------------------------- actions --

    @staticmethod
    def accept(db: Session, user_id: int, offer_id: int, scope: str) -> BuyerOffer:
        offer = _scoped_offer(db, user_id, offer_id, scope)
        _validate_response_context(db, offer, "buyer" if scope == "farmer" else "farmer")
        if _apply_status(db, offer.id, OfferStatus.ACCEPTED) != 1:
            db.rollback()
            raise OfferInvalidError("Only a pending offer can be accepted.")
        db.commit()
        db.refresh(offer)
        return offer

    @staticmethod
    def decline(db: Session, user_id: int, offer_id: int, scope: str, reason: Optional[str]) -> BuyerOffer:
        offer = _scoped_offer(db, user_id, offer_id, scope)
        _validate_response_context(db, offer, "buyer" if scope == "farmer" else "farmer")
        if _apply_status(db, offer.id, OfferStatus.DECLINED, response_note=reason) != 1:
            db.rollback()
            raise OfferInvalidError("Only a pending offer can be declined.")
        db.commit()
        db.refresh(offer)
        return offer

    @staticmethod
    def counter(
        db: Session,
        user_id: int,
        offer_id: int,
        scope: str,
        payload: OfferCounter,
    ) -> BuyerOffer:
        offer = _scoped_offer(db, user_id, offer_id, scope)
        target_actor = "buyer" if scope == "farmer" else "farmer"
        child_actor = "farmer" if scope == "farmer" else "buyer"
        request, listing = _validate_response_context(db, offer, target_actor)
        price, quantity = _terms(
            request,
            listing,
            payload.offered_price_per_kg,
            payload.quantity_kg if payload.quantity_kg is not None else float(offer.quantity_kg),
        )

        industry = _industry(db, request.buyer_id)
        if industry is None:
            raise OfferInvalidError("Buyer industry profile not found.")

        if _apply_status(db, offer.id, OfferStatus.COUNTERED) != 1:
            db.rollback()
            raise OfferInvalidError("Only a pending offer can be countered.")

        child = BuyerOffer(
            offer_code=_code(),
            request_id=request.id,
            industry_id=industry.id,
            buyer_id=request.buyer_id,
            actor_user_id=user_id,
            actor_role=child_actor,
            offered_price_per_kg=price,
            quantity_kg=quantity,
            delivery_terms=payload.delivery_terms or offer.delivery_terms,
            pickup_arranged=bool(offer.pickup_arranged),
            message=payload.message,
            parent_offer_id=offer.id,
            status=OfferStatus.PENDING,
        )
        db.add(child)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise OfferInvalidError("Another negotiation response already exists for this request.") from exc
        db.refresh(child)
        return child

    # ----------------------------------------------------------------- history --

    @staticmethod
    def history(db: Session, user_id: int, offer_id: int, scope: str) -> OfferHistoryResponse:
        offer = _scoped_offer(db, user_id, offer_id, scope)
        request_id = offer.request_id
        items = (
            db.query(BuyerOffer)
            .filter(BuyerOffer.request_id == request_id)
            .order_by(BuyerOffer.created_at.asc(), BuyerOffer.id.asc())
            .all()
        )
        return OfferHistoryResponse(
            request_id=request_id,
            offer_id=offer.id,
            items=[OfferService.to_out(db, item) for item in items],
        )

    # ------------------------------------------------------------------ output --

    @staticmethod
    def to_out(db: Session, offer: BuyerOffer) -> OfferOut:
        request = offer.request
        buyer_organization = None
        if request is not None and request.buyer_id is not None:
            buyer = db.query(BuyerProfile).filter(BuyerProfile.id == request.buyer_id).first()
            if buyer is not None:
                buyer_organization = buyer.organization_name
        return OfferOut(
            id=offer.id,
            offer_code=offer.offer_code,
            request_id=offer.request_id,
            request_code=request.request_code if request is not None else "",
            listing_id=request.listing_id if request is not None else None,
            crop_id=request.crop_id if request is not None else "",
            request_quantity_kg=float(request.quantity_kg or 0) if request is not None else 0.0,
            offered_price_per_kg=float(offer.offered_price_per_kg or 0),
            quantity_kg=float(offer.quantity_kg or 0),
            delivery_terms=offer.delivery_terms,
            pickup_arranged=bool(offer.pickup_arranged),
            message=offer.message,
            response_note=offer.response_note,
            parent_offer_id=offer.parent_offer_id,
            actor_user_id=offer.actor_user_id,
            actor_role=offer.actor_role or "buyer",
            status=_status_text(offer),
            buyer_organization=buyer_organization,
            created_at=offer.created_at.isoformat() if offer.created_at else "",
            updated_at=offer.updated_at.isoformat() if offer.updated_at else "",
        )

    @staticmethod
    def to_list_response(
        db: Session, total: int, page: int, page_size: int, items: List[BuyerOffer]
    ) -> OfferListResponse:
        return OfferListResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=[OfferService.to_out(db, item) for item in items],
        )


__all__ = [
    "OfferInvalidError",
    "OfferNotFoundError",
    "OfferService",
    "OfferStatus",
]
