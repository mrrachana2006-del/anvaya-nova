"""Produce listing routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, FarmerUser, DbSession, Pagination
from backend.app.schemas.listings import ListingCreate, ListingListResponse, ListingOut, ListingUpdate
from backend.app.services.listings_service import ListingsService

router = APIRouter(prefix="/listings", tags=["Produce Listings"])


@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(payload: ListingCreate, db: DbSession, user: FarmerUser, request=None):
    try:
        listing = ListingsService.create_listing(db=db, user_id=user.id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_listing", "message": str(exc)})
    record_audit(db, action="listing_created", user=user, entity_type="produce_listing", entity_id=listing.id,
                 metadata={"listing_code": listing.listing_code, "crop_id": listing.crop_id})
    db.commit()
    return ListingsService.to_out(listing)


@router.get("/mine", response_model=ListingListResponse)
def list_mine(db: DbSession, user: FarmerUser, pagination: Pagination, crop_id: Optional[str] = None):
    total, items = ListingsService.list_mine(db=db, user_id=user.id, page=pagination.page, page_size=pagination.page_size)
    return ListingListResponse(
        total=total, page=pagination.page, page_size=pagination.page_size,
        items=[ListingsService.to_out(l) for l in items],
    )


@router.get("/mine/{listing_id}", response_model=ListingOut)
def get_mine(listing_id: int, db: DbSession, user: FarmerUser):
    listing = ListingsService.get_mine(db=db, user_id=user.id, listing_id=listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})
    return ListingsService.to_out(listing)


@router.patch("/mine/{listing_id}", response_model=ListingOut)
def update_mine(listing_id: int, payload: ListingUpdate, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.update_mine(db=db, user_id=user.id, listing_id=listing_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_update", "message": str(exc)})
    if listing is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})
    record_audit(db, action="listing_updated", user=user, entity_type="produce_listing", entity_id=listing.id,
                 metadata={"listing_code": listing.listing_code})
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/deactivate", response_model=ListingOut)
def deactivate(listing_id: int, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.deactivate(db=db, user_id=user.id, listing_id=listing_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_transition", "message": str(exc)})
    if listing is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})
    record_audit(db, action="listing_deactivated", user=user, entity_type="produce_listing", entity_id=listing.id)
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/activate", response_model=ListingOut)
def activate(listing_id: int, db: DbSession, user: FarmerUser):
    try:
        listing = ListingsService.activate(db=db, user_id=user.id, listing_id=listing_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_transition", "message": str(exc)})
    if listing is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})
    record_audit(db, action="listing_activated", user=user, entity_type="produce_listing", entity_id=listing.id)
    db.commit()
    return ListingsService.to_out(listing)


@router.post("/mine/{listing_id}/mark-sold", response_model=ListingOut)
def mark_sold(listing_id: int, db: DbSession, user: FarmerUser):
    listing = ListingsService.mark_sold(db=db, user_id=user.id, listing_id=listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})
    record_audit(db, action="listing_marked_sold", user=user, entity_type="produce_listing", entity_id=listing.id)
    db.commit()
    return ListingsService.to_out(listing)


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
        db=db, crop_id=crop_id, variety=variety, grade=grade, freshness=freshness,
        state=state, district=district, min_price=min_price, max_price=max_price,
        min_qty=min_qty, page=pagination.page, page_size=pagination.page_size,
    )
    return ListingListResponse(
        total=total, page=pagination.page, page_size=pagination.page_size,
        items=[ListingsService.to_out(l) for l in items],
    )


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, db: DbSession, user: ApprovedBuyerUser):
    from backend.app.database.domain.agriculture import ProduceListing
    listing = db.query(ProduceListing).filter(ProduceListing.id == listing_id).first()
    if listing is None or listing.status not in ("active", "partially_available"):
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Listing not found."})
    return ListingsService.to_out(listing)