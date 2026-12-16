"""Produce listing routes (Stage 6.3 farmer marketplace)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.listings import (
    ListingCreate,
    ListingHistoryResponse,
    ListingListResponse,
    ListingOut,
    ListingTransitionRequest,
    ListingUpdate,
    PublicListingListResponse,
    PublicListingOut,
)
from backend.app.services.listings_service import ListingConflictError, ListingsService

router = APIRouter(prefix="/listings", tags=["Produce Listings"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})


def _invalid(exc: ValueError, code: str = "invalid_listing") -> HTTPException:
    if isinstance(exc, ListingConflictError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "listing_conflict", "message": str(exc)},
        )
    return HTTPException(status_code=400, detail={"code": code, "message": str(exc)})


# --------------------------------------------------------------------------- #
# Create
# --------------------------------------------------------------------------- #
@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(payload: ListingCreate, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.create_listing(db=db, user_id=user.id, payload=payload)
    except ValueError as exc:
        raise _invalid(exc) from exc
    record_audit(
        db,
        action="listing_created",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code, "crop_id": listing.crop_id},
    )
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/drafts", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def save_draft(payload: ListingCreate, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.save_draft(db=db, user_id=user.id, payload=payload)
    except ValueError as exc:
        raise _invalid(exc) from exc
    record_audit(
        db,
        action="listing_draft_saved",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code},
    )
    db.commit()
    return ListingsService.to_out(listing)


# --------------------------------------------------------------------------- #
# Farmer-owned reads
# --------------------------------------------------------------------------- #
@router.get("/mine", response_model=ListingListResponse)
def list_mine(
    db: DbSession,
    user: FarmerUser,
    pagination: Pagination,
    status_filter: Optional[str] = Query(default=None, alias="status"),
):
    total, items = ListingsService.list_mine(
        db=db,
        user_id=user.id,
        page=pagination.page,
        page_size=pagination.page_size,
        status=status_filter,
    )
    return ListingListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[ListingsService.to_out(item) for item in items],
    )


@router.get("/mine/{listing_id}", response_model=ListingOut)
def get_mine(listing_id: int, db: DbSession, user: FarmerUser):
    listing = ListingsService.get_mine(db=db, user_id=user.id, listing_id=listing_id)
    if listing is None:
        raise _not_found()
    return ListingsService.to_out(listing)


@router.get("/mine/{listing_id}/history", response_model=ListingHistoryResponse)
def listing_history(listing_id: int, db: DbSession, user: FarmerUser):
    events = ListingsService.history(db=db, user_id=user.id, listing_id=listing_id)
    if events is None:
        raise _not_found()
    return ListingHistoryResponse(
        listing_id=listing_id,
        total=len(events),
        events=[ListingsService.to_event(event) for event in events],
    )


# --------------------------------------------------------------------------- #
# Draft / published edits and lifecycle
# --------------------------------------------------------------------------- #
@router.patch("/mine/{listing_id}", response_model=ListingOut)
def update_mine(listing_id: int, payload: ListingUpdate, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.update_mine(
            db=db, user_id=user.id, listing_id=listing_id, payload=payload, actor=user
        )
    except ValueError as exc:
        raise _invalid(exc, code="invalid_update") from exc
    if listing is None:
        raise _not_found()
    record_audit(
        db,
        action="listing_updated",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code, "version": listing.version},
    )
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/publish", response_model=ListingOut)
def publish_listing(
    listing_id: int,
    db: DbSession,
    user: FarmerUser,
    payload: Optional[ListingTransitionRequest] = None,
):
    body = payload or ListingTransitionRequest()
    try:
        listing = ListingsService.publish(
            db=db,
            user_id=user.id,
            listing_id=listing_id,
            actor=user,
            version=body.version,
            reason=body.reason,
        )
    except ValueError as exc:
        raise _invalid(exc, code="invalid_transition") from exc
    if listing is None:
        raise _not_found()
    record_audit(
        db,
        action="listing_published",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code},
    )
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/withdraw", response_model=ListingOut)
def withdraw_listing(
    listing_id: int,
    db: DbSession,
    user: FarmerUser,
    payload: Optional[ListingTransitionRequest] = None,
):
    body = payload or ListingTransitionRequest()
    try:
        listing = ListingsService.withdraw(
            db=db,
            user_id=user.id,
            listing_id=listing_id,
            actor=user,
            version=body.version,
            reason=body.reason,
        )
    except ValueError as exc:
        raise _invalid(exc, code="invalid_transition") from exc
    if listing is None:
        raise _not_found()
    record_audit(
        db,
        action="listing_withdrawn",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code},
    )
    db.commit()
    return ListingsService.to_out(listing)


# --------------------------------------------------------------------------- #
# Images
# --------------------------------------------------------------------------- #
@router.post("/mine/{listing_id}/images", response_model=ListingOut)
def add_listing_image(
    listing_id: int,
    db: DbSession,
    user: FarmerUser,
    file: UploadFile = File(...),
):
    try:
        listing = ListingsService.add_image(
            db=db, user_id=user.id, listing_id=listing_id, upload=file, actor=user
        )
    except ValueError as exc:
        raise _invalid(exc, code="invalid_image") from exc
    if listing is None:
        raise _not_found()
    record_audit(
        db,
        action="listing_image_added",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code},
    )
    db.commit()
    return ListingsService.to_out(listing)


@router.delete("/mine/{listing_id}/images/{index}", response_model=ListingOut)
def remove_listing_image(listing_id: int, index: int, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.remove_image(
            db=db, user_id=user.id, listing_id=listing_id, index=index, actor=user
        )
    except ValueError as exc:
        raise _invalid(exc, code="invalid_image") from exc
    if listing is None:
        raise _not_found()
    record_audit(
        db,
        action="listing_image_removed",
        user=user,
        entity_type="produce_listing",
        entity_id=listing.id,
        metadata={"listing_code": listing.listing_code},
    )
    db.commit()
    return ListingsService.to_out(listing)


# --------------------------------------------------------------------------- #
# Legacy transitions (kept for existing procurement/offer flows)
# --------------------------------------------------------------------------- #
@router.post("/mine/{listing_id}/deactivate", response_model=ListingOut)
def deactivate(listing_id: int, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.deactivate(db=db, user_id=user.id, listing_id=listing_id)
    except ValueError as exc:
        raise _invalid(exc, code="invalid_transition") from exc
    if listing is None:
        raise _not_found()
    record_audit(db, action="listing_deactivated", user=user, entity_type="produce_listing", entity_id=listing.id)
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/activate", response_model=ListingOut)
def activate(listing_id: int, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.activate(db=db, user_id=user.id, listing_id=listing_id)
    except ValueError as exc:
        raise _invalid(exc, code="invalid_transition") from exc
    if listing is None:
        raise _not_found()
    record_audit(db, action="listing_activated", user=user, entity_type="produce_listing", entity_id=listing.id)
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/mark-sold", response_model=ListingOut)
def mark_sold(listing_id: int, db: DbSession, user: FarmerUser):
    listing = ListingsService.mark_sold(db=db, user_id=user.id, listing_id=listing_id)
    if listing is None:
        raise _not_found()
    record_audit(db, action="listing_marked_sold", user=user, entity_type="produce_listing", entity_id=listing.id)
    db.commit()
    return ListingsService.to_out(listing)


# --------------------------------------------------------------------------- #
# Public discovery (unauthenticated, published listings only)
# --------------------------------------------------------------------------- #
@router.get("/public", response_model=PublicListingListResponse)
def list_public_listings(
    db: DbSession,
    pagination: Pagination,
    crop_id: Optional[str] = None,
    variety: Optional[str] = None,
    grade: Optional[str] = None,
    freshness: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_qty: Optional[float] = Query(default=None, ge=0),
    search: Optional[str] = Query(default=None, max_length=120),
):
    total, items = ListingsService.list_public(
        db=db,
        crop_id=crop_id,
        variety=variety,
        grade=grade,
        freshness=freshness,
        state=state,
        district=district,
        min_price=min_price,
        max_price=max_price,
        min_qty=min_qty,
        search=search,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PublicListingListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[ListingsService.to_public(item) for item in items],
    )


@router.get("/public/{listing_id}", response_model=PublicListingOut)
def get_public_listing(listing_id: int, db: DbSession):
    listing = ListingsService.get_public(db=db, listing_id=listing_id)
    if listing is None:
        raise _not_found()
    return ListingsService.to_public(listing)


# --------------------------------------------------------------------------- #
# Approved-buyer discovery (kept for the existing procurement workflow)
# --------------------------------------------------------------------------- #
@router.get("", response_model=ListingListResponse)
def list_available(
    db: DbSession,
    user: ApprovedBuyerUser,
    pagination: Pagination,
    crop_id: Optional[str] = None,
    variety: Optional[str] = None,
    grade: Optional[str] = None,
    freshness: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_qty: Optional[float] = None,
):
    total, items = ListingsService.list_for_buyers(
        db=db,
        crop_id=crop_id,
        variety=variety,
        grade=grade,
        freshness=freshness,
        state=state,
        district=district,
        min_price=min_price,
        max_price=max_price,
        min_qty=min_qty,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return ListingListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[ListingsService.to_out(item) for item in items],
    )


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, db: DbSession, user: ApprovedBuyerUser):
    listing = ListingsService.get_public(db=db, listing_id=listing_id)
    if listing is None:
        raise _not_found()
    return ListingsService.to_out(listing)
