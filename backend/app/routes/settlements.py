"""Settlement routes (Phase 3.2.2.5)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.settlements import (
    SettlementCreate,
    SettlementListResponse,
    SettlementOut,
    SettlementPaymentUpdate,
    SettlementUpdate,
)
from backend.app.services.settlements_service import (
    SettlementInvalidError,
    SettlementNotFoundError,
    SettlementService,
)

router = APIRouter(prefix="/settlements", tags=["Settlements"])


def _not_found(msg="Settlement not found.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": msg})


def _invalid(msg: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": "invalid_settlement", "message": msg})


def _forbidden(msg: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"code": "forbidden", "message": msg})


def _snapshot(settlement) -> dict:
    """Server-side values of fields that SEC-02 permits to change."""
    def _iso(value):
        return value.isoformat() if value is not None else None

    status_value = getattr(settlement.payment_status, "value", settlement.payment_status)
    return {
        "payment_status": str(status_value) if status_value is not None else None,
        "payment_reference": settlement.payment_reference,
        "payment_date": _iso(settlement.payment_date),
        "payment_verified": bool(settlement.payment_verified),
        "verified_at": _iso(settlement.verified_at),
        "remarks": settlement.remarks,
    }


def _changes(before: dict, after: dict) -> dict:
    changed = [key for key in before if before[key] != after[key]]
    return {
        "changed_fields": changed,
        "previous_values": {key: before[key] for key in changed},
        "new_values": {key: after[key] for key in changed},
    }


def _audit(db, *, action, user, settlement, http_request, extra=None):
    metadata = {
        "settlement_code": settlement.settlement_code,
        "transaction_id": settlement.transaction_id,
        "actor_user_id": getattr(user, "id", None),
    }
    if extra:
        metadata.update(extra)
    record_audit(db, action=action, user=user, actor_role=user.role.value if hasattr(user.role, "value") else str(user.role or ""), entity_type="settlement", entity_id=settlement.id, request=http_request, metadata=metadata)


@router.post("", response_model=SettlementOut, status_code=status.HTTP_201_CREATED)
def create_settlement(db: DbSession, user: FarmerUser, payload: SettlementCreate, request: Request = None) -> SettlementOut:
    try:
        s = SettlementService.create(db=db, user_id=user.id, payload=payload)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except SettlementInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit(db, action="settlement_created", user=user, settlement=s, http_request=request)
    db.commit()
    return SettlementService.to_out(s)


@router.get("/mine", response_model=SettlementListResponse)
def list_mine(db: DbSession, user: FarmerUser, pagination: Pagination) -> SettlementListResponse:
    total, items = SettlementService.list_mine(db, user.id, pagination.page, pagination.page_size)
    return SettlementListResponse(total=total, page=pagination.page, page_size=pagination.page_size, items=[SettlementService.to_out(i) for i in items])


@router.get("/incoming", response_model=SettlementListResponse)
def list_incoming(db: DbSession, user: ApprovedBuyerUser, pagination: Pagination) -> SettlementListResponse:
    total, items = SettlementService.list_incoming(db, user.id, pagination.page, pagination.page_size)
    return SettlementListResponse(total=total, page=pagination.page, page_size=pagination.page_size, items=[SettlementService.to_out(i) for i in items])


@router.get("/mine/{code}", response_model=SettlementOut)
def get_mine(code: str, db: DbSession, user: FarmerUser) -> SettlementOut:
    try:
        s = SettlementService.get_mine(db, user.id, code)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return SettlementService.to_out(s)


@router.get("/incoming/{code}", response_model=SettlementOut)
def get_incoming(code: str, db: DbSession, user: ApprovedBuyerUser) -> SettlementOut:
    try:
        s = SettlementService.get_incoming(db, user.id, code)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return SettlementService.to_out(s)


@router.patch("/mine/{code}", response_model=SettlementOut)
def update_mine(code: str, payload: SettlementUpdate, db: DbSession, user: FarmerUser, request: Request = None) -> SettlementOut:
    try:
        existing = SettlementService.get_mine(db, user.id, code)
        before = _snapshot(existing)
        s = SettlementService.update(db, user.id, code, payload)
    except (SettlementNotFoundError, SettlementInvalidError) as exc:
        if isinstance(exc, SettlementNotFoundError):
            raise _not_found(str(exc)) from exc
        raise _invalid(str(exc)) from exc
    changes = _changes(before, _snapshot(s))
    _audit(db, action="settlement_updated", user=user, settlement=s, http_request=request, extra=changes)
    db.commit()
    return SettlementService.to_out(s)


@router.patch("/mine/{code}/payment", response_model=SettlementOut)
def farmer_update_payment(code: str, payload: SettlementPaymentUpdate, db: DbSession, user: FarmerUser, request: Request = None) -> SettlementOut:
    raise _forbidden("Only the buyer who owns this settlement can record payment details.")


@router.patch("/incoming/{code}/payment", response_model=SettlementOut)
def buyer_update_payment(code: str, payload: SettlementPaymentUpdate, db: DbSession, user: ApprovedBuyerUser, request: Request = None) -> SettlementOut:
    try:
        existing = SettlementService.get_incoming(db, user.id, code)
        before = _snapshot(existing)
        s = SettlementService.update_payment(db, user.id, code, payload)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except SettlementInvalidError as exc:
        raise _invalid(str(exc)) from exc
    changes = _changes(before, _snapshot(s))
    if changes["changed_fields"]:
        _audit(db, action="settlement_payment_recorded", user=user, settlement=s, http_request=request, extra=changes)
        db.commit()
    return SettlementService.to_out(s)


@router.post("/mine/{code}/verify-payment", response_model=SettlementOut)
def acknowledge_payment(code: str, db: DbSession, user: FarmerUser, request: Request = None) -> SettlementOut:
    try:
        existing = SettlementService.get_mine(db, user.id, code)
        before = _snapshot(existing)
        s = SettlementService.acknowledge_receipt(db, user.id, code)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except SettlementInvalidError as exc:
        raise _invalid(str(exc)) from exc
    changes = _changes(before, _snapshot(s))
    if changes["changed_fields"]:
        _audit(db, action="settlement_receipt_acknowledged", user=user, settlement=s, http_request=request, extra=changes)
        db.commit()
    return SettlementService.to_out(s)


@router.get("/mine/{code}/slip.pdf")
def slip_mine(code: str, db: DbSession, user: FarmerUser) -> Response:
    try:
        s = SettlementService.get_mine(db, user.id, code)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    pdf = SettlementService.build_slip(s)
    filename = f"settlement_slip_{s.settlement_code}.pdf"
    disposition = f'attachment; filename="{filename}"'
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": disposition})


@router.get("/incoming/{code}/slip.pdf")
def slip_incoming(code: str, db: DbSession, user: ApprovedBuyerUser) -> Response:
    try:
        s = SettlementService.get_incoming(db, user.id, code)
    except SettlementNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    pdf = SettlementService.build_slip(s)
    filename = f"settlement_slip_{s.settlement_code}.pdf"
    disposition = f'attachment; filename="{filename}"'
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": disposition})