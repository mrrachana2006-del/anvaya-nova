"""Stage 6.5 — farmer enquiries and industry responses."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response

from backend.app.core.audit import record_audit
from backend.app.core.deps import CurrentUser, DbSession, Pagination
from backend.app.schemas.enquiries import (
    EnquiryActionRequest,
    EnquiryCreate,
    EnquiryHistoryResponse,
    EnquiryListResponse,
    EnquiryOut,
)
from backend.app.services.enquiries_service import (
    EnquiryConflictError,
    EnquiryInvalidError,
    EnquiryNotFoundError,
    EnquiryPermissionError,
    EnquiryService,
)

router = APIRouter(prefix="/enquiries", tags=["Enquiries"])


def _not_found(message: str = "Enquiry not found.") -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": message})


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=400, detail={"code": "invalid_enquiry", "message": message}
    )


def _conflict(message: str) -> HTTPException:
    return HTTPException(
        status_code=409, detail={"code": "enquiry_conflict", "message": message}
    )


def _forbidden(message: str) -> HTTPException:
    return HTTPException(
        status_code=403, detail={"code": "insufficient_role", "message": message}
    )


def _handle(exc: Exception) -> HTTPException:
    if isinstance(exc, EnquiryNotFoundError):
        return _not_found(str(exc))
    if isinstance(exc, EnquiryPermissionError):
        return _forbidden(str(exc))
    if isinstance(exc, EnquiryConflictError):
        return _conflict(str(exc))
    return _invalid(str(exc))


# --------------------------------------------------------------------------- #
# Creation (literal paths are declared before /{enquiry_id})
# --------------------------------------------------------------------------- #
@router.post("", response_model=EnquiryOut, status_code=201)
def create_enquiry(
    payload: EnquiryCreate,
    db: DbSession,
    user: CurrentUser,
    request: Request,
    response: Response,
):
    try:
        enquiry, created = EnquiryService.create(
            db,
            user,
            listing_code=payload.listing_code,
            requirement_id=payload.requirement_id,
            message=payload.message,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError) as exc:
        raise _handle(exc) from exc
    if not created:
        # Repeating an identical live submission is idempotent.
        response.status_code = 200
    else:
        record_audit(
            db,
            action="enquiry_created",
            user=user,
            entity_type="industry_enquiry",
            entity_id=enquiry.id,
            request=request,
            metadata={
                "enquiry_code": enquiry.enquiry_code,
                "listing_code": enquiry.listing_code,
                "requirement_id": enquiry.requirement_id,
                "industry_id": enquiry.industry_id,
            },
        )
        db.commit()
    return EnquiryService.to_out(enquiry)


# --------------------------------------------------------------------------- #
# Scoped lists
# --------------------------------------------------------------------------- #
@router.get("/mine", response_model=EnquiryListResponse)
def list_my_enquiries(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    status: Optional[str] = Query(default=None, max_length=32),
    crop_id: Optional[str] = Query(default=None, max_length=64),
):
    try:
        total, items, counts = EnquiryService.list_mine(
            db,
            user,
            page=pagination.page,
            page_size=pagination.page_size,
            status=status,
            crop_id=crop_id,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError) as exc:
        raise _handle(exc) from exc
    return EnquiryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[EnquiryService.to_out(item) for item in items],
        status_counts=counts,
    )


@router.get("/incoming", response_model=EnquiryListResponse)
def list_incoming_enquiries(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    status: Optional[str] = Query(default=None, max_length=32),
    crop_id: Optional[str] = Query(default=None, max_length=64),
):
    try:
        total, items, counts = EnquiryService.list_incoming(
            db,
            user,
            page=pagination.page,
            page_size=pagination.page_size,
            status=status,
            crop_id=crop_id,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError) as exc:
        raise _handle(exc) from exc
    return EnquiryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[EnquiryService.to_out(item) for item in items],
        status_counts=counts,
    )


@router.get("/{enquiry_id}", response_model=EnquiryOut)
def get_enquiry(enquiry_id: int, db: DbSession, user: CurrentUser):
    try:
        enquiry = EnquiryService.get(db, user, enquiry_id)
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError) as exc:
        raise _handle(exc) from exc
    return EnquiryService.to_out(enquiry)


@router.get("/{enquiry_id}/events", response_model=EnquiryHistoryResponse)
def get_enquiry_history(enquiry_id: int, db: DbSession, user: CurrentUser):
    try:
        events = EnquiryService.history(db, user, enquiry_id)
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError) as exc:
        raise _handle(exc) from exc
    return EnquiryHistoryResponse(
        enquiry_id=enquiry_id,
        total=len(events),
        items=[EnquiryService.event_out(event) for event in events],
    )


# --------------------------------------------------------------------------- #
# Lifecycle actions
# --------------------------------------------------------------------------- #
@router.post("/{enquiry_id}/withdraw", response_model=EnquiryOut)
def withdraw_enquiry(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.withdraw(
            db,
            user,
            enquiry_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_withdrawn",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
        metadata={"status": enquiry.status.value if hasattr(enquiry.status, "value") else enquiry.status},
    )
    db.commit()
    return EnquiryService.to_out(enquiry)


@router.post("/{enquiry_id}/review", response_model=EnquiryOut)
def review_enquiry(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.review(
            db,
            user,
            enquiry_id,
            expected_version=payload.expected_version,
            message=payload.message,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_review_started",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
    )
    db.commit()
    return EnquiryService.to_out(enquiry)


@router.post("/{enquiry_id}/request-information", response_model=EnquiryOut)
def request_enquiry_information(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.request_information(
            db,
            user,
            enquiry_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_information_requested",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
    )
    db.commit()
    return EnquiryService.to_out(enquiry)


@router.post("/{enquiry_id}/respond", response_model=EnquiryOut)
def respond_to_enquiry(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.respond(
            db,
            user,
            enquiry_id,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_responded",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
    )
    db.commit()
    return EnquiryService.to_out(enquiry)


@router.post("/{enquiry_id}/accept", response_model=EnquiryOut)
def accept_enquiry(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.accept(
            db,
            user,
            enquiry_id,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_accepted",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
    )
    db.commit()
    return EnquiryService.to_out(enquiry)


@router.post("/{enquiry_id}/reject", response_model=EnquiryOut)
def reject_enquiry(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.reject(
            db,
            user,
            enquiry_id,
            reason=payload.reason,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_rejected",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
    )
    db.commit()
    return EnquiryService.to_out(enquiry)


@router.post("/{enquiry_id}/information", response_model=EnquiryOut)
def provide_enquiry_information(
    enquiry_id: int,
    payload: EnquiryActionRequest,
    db: DbSession,
    user: CurrentUser,
    request: Request,
):
    try:
        enquiry = EnquiryService.provide_information(
            db,
            user,
            enquiry_id,
            message=payload.message,
            expected_version=payload.expected_version,
        )
    except (EnquiryInvalidError, EnquiryNotFoundError, EnquiryPermissionError, EnquiryConflictError) as exc:
        raise _handle(exc) from exc
    record_audit(
        db,
        action="enquiry_information_provided",
        user=user,
        entity_type="industry_enquiry",
        entity_id=enquiry.id,
        request=request,
    )
    db.commit()
    return EnquiryService.to_out(enquiry)
