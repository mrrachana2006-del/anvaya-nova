"""Offer negotiation routes (Phase 3.2.2.2)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.offers import (
    OfferCounter,
    OfferCreate,
    OfferDecline,
    OfferHistoryResponse,
    OfferListResponse,
    OfferOut,
)
from backend.app.services.offers_service import (
    OfferInvalidError,
    OfferNotFoundError,
    OfferService,
)

router = APIRouter(prefix="/procurement", tags=["Procurement Offers"])


def _not_found(message: str = "Offer not found.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "not_found", "message": message},
    )


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": "invalid_offer", "message": message},
    )


def _audit_offer(
    db: DbSession,
    *,
    action: str,
    user,
    offer,
    http_request: Optional[Request],
    extra: Optional[dict] = None,
) -> None:
    request = offer.request
    metadata = {
        "offer_code": offer.offer_code,
        "request_id": offer.request_id,
        "listing_id": request.listing_id if request is not None else None,
        "price_per_kg": float(offer.offered_price_per_kg or 0),
        "quantity_kg": float(offer.quantity_kg or 0),
        "parent_offer_id": offer.parent_offer_id,
    }
    if extra:
        metadata.update(extra)
    record_audit(
        db,
        action=action,
        user=user,
        entity_type="buyer_offer",
        entity_id=offer.id,
        request=http_request,
        metadata=metadata,
    )


def _is_counteroffer(offer) -> bool:
    return offer.parent_offer_id is not None or (offer.actor_role or "buyer") != "buyer"


# --------------------------------------------------------------------- buyer --


@router.post(
    "/requests/{request_id}/offers",
    response_model=OfferOut,
    status_code=status.HTTP_201_CREATED,
)
def create_offer(
    request_id: int,
    payload: OfferCreate,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request = None,
) -> OfferOut:
    """An approved buyer submits an initial offer against their procurement request."""
    try:
        offer = OfferService.create_offer(db=db, user=user, request_id=request_id, payload=payload)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_offer(db, action="offer_created", user=user, offer=offer, http_request=request)
    db.commit()
    return OfferService.to_out(db, offer)


@router.get("/offers/mine", response_model=OfferListResponse)
def list_my_offers(
    db: DbSession,
    user: ApprovedBuyerUser,
    pagination: Pagination,
    status: Optional[str] = None,
    request_id: Optional[int] = Query(default=None, ge=1),
) -> OfferListResponse:
    total, items = OfferService.list_mine(
        db, user.id, pagination.page, pagination.page_size, status=status, request_id=request_id
    )
    return OfferService.to_list_response(db, total, pagination.page, pagination.page_size, items)


@router.get("/offers/mine/{offer_id}", response_model=OfferOut)
def get_my_offer(offer_id: int, db: DbSession, user: ApprovedBuyerUser) -> OfferOut:
    try:
        offer = OfferService.get_mine(db, user.id, offer_id)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return OfferService.to_out(db, offer)


@router.post("/offers/mine/{offer_id}/withdraw", response_model=OfferOut)
def withdraw_offer(
    offer_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request = None
) -> OfferOut:
    try:
        offer = OfferService.withdraw(db, user.id, offer_id)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_offer(db, action="offer_withdrawn", user=user, offer=offer, http_request=request)
    db.commit()
    return OfferService.to_out(db, offer)


@router.post("/offers/mine/{offer_id}/accept", response_model=OfferOut)
def accept_farmer_counter(
    offer_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request = None
) -> OfferOut:
    """Buyer accepts the farmer's pending counteroffer."""
    try:
        offer = OfferService.accept(db, user.id, offer_id, "buyer")
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    action = "counteroffer_accepted" if _is_counteroffer(offer) else "offer_accepted"
    _audit_offer(db, action=action, user=user, offer=offer, http_request=request)
    db.commit()
    return OfferService.to_out(db, offer)


@router.post("/offers/mine/{offer_id}/decline", response_model=OfferOut)
def decline_farmer_counter(
    offer_id: int,
    db: DbSession,
    user: ApprovedBuyerUser,
    payload: Optional[OfferDecline] = None,
    request: Request = None,
) -> OfferOut:
    reason = payload.reason if payload is not None else None
    try:
        offer = OfferService.decline(db, user.id, offer_id, "buyer", reason)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    action = "counteroffer_declined" if _is_counteroffer(offer) else "offer_declined"
    _audit_offer(
        db, action=action, user=user, offer=offer, http_request=request,
        extra={"reason": reason},
    )
    db.commit()
    return OfferService.to_out(db, offer)


