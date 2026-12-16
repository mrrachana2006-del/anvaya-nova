"""B2C direct selling routes (Phase C).

Reference-price writes are administrator-only. Catalogue, plan and estimate endpoints are
farmer-only and scoped to the caller's own ``FarmerProfile``; another farmer's listing is
indistinguishable from a missing one (404), which avoids leaking listing existence.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import AdminUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.b2c import (
    CatalogueEntry,
    CatalogueResponse,
    ChannelListResponse,
    ComparisonOut,
    ComparisonRequest,
    EstimateOut,
    EstimateRequest,
    RetailReferenceCreate,
    RetailReferenceListResponse,
    RetailReferenceOut,
    SellingPlanOut,
    SellingPlanUpsert,
)
from backend.app.services.b2c_service import (
    EMPTY_REFERENCE_NOTE,
    B2CInvalidError,
    B2CNotFoundError,
    CatalogueService,
    EstimateService,
    RetailPriceService,
    SellingPlanService,
)
from backend.app.services.comparison_service import ComparisonService

router = APIRouter(prefix="/b2c", tags=["B2C Direct Selling"])


def _not_found(message: str = "Listing not found.") -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": message})


def _invalid(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail={"code": "invalid_b2c", "message": message})


def _channel_note() -> str:
    return (
        "Channels are a fixed list of ways to sell direct. They carry no fee, price or "
        "availability claim; any cost you incur is entered by you."
    )


# --------------------------------------------------------------------------- #
# Public: channel taxonomy
# --------------------------------------------------------------------------- #
@router.get("/channels", response_model=ChannelListResponse)
def list_channels():
    return ChannelListResponse(items=RetailPriceService.channels(), note=_channel_note())


# --------------------------------------------------------------------------- #
# Public: verified retail references
# --------------------------------------------------------------------------- #
@router.get("/reference-prices", response_model=RetailReferenceListResponse)
def list_reference_prices(
    db: DbSession,
    crop_id: Optional[str] = Query(default=None, max_length=64),
    grade: Optional[str] = Query(default=None, max_length=12),
    channel: Optional[str] = Query(default=None, max_length=32),
    state: Optional[str] = Query(default=None, max_length=64),
    district: Optional[str] = Query(default=None, max_length=64),
    limit: int = Query(default=100, ge=1, le=200),
):
    from backend.app.database.models import CropModel

    references = RetailPriceService.list_active(
        db,
        crop_id=crop_id,
        grade=grade,
        channel=channel,
        state=state,
        district=district,
        limit=limit,
    )
    crop_ids = {reference.crop_id for reference in references}
    crop_names = (
        {
            row.crop_id: row.common_name
            for row in db.query(CropModel).filter(CropModel.crop_id.in_(crop_ids)).all()
        }
        if crop_ids
        else {}
    )
    items = [
        RetailPriceService.to_out(reference, crop_names.get(reference.crop_id))
        for reference in references
    ]
    return RetailReferenceListResponse(
        total=len(items),
        items=items,
        note=None if items else EMPTY_REFERENCE_NOTE,
    )


@router.post(
    "/reference-prices",
    response_model=RetailReferenceOut,
    status_code=status.HTTP_201_CREATED,
)
def create_reference_price(
    payload: RetailReferenceCreate, db: DbSession, user: AdminUser, request: Request
):
    try:
        reference = RetailPriceService.create(db, user.id, payload)
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except B2CInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="b2c.reference_price.create",
        user=user,
        entity_type="retail_price_reference",
        entity_id=reference.id,
        request=request,
        metadata={"crop_id": reference.crop_id, "price_per_kg": float(reference.price_per_kg)},
    )
    db.commit()
    return RetailPriceService.to_out(reference)


@router.post("/reference-prices/{reference_id}/deactivate", response_model=RetailReferenceOut)
def deactivate_reference_price(
    reference_id: int, db: DbSession, user: AdminUser, request: Request
):
    try:
        reference = RetailPriceService.deactivate(db, reference_id)
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    record_audit(
        db,
        action="b2c.reference_price.deactivate",
        user=user,
        entity_type="retail_price_reference",
        entity_id=reference.id,
        request=request,
    )
    db.commit()
    return RetailPriceService.to_out(reference)


# --------------------------------------------------------------------------- #
# Farmer: catalogue
# --------------------------------------------------------------------------- #
@router.get("/catalogue", response_model=CatalogueResponse)
def list_catalogue(db: DbSession, user: FarmerUser, pagination: Pagination):
    return CatalogueService.entries(
        db, user.id, pagination.page, pagination.page_size
    )


@router.get("/catalogue/{listing_id}", response_model=CatalogueEntry)
def get_catalogue_entry(listing_id: int, db: DbSession, user: FarmerUser):
    try:
        return CatalogueService.entry(db, user.id, listing_id)
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc


# --------------------------------------------------------------------------- #
# Farmer: B2B vs B2C comparison (Phase D)
# --------------------------------------------------------------------------- #
@router.post("/comparison", response_model=ComparisonOut)
def compare_b2b_vs_b2c(payload: ComparisonRequest, db: DbSession, user: FarmerUser):
    try:
        return ComparisonService.compare(db, user.id, payload)
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except B2CInvalidError as exc:
        raise _invalid(str(exc)) from exc


# --------------------------------------------------------------------------- #
# Farmer: selling plan
# --------------------------------------------------------------------------- #
@router.get("/plans/{listing_id}", response_model=Optional[SellingPlanOut])
def get_plan(listing_id: int, db: DbSession, user: FarmerUser):
    try:
        entry = CatalogueService.entry(db, user.id, listing_id)
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return entry.plan


@router.put("/plans/{listing_id}", response_model=SellingPlanOut)
def upsert_plan(
    listing_id: int, payload: SellingPlanUpsert, db: DbSession, user: FarmerUser, request: Request
):
    try:
        plan = SellingPlanService.upsert(db, user.id, listing_id, payload)
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except B2CInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="b2c.plan.upsert",
        user=user,
        entity_type="b2c_selling_plan",
        entity_id=plan.id,
        request=request,
        metadata={"listing_id": listing_id, "channel": str(plan.channel)},
    )
    db.commit()
    return SellingPlanService.to_out(plan)


# --------------------------------------------------------------------------- #
# Farmer: estimate
# --------------------------------------------------------------------------- #
@router.post("/plans/{listing_id}/estimate", response_model=EstimateOut)
def estimate_plan(
    listing_id: int,
    db: DbSession,
    user: FarmerUser,
    payload: Optional[EstimateRequest] = None,
):
    try:
        return EstimateService.estimate(
            db, user.id, listing_id, payload or EstimateRequest()
        )
    except B2CNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except B2CInvalidError as exc:
        raise _invalid(str(exc)) from exc


__all__ = ["router"]
