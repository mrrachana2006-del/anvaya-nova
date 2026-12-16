"""Stage 6.6 — negotiation and procurement agreement tracking routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response

from backend.app.core.audit import record_audit
from backend.app.core.deps import CurrentUser, DbSession, Pagination
from backend.app.schemas.negotiations import (
    AgreementCreate,
    AgreementHistoryResponse,
    AgreementListResponse,
    AgreementOut,
    AgreementStatusUpdate,
    NegotiationActionRequest,
    NegotiationCreate,
    NegotiationHistoryResponse,
    NegotiationListResponse,
    NegotiationOut,
    ProposalActionRequest,
    ProposalCreate,
)
from backend.app.services.agreements_service import AgreementService
from backend.app.services.negotiations_service import (
    NegotiationConflictError,
    NegotiationInvalidError,
    NegotiationNotFoundError,
    NegotiationPermissionError,
    NegotiationService,
)

router = APIRouter(prefix="/negotiations", tags=["Negotiations"])
agreements_router = APIRouter(prefix="/agreements", tags=["Agreements"])


def _not_found(message: str) -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": message})


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=400, detail={"code": "invalid_negotiation", "message": message}
    )


def _conflict(message: str) -> HTTPException:
    return HTTPException(
        status_code=409, detail={"code": "negotiation_conflict", "message": message}
    )


def _forbidden(message: str) -> HTTPException:
    return HTTPException(
        status_code=403, detail={"code": "insufficient_role", "message": message}
    )


def _handle(exc: Exception) -> HTTPException:
    if isinstance(exc, NegotiationNotFoundError):
        return _not_found(str(exc))
    if isinstance(exc, NegotiationPermissionError):
        return _forbidden(str(exc))
    if isinstance(exc, NegotiationConflictError):
        return _conflict(str(exc))
    return _invalid(str(exc))


# --------------------------------------------------------------------------- #
# Negotiations
# --------------------------------------------------------------------------- #
@router.post("", response_model=NegotiationOut, status_code=201)
def create_negotiation(
    payload: NegotiationCreate,
    db: DbSession,
    user: CurrentUser,
    request: Request,
    response: Response,
):
    try:
        negotiation, created = NegotiationService.create(
            db,
            user,
            enquiry_id=payload.enquiry_id,
            message=payload.message,
            expires_at=payload.expires_at,
            initial_proposal=payload.initial_proposal,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    if not created:
        response.status_code = 200
    else:
        record_audit(
            db,
            action="negotiation_created",
            user=user,
            entity_type="enquiry_negotiation",
            entity_id=negotiation.id,
            request=request,
            metadata={
                "negotiation_code": negotiation.negotiation_code,
                "enquiry_id": negotiation.enquiry_id,
                "industry_id": negotiation.industry_id,
            },
        )
        db.commit()
    return NegotiationService.to_out(negotiation)


@router.get("/mine", response_model=NegotiationListResponse)
def list_my_negotiations(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    status: Optional[str] = Query(default=None, max_length=32),
):
    try:
        total, items, counts = NegotiationService.list_mine(
            db,
            user,
            page=pagination.page,
            page_size=pagination.page_size,
            status=status,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return NegotiationListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[NegotiationService.to_out(item) for item in items],
        status_counts=counts,
    )


@router.get("/incoming", response_model=NegotiationListResponse)
def list_incoming_negotiations(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    status: Optional[str] = Query(default=None, max_length=32),
):
    try:
        total, items, counts = NegotiationService.list_incoming(
            db,
            user,
            page=pagination.page,
            page_size=pagination.page_size,
            status=status,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return NegotiationListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[NegotiationService.to_out(item) for item in items],
        status_counts=counts,
    )


@router.get("/{negotiation_id}", response_model=NegotiationOut)
def get_negotiation(negotiation_id: int, db: DbSession, user: CurrentUser):
    try:
        negotiation = NegotiationService.get(db, user, negotiation_id)
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return NegotiationService.to_out(negotiation)


@router.get("/{negotiation_id}/history", response_model=NegotiationHistoryResponse)
def get_negotiation_history(negotiation_id: int, db: DbSession, user: CurrentUser):
    try:
        events = NegotiationService.history(db, user, negotiation_id)
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return NegotiationHistoryResponse(
        negotiation_id=negotiation_id,
        total=len(events),
        items=[NegotiationService.event_out(event) for event in events],
    )


@router.post("/{negotiation_id}/proposals", response_model=NegotiationOut)
def submit_proposal(
    negotiation_id: int,
    payload: ProposalCreate,
    db: DbSession,
    user: CurrentUser,
    request: Request,
    response: Response,
):
    try:
        negotiation, proposal, created = NegotiationService.submit_proposal(
            db,
            user,
            negotiation_id,
            payload,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    if not created:
        response.status_code = 200
    else:
        record_audit(
            db,
            action="negotiation_proposal_submitted",
            user=user,
            entity_type="enquiry_negotiation",
            entity_id=negotiation.id,
            request=request,
            metadata={
                "proposal_code": proposal.proposal_code,
                "parent_proposal_id": proposal.parent_proposal_id,
            },
        )
        db.commit()
    return NegotiationService.to_out(negotiation)


@router.post(
    "/{negotiation_id}/proposals/{proposal_id}/accept",
    response_model=NegotiationOut,
)
def accept_proposal(
    negotiation_id: int,
    proposal_id: int,
    payload: ProposalActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        negotiation = NegotiationService.accept_proposal(
            db,
            user,
            negotiation_id,
            proposal_id,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="negotiation_proposal_accepted",
        user=user,
        entity_type="enquiry_negotiation",
        entity_id=negotiation.id,
        request=request,
        metadata={"proposal_id": proposal_id},
    )
    db.commit()
    return NegotiationService.to_out(negotiation)


@router.post(
    "/{negotiation_id}/proposals/{proposal_id}/reject",
    response_model=NegotiationOut,
)
def reject_proposal(
    negotiation_id: int,
    proposal_id: int,
    payload: ProposalActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        negotiation = NegotiationService.reject_proposal(
            db,
            user,
            negotiation_id,
            proposal_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="negotiation_proposal_rejected",
        user=user,
        entity_type="enquiry_negotiation",
        entity_id=negotiation.id,
        request=request,
        metadata={"proposal_id": proposal_id},
    )
    db.commit()
    return NegotiationService.to_out(negotiation)


@router.post(
    "/{negotiation_id}/proposals/{proposal_id}/withdraw",
    response_model=NegotiationOut,
)
def withdraw_proposal(
    negotiation_id: int,
    proposal_id: int,
    payload: ProposalActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        negotiation = NegotiationService.withdraw_proposal(
            db,
            user,
            negotiation_id,
            proposal_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="negotiation_proposal_withdrawn",
        user=user,
        entity_type="enquiry_negotiation",
        entity_id=negotiation.id,
        request=request,
        metadata={"proposal_id": proposal_id},
    )
    db.commit()
    return NegotiationService.to_out(negotiation)


@router.post("/{negotiation_id}/cancel", response_model=NegotiationOut)
def cancel_negotiation(
    negotiation_id: int,
    payload: NegotiationActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        negotiation = NegotiationService.cancel(
            db,
            user,
            negotiation_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="negotiation_cancelled",
        user=user,
        entity_type="enquiry_negotiation",
        entity_id=negotiation.id,
        request=request,
        metadata={"reason": payload.reason or payload.message},
    )
    db.commit()
    return NegotiationService.to_out(negotiation)


@router.post("/{negotiation_id}/reject", response_model=NegotiationOut)
def reject_negotiation(
    negotiation_id: int,
    payload: NegotiationActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        negotiation = NegotiationService.reject(
            db,
            user,
            negotiation_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="negotiation_rejected",
        user=user,
        entity_type="enquiry_negotiation",
        entity_id=negotiation.id,
        request=request,
        metadata={"reason": payload.reason or payload.message},
    )
    db.commit()
    return NegotiationService.to_out(negotiation)


# --------------------------------------------------------------------------- #
# Agreements
# --------------------------------------------------------------------------- #
@agreements_router.post("", response_model=AgreementOut, status_code=201)
def create_agreement(
    payload: AgreementCreate,
    db: DbSession,
    user: CurrentUser,
    request: Request,
    response: Response,
):
    try:
        agreement, created = AgreementService.create(
            db,
            user,
            negotiation_id=payload.negotiation_id,
            note=payload.note,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    if not created:
        response.status_code = 200
    else:
        record_audit(
            db,
            action="agreement_created",
            user=user,
            entity_type="procurement_agreement",
            entity_id=agreement.id,
            request=request,
            metadata={
                "agreement_code": agreement.agreement_code,
                "negotiation_id": agreement.negotiation_id,
                "accepted_proposal_id": agreement.accepted_proposal_id,
            },
        )
        db.commit()
    return AgreementService.to_out(agreement)


@agreements_router.get("/mine", response_model=AgreementListResponse)
def list_my_agreements(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    status: Optional[str] = Query(default=None, max_length=32),
):
    try:
        total, items, counts = AgreementService.list_mine(
            db,
            user,
            page=pagination.page,
            page_size=pagination.page_size,
            status=status,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return AgreementListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[AgreementService.to_out(item) for item in items],
        status_counts=counts,
    )


@agreements_router.get("/incoming", response_model=AgreementListResponse)
def list_incoming_agreements(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    status: Optional[str] = Query(default=None, max_length=32),
):
    try:
        total, items, counts = AgreementService.list_incoming(
            db,
            user,
            page=pagination.page,
            page_size=pagination.page_size,
            status=status,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return AgreementListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[AgreementService.to_out(item) for item in items],
        status_counts=counts,
    )


@agreements_router.get("/{agreement_id}", response_model=AgreementOut)
def get_agreement(agreement_id: int, db: DbSession, user: CurrentUser):
    try:
        agreement = AgreementService.get(db, user, agreement_id)
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return AgreementService.to_out(agreement)


@agreements_router.get(
    "/{agreement_id}/history", response_model=AgreementHistoryResponse
)
def get_agreement_history(agreement_id: int, db: DbSession, user: CurrentUser):
    try:
        events = AgreementService.history(db, user, agreement_id)
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
    ) as exc:
        raise _handle(exc) from exc
    return AgreementHistoryResponse(
        agreement_id=agreement_id,
        total=len(events),
        items=[AgreementService.event_out(event) for event in events],
    )


@agreements_router.patch("/{agreement_id}/status", response_model=AgreementOut)
def update_agreement_status(
    agreement_id: int,
    payload: AgreementStatusUpdate,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        agreement = AgreementService.update_status(
            db,
            user,
            agreement_id,
            target_status=payload.status,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (
        NegotiationInvalidError,
        NegotiationNotFoundError,
        NegotiationPermissionError,
        NegotiationConflictError,
    ) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="agreement_status_changed",
        user=user,
        entity_type="procurement_agreement",
        entity_id=agreement.id,
        request=request,
        metadata={"status": payload.status, "reason": payload.reason or payload.message},
    )
    db.commit()
    return AgreementService.to_out(agreement)