@router.post("/offers/mine/{offer_id}/counter", response_model=OfferOut)
def counter_farmer_offer(
    offer_id: int,
    payload: OfferCounter,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request = None,
) -> OfferOut:
    try:
        offer = OfferService.counter(db, user.id, offer_id, "buyer", payload)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_offer(
        db, action="offer_countered", user=user, offer=offer, http_request=request,
        extra={"countered_from": offer.parent_offer_id},
    )
    db.commit()
    return OfferService.to_out(db, offer)


@router.get("/offers/mine/{offer_id}/history", response_model=OfferHistoryResponse)
def my_offer_history(offer_id: int, db: DbSession, user: ApprovedBuyerUser) -> OfferHistoryResponse:
    try:
        return OfferService.history(db, user.id, offer_id, "buyer")
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc


# -------------------------------------------------------------------- farmer --


@router.get("/offers/incoming", response_model=OfferListResponse)
def list_incoming_offers(
    db: DbSession,
    user: FarmerUser,
    pagination: Pagination,
    status: Optional[str] = None,
    request_id: Optional[int] = Query(default=None, ge=1),
) -> OfferListResponse:
    total, items = OfferService.list_incoming(
        db, user.id, pagination.page, pagination.page_size, status=status, request_id=request_id
    )
    return OfferService.to_list_response(db, total, pagination.page, pagination.page_size, items)


@router.get("/offers/incoming/{offer_id}", response_model=OfferOut)
def get_incoming_offer(offer_id: int, db: DbSession, user: FarmerUser) -> OfferOut:
    try:
        offer = OfferService.get_incoming(db, user.id, offer_id)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return OfferService.to_out(db, offer)


@router.post("/offers/incoming/{offer_id}/accept", response_model=OfferOut)
def accept_buyer_offer(
    offer_id: int, db: DbSession, user: FarmerUser, request: Request = None
) -> OfferOut:
    """Farmer accepts the buyer's pending offer (not a binding purchase order)."""
    try:
        offer = OfferService.accept(db, user.id, offer_id, "farmer")
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    action = "counteroffer_accepted" if _is_counteroffer(offer) else "offer_accepted"
    _audit_offer(db, action=action, user=user, offer=offer, http_request=request)
    db.commit()
    return OfferService.to_out(db, offer)


@router.post("/offers/incoming/{offer_id}/decline", response_model=OfferOut)
def decline_buyer_offer(
    offer_id: int,
    db: DbSession,
    user: FarmerUser,
    payload: Optional[OfferDecline] = None,
    request: Request = None,
) -> OfferOut:
    reason = payload.reason if payload is not None else None
    try:
        offer = OfferService.decline(db, user.id, offer_id, "farmer", reason)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    action = "counteroffer_declined" if _is_counteroffer(offer) else "offer_declined"
    _audit_offer(
        db, action=action, user=user, offer=offer, http_request=request,
        extra={"reason": reason},
    )
    db.commit()
    return OfferService.to_out(db, offer)


@router.post("/offers/incoming/{offer_id}/counter", response_model=OfferOut)
def counter_buyer_offer(
    offer_id: int,
    payload: OfferCounter,
    db: DbSession,
    user: FarmerUser,
    request: Request = None,
) -> OfferOut:
    try:
        offer = OfferService.counter(db, user.id, offer_id, "farmer", payload)
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except OfferInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_offer(
        db, action="offer_countered", user=user, offer=offer, http_request=request,
        extra={"countered_from": offer.parent_offer_id},
    )
    db.commit()
    return OfferService.to_out(db, offer)


@router.get("/offers/incoming/{offer_id}/history", response_model=OfferHistoryResponse)
def incoming_offer_history(
    offer_id: int, db: DbSession, user: FarmerUser
) -> OfferHistoryResponse:
    try:
        return OfferService.history(db, user.id, offer_id, "farmer")
    except OfferNotFoundError as exc:
        raise _not_found(str(exc)) from exc
