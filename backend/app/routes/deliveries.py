"""Delivery routes (Phase 3.2.2.4).

Farmer manages deliveries against confirmed contracts; the buyer inspects incoming deliveries and
acknowledges receipt. Every operation is scoped to the authenticated party and audited.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.deliveries import (
    DeliveryAcknowledge,
    DeliveryCancel,
    DeliveryCreate,
    DeliveryDispatch,
    DeliveryListResponse,
    DeliveryOut,
    DeliverySchedule,
)
from backend.app.services.delivery_service import (
    DeliveryInvalidError,
    DeliveryNotFoundError,
    DeliveryService,
)

router = APIRouter(prefix="/deliveries", tags=["Deliveries"])


def _not_found(message: str = "Delivery not found.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": message})


def _invalid(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": "invalid_delivery", "message": message})


def _delivery_out(delivery) -> DeliveryOut:
    return DeliveryService.to_out(delivery)


def _audit(db, *, action, user, delivery, http_request, extra=None) -> None:
    metadata = {
        "delivery_code": delivery.delivery_code,
        "contract_id": delivery.contract_id,
        "status": delivery.status.value if hasattr(delivery.status, "value") else str(delivery.status or ""),
        "previous_status": getattr(delivery, "_previous_status", None),
    }
    if extra:
        metadata.update(extra)
    record_audit(
        db,
        action=action,
        user=user,
        actor_role=user.role.value if hasattr(user.role, "value") else str(user.role or ""),
        entity_type="delivery",
        entity_id=delivery.id,
        request=http_request,
        metadata=metadata,
    )


# ---------------------------------------------------------------------- farmer


@router.post("", response_model=DeliveryOut, status_code=status.HTTP_201_CREATED)
def create_delivery(db: DbSession, user: FarmerUser, payload: DeliveryCreate, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.create(db=db, user_id=user.id, payload=payload)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="delivery_created", user=user, delivery=delivery, http_request=request)
    db.commit()
    return _delivery_out(delivery)


@router.get("/mine", response_model=DeliveryListResponse)
def list_my_deliveries(db: DbSession, user: FarmerUser, pagination: Pagination, status: Optional[str] = None) -> DeliveryListResponse:
    total, items = DeliveryService.list_mine(db, user.id, pagination.page, pagination.page_size, status=status)
    return DeliveryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[DeliveryService.to_out(item) for item in items],
    )


@router.get("/mine/{delivery_id}", response_model=DeliveryOut)
def get_my_delivery(delivery_id: int, db: DbSession, user: FarmerUser) -> DeliveryOut:
    try:
        delivery = DeliveryService.get_mine(db, user.id, delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return _delivery_out(delivery)


@router.patch("/mine/{delivery_id}/schedule", response_model=DeliveryOut)
def schedule_delivery(delivery_id: int, payload: DeliverySchedule, db: DbSession, user: FarmerUser, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.schedule(db=db, user_id=user.id, delivery_id=delivery_id, payload=payload)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="delivery_scheduled", user=user, delivery=delivery, http_request=request)
    db.commit()
    return _delivery_out(delivery)


@router.post("/mine/{delivery_id}/ready", response_model=DeliveryOut)
def ready_delivery(delivery_id: int, db: DbSession, user: FarmerUser, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.ready(db=db, user_id=user.id, delivery_id=delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="delivery_ready", user=user, delivery=delivery, http_request=request)
    db.commit()
    return _delivery_out(delivery)


@router.post("/mine/{delivery_id}/dispatch", response_model=DeliveryOut)
def dispatch_delivery(delivery_id: int, payload: DeliveryDispatch, db: DbSession, user: FarmerUser, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.dispatch(db=db, user_id=user.id, delivery_id=delivery_id, payload=payload)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="delivery_dispatched", user=user, delivery=delivery, http_request=request)
    db.commit()
    return _delivery_out(delivery)


@router.post("/mine/{delivery_id}/transit", response_model=DeliveryOut)
def transit_delivery(delivery_id: int, db: DbSession, user: FarmerUser, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.transit(db=db, user_id=user.id, delivery_id=delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="delivery_in_transit", user=user, delivery=delivery, http_request=request)
    db.commit()
    return _delivery_out(delivery)


@router.post("/mine/{delivery_id}/cancel", response_model=DeliveryOut)
def cancel_delivery(delivery_id: int, payload: DeliveryCancel, db: DbSession, user: FarmerUser, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.cancel(db=db, user_id=user.id, delivery_id=delivery_id, reason=payload.reason)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="delivery_cancelled", user=user, delivery=delivery, http_request=request, extra={"reason": payload.reason})
    db.commit()
    return _delivery_out(delivery)


@router.get("/mine/{delivery_id}/history")
def history_delivery(delivery_id: int, db: DbSession, user: FarmerUser) -> dict:
    try:
        result = DeliveryService.history(db=db, user_id=user.id, delivery_id=delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return result


@router.get("/mine/{delivery_id}/acknowledgements")
def acknowledgements_delivery(delivery_id: int, db: DbSession, user: FarmerUser) -> list:
    try:
        result = DeliveryService.acknowledgements(db=db, user_id=user.id, delivery_id=delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return result


@router.get("/mine/{delivery_id}/receipt.pdf")
def receipt_farmer(delivery_id: int, db: DbSession, user: FarmerUser) -> Response:
    try:
        delivery = DeliveryService.get_mine(db, user.id, delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    pdf_bytes = DeliveryService.build_receipt(delivery)
    filename = f"delivery_receipt_{delivery.delivery_code or delivery.id}.pdf"
    disposition = f'attachment; filename="{filename}"'
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": disposition})


# ---------------------------------------------------------------------- buyer


@router.get("/incoming", response_model=DeliveryListResponse)
def list_incoming_deliveries(db: DbSession, user: ApprovedBuyerUser, pagination: Pagination, status: Optional[str] = None) -> DeliveryListResponse:
    total, items = DeliveryService.list_incoming(db, user.id, pagination.page, pagination.page_size, status=status)
    return DeliveryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[DeliveryService.to_out(item) for item in items],
    )


@router.get("/incoming/{delivery_id}", response_model=DeliveryOut)
def get_incoming_delivery(delivery_id: int, db: DbSession, user: ApprovedBuyerUser) -> DeliveryOut:
    try:
        delivery = DeliveryService.get_incoming(db, user.id, delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return _delivery_out(delivery)


@router.post("/incoming/{delivery_id}/acknowledge", response_model=DeliveryOut)
def acknowledge_delivery(delivery_id: int, payload: DeliveryAcknowledge, db: DbSession, user: ApprovedBuyerUser, request: Request = None) -> DeliveryOut:
    try:
        delivery = DeliveryService.acknowledge(db=db, user_id=user.id, delivery_id=delivery_id, payload=payload)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except DeliveryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    action = (
        "delivery_rejected"
        if delivery.status.value == "rejected"
        else "delivery_partially_received"
        if delivery.status.value == "partially_received"
        else "delivery_acknowledged"
    )
    _audit(db, action=action, user=user, delivery=delivery, http_request=request, extra={"received_kg": payload.received_kg, "rejected_kg": payload.rejected_kg})
    db.commit()
    return _delivery_out(delivery)


@router.get("/incoming/{delivery_id}/history")
def history_incoming(delivery_id: int, db: DbSession, user: ApprovedBuyerUser) -> dict:
    try:
        result = DeliveryService.history(db=db, user_id=user.id, delivery_id=delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return result


@router.get("/incoming/{delivery_id}/acknowledgements")
def acknowledgements_incoming(delivery_id: int, db: DbSession, user: ApprovedBuyerUser) -> list:
    try:
        result = DeliveryService.acknowledgements(db=db, user_id=user.id, delivery_id=delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return result


@router.get("/incoming/{delivery_id}/receipt.pdf")
def receipt_incoming(delivery_id: int, db: DbSession, user: ApprovedBuyerUser) -> Response:
    try:
        delivery = DeliveryService.get_incoming(db, user.id, delivery_id)
    except DeliveryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    pdf_bytes = DeliveryService.build_receipt(delivery)
    filename = f"delivery_receipt_{delivery.delivery_code or delivery.id}.pdf"
    disposition = f'attachment; filename="{filename}"'
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": disposition})