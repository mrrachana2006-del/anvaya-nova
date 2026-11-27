"""Contract routes (Phase 3.2.2.3).

Role-scoped: buyers see contracts where they are the buyer; farmers see contracts for their
listings. Generation is an explicit action on an accepted offer. Confirmation and cancellation are
attributed to the authenticated actor and audited.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.contracts import (
    ContractCancel,
    ContractGenerate,
    ContractListResponse,
    ContractOut,
)
from backend.app.services.contracts_service import (
    ContractExistsError,
    ContractInvalidError,
    ContractNotFoundError,
    ContractService,
)

router = APIRouter(prefix="/contracts", tags=["Contracts"])


def _not_found(message: str = "Contract not found.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "not_found", "message": message},
    )


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": "invalid_contract", "message": message},
    )


def _conflict(contract) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "contract_exists",
            "message": f"A contract already exists for this accepted offer ({contract.contract_code}).",
            "contract_id": contract.id,
            "contract_code": contract.contract_code,
        },
    )


def _audit_contract(
    db: DbSession,
    *,
    action: str,
    user,
    contract,
    http_request: Optional[Request],
    extra: Optional[dict] = None,
) -> None:
    metadata = {
        "contract_code": contract.contract_code,
        "offer_id": contract.offer_id,
        "request_id": contract.request_id,
        "buyer_id": contract.buyer_id,
        "farmer_id": contract.farmer_id,
        "status": _status(contract),
    }
    if extra:
        metadata.update(extra)
    record_audit(
        db,
        action=action,
        user=user,
        entity_type="contract",
        entity_id=contract.id,
        request=http_request,
        metadata=metadata,
    )


def _status(contract) -> str:
    return contract.status.value if hasattr(contract.status, "value") else str(contract.status or "")


def _pdf(contract) -> Response:
    pdf_bytes = ContractService.build_pdf(contract)
    filename = f"{contract.contract_code}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------- buyer --


@router.post(
    "/from-offer/{offer_id}",
    response_model=ContractOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_contract(
    offer_id: int,
    db: DbSession,
    user: ApprovedBuyerUser,
    payload: Optional[ContractGenerate] = None,
    request: Request = None,
) -> ContractOut:
    """Convert the buyer's accepted offer into a frozen contract."""
    try:
        contract = ContractService.generate_from_offer(
            db=db, user_id=user.id, offer_id=offer_id, scope="buyer", payload=payload
        )
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except ContractExistsError as exc:
        raise _conflict(exc.contract) from exc
    except ContractInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_contract(db, action="contract_generated", user=user, contract=contract, http_request=request)
    db.commit()
    return ContractService.to_out(contract)


@router.get("/mine", response_model=ContractListResponse)
def list_my_contracts(
    db: DbSession,
    user: ApprovedBuyerUser,
    pagination: Pagination,
    status: Optional[str] = None,
) -> ContractListResponse:
    total, items = ContractService.list_mine(
        db, user.id, pagination.page, pagination.page_size, status=status
    )
    return ContractService.to_list_response(total, pagination.page, pagination.page_size, items)


@router.get("/mine/{contract_id}", response_model=ContractOut)
def get_my_contract(contract_id: int, db: DbSession, user: ApprovedBuyerUser) -> ContractOut:
    try:
        contract = ContractService.get_mine(db, user.id, contract_id)
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return ContractService.to_out(contract)


@router.post("/mine/{contract_id}/confirm", response_model=ContractOut)
def confirm_as_buyer(
    contract_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request = None
) -> ContractOut:
    """Record the buyer's own confirmation. The farmer's confirmation is never implied."""
    try:
        contract = ContractService.confirm(db, user.id, contract_id, "buyer")
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except ContractInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_contract(
        db,
        action="contract_confirmed",
        user=user,
        contract=contract,
        http_request=request,
        extra={"party": "buyer"},
    )
    if _status(contract) == "confirmed":
        _audit_contract(
            db,
            action="contract_fully_confirmed",
            user=user,
            contract=contract,
            http_request=request,
        )
    db.commit()
    return ContractService.to_out(contract)


@router.post("/mine/{contract_id}/cancel", response_model=ContractOut)
def cancel_as_buyer(
    contract_id: int,
    payload: ContractCancel,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request = None,
) -> ContractOut:
    try:
        contract = ContractService.cancel(db, user.id, contract_id, "buyer", payload.reason)
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except ContractInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_contract(
        db,
        action="contract_cancelled",
        user=user,
        contract=contract,
        http_request=request,
        extra={"party": "buyer", "reason": payload.reason},
    )
    db.commit()
    return ContractService.to_out(contract)


@router.get("/mine/{contract_id}/document.pdf")
def download_as_buyer(contract_id: int, db: DbSession, user: ApprovedBuyerUser) -> Response:
    try:
        contract = ContractService.get_mine(db, user.id, contract_id)
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return _pdf(contract)


# --------------------------------------------------------------------- farmer --


@router.post(
    "/incoming/from-offer/{offer_id}",
    response_model=ContractOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_contract_as_farmer(
    offer_id: int,
    db: DbSession,
    user: FarmerUser,
    payload: Optional[ContractGenerate] = None,
    request: Request = None,
) -> ContractOut:
    """Convert an accepted offer on the farmer's listing into a frozen contract."""
    try:
        contract = ContractService.generate_from_offer(
            db=db, user_id=user.id, offer_id=offer_id, scope="farmer", payload=payload
        )
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except ContractExistsError as exc:
        raise _conflict(exc.contract) from exc
    except ContractInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_contract(db, action="contract_generated", user=user, contract=contract, http_request=request)
    db.commit()
    return ContractService.to_out(contract)


@router.get("/incoming", response_model=ContractListResponse)
def list_incoming_contracts(
    db: DbSession,
    user: FarmerUser,
    pagination: Pagination,
    status: Optional[str] = None,
) -> ContractListResponse:
    total, items = ContractService.list_incoming(
        db, user.id, pagination.page, pagination.page_size, status=status
    )
    return ContractService.to_list_response(total, pagination.page, pagination.page_size, items)


@router.get("/incoming/{contract_id}", response_model=ContractOut)
def get_incoming_contract(contract_id: int, db: DbSession, user: FarmerUser) -> ContractOut:
    try:
        contract = ContractService.get_incoming(db, user.id, contract_id)
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return ContractService.to_out(contract)


@router.post("/incoming/{contract_id}/confirm", response_model=ContractOut)
def confirm_as_farmer(
    contract_id: int, db: DbSession, user: FarmerUser, request: Request = None
) -> ContractOut:
    """Record the farmer's own confirmation. The buyer's confirmation is never implied."""
    try:
        contract = ContractService.confirm(db, user.id, contract_id, "farmer")
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except ContractInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_contract(
        db,
        action="contract_confirmed",
        user=user,
        contract=contract,
        http_request=request,
        extra={"party": "farmer"},
    )
    if _status(contract) == "confirmed":
        _audit_contract(
            db,
            action="contract_fully_confirmed",
            user=user,
            contract=contract,
            http_request=request,
        )
    db.commit()
    return ContractService.to_out(contract)


@router.post("/incoming/{contract_id}/cancel", response_model=ContractOut)
def cancel_as_farmer(
    contract_id: int,
    payload: ContractCancel,
    db: DbSession,
    user: FarmerUser,
    request: Request = None,
) -> ContractOut:
    try:
        contract = ContractService.cancel(db, user.id, contract_id, "farmer", payload.reason)
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except ContractInvalidError as exc:
        raise _invalid(str(exc)) from exc
    _audit_contract(
        db,
        action="contract_cancelled",
        user=user,
        contract=contract,
        http_request=request,
        extra={"party": "farmer", "reason": payload.reason},
    )
    db.commit()
    return ContractService.to_out(contract)


@router.get("/incoming/{contract_id}/document.pdf")
def download_as_farmer(contract_id: int, db: DbSession, user: FarmerUser) -> Response:
    try:
        contract = ContractService.get_incoming(db, user.id, contract_id)
    except ContractNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return _pdf(contract)
