"""Procurement request routes (Phase 3.2.2.1)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, FarmerUser, DbSession, Pagination
from backend.app.schemas.procurement import (
    ProcurementRequestCreate,
    ProcurementRequestDecline,
    ProcurementRequestListResponse,
    ProcurementRequestOut,
)
from backend.app.services.procurement_service import (
    ProcurementInvalidError,
    ProcurementNotFoundError,
    ProcurementService,
)

router = APIRouter(prefix="/procurement/requests", tags=["Procurement Requests"])


@router.post("", response_model=ProcurementRequestOut, status_code=status.HTTP_201_CREATED)
def create_procurement_request(
    payload: ProcurementRequestCreate,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request = None,
) -> ProcurementRequestOut:
    """An approved buyer expresses interest on an available farmer listing."""
    try:
        created = ProcurementService.create_request(db=db, user=user, payload=payload)
    except ProcurementNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": str(exc)}) from exc
    except ProcurementInvalidError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": "invalid_procurement_request", "message": str(exc)}) from exc
    record_audit(
        db,
        action="procurement_requested",
        user=user,
        entity_type="procurement_request",
        entity_id=created.id,
        request=request,
        metadata={"request_code": created.request_code, "listing_id": created.listing_id, "quantity_kg": float(created.quantity_kg or 0)},
    )
    db.commit()
    return ProcurementService.to_out(db, created)


@router.get("/mine", response_model=ProcurementRequestListResponse)
def list_my_requests(
    db: DbSession,
    user: ApprovedBuyerUser,
    pagination: Pagination,
    status: Optional[str] = None,
) -> ProcurementRequestListResponse:
    total, items = ProcurementService.list_mine(
        db=db, user_id=user.id, page=pagination.page, page_size=pagination.page_size, status=status
    )
    return ProcurementRequestListResponse(
        total=total, page=pagination.page, page_size=pagination.page_size, items=[ProcurementService.to_out(db, i) for i in items]
    )


@router.get("/mine/{request_id}", response_model=ProcurementRequestOut)
def get_my_request(request_id: int, db: DbSession, user: ApprovedBuyerUser) -> ProcurementRequestOut:
    found = ProcurementService.get_mine(db=db, user_id=user.id, request_id=request_id)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": "Procurement request not found."})
    return ProcurementService.to_out(db, found)


@router.post("/{request_id}/withdraw", response_model=ProcurementRequestOut)
def withdraw_request(request_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request = None) -> ProcurementRequestOut:
    """Withdraw an eligible pending procurement request."""
    try:
        withdrawn = ProcurementService.withdraw(db=db, user_id=user.id, request_id=request_id)
    except ProcurementInvalidError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": "invalid_procurement_request", "message": str(exc)}) from exc
    if withdrawn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": "Procurement request not found."})
    record_audit(db, action="procurement_withdrawn", user=user, entity_type="procurement_request", entity_id=withdrawn.id, request=request,
                 metadata={"request_code": withdrawn.request_code, "listing_id": withdrawn.listing_id})
    db.commit()
    return ProcurementService.to_out(db, withdrawn)


@router.get("/incoming", response_model=ProcurementRequestListResponse)
def list_incoming(
    db: DbSession,
    user: FarmerUser,
    pagination: Pagination,
    status: Optional[str] = None,
    listing_id: Optional[int] = Query(default=None, ge=1),
) -> ProcurementRequestListResponse:
    total, items = ProcurementService.list_incoming(
        db=db,
        user_id=user.id,
        page=pagination.page,
        page_size=pagination.page_size,
        status=status,
        listing_id=listing_id,
    )
    return ProcurementRequestListResponse(
        total=total, page=pagination.page, page_size=pagination.page_size, items=[ProcurementService.to_out(db, i) for i in items]
    )


@router.get("/incoming/{request_id}", response_model=ProcurementRequestOut)
def get_incoming(request_id: int, db: DbSession, user: FarmerUser) -> ProcurementRequestOut:
    found = ProcurementService.get_incoming(db=db, user_id=user.id, request_id=request_id)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": "Procurement request not found."})
    return ProcurementService.to_out(db, found)


@router.post("/incoming/{request_id}/decline", response_model=ProcurementRequestOut)
def decline_request(
    request_id: int,
    payload: ProcurementRequestDecline,
    db: DbSession,
    user: FarmerUser,
    request: Request = None,
) -> ProcurementRequestOut:
    """Decline an eligible pending procurement request with an optional reason."""
    try:
        declined = ProcurementService.decline(db=db, user_id=user.id, request_id=request_id, reason=payload.reason)
    except ProcurementInvalidError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": "invalid_procurement_request", "message": str(exc)}) from exc
    if declined is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": "Procurement request not found."})
    record_audit(
        db,
        action="procurement_declined",
        user=user,
        entity_type="procurement_request",
        entity_id=declined.id,
        request=request,
        metadata={"request_code": declined.request_code, "listing_id": declined.listing_id, "reason": payload.reason},
    )
    db.commit()
    return ProcurementService.to_out(db, declined)
