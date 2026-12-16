"""Industry discovery, requirements, matching and admin verification (Phase B)."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from backend.app.core.audit import record_audit
from backend.app.core.deps import (
    AdminUser,
    ApprovedBuyerUser,
    CurrentUser,
    DbSession,
    FarmerUser,
    OptionalUser,
    Pagination,
)
from backend.app.schemas.industries import (
    ContactDetailsOut,
    IndustryCreate,
    IndustryListResponse,
    IndustryOut,
    IndustryRequirementCreate,
    IndustryRequirementHistoryResponse,
    IndustryRequirementListResponse,
    IndustryRequirementOut,
    IndustryRequirementUpdate,
    IndustryUpdate,
    IndustryVerificationEventListResponse,
    IndustryVerificationHistoryResponse,
    MatchRequest,
    MatchResult,
    ReinstateIndustryRequest,
    RequirementMatchListResponse,
    RequirementTransitionRequest,
    SuspendIndustryRequest,
    VerificationDecision,
)
from backend.app.database.domain.enums import UserRole
from backend.app.schemas.product_discovery import (
    ProductDiscoveryRequest,
    ProductDiscoveryResponse,
)
from backend.app.services.industries_service import (
    IndustryInvalidError,
    IndustryNotFoundError,
    IndustryRequirementConflictError,
    IndustryService,
    MatchingService,
    RequirementService,
    _buyer_id_for_user,
    _requirement_current,
    workflow_state,
)
from backend.app.services.product_discovery_service import (
    ProductDiscoveryInvalidError,
    ProductDiscoveryNotFoundError,
    ProductDiscoveryService,
)

router = APIRouter(prefix="/industries", tags=["Industries"])


def _not_found(message: str = "Industry not found.") -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": message})


def _invalid(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail={"code": "invalid_industry", "message": message})


def _conflict(message: str) -> HTTPException:
    return HTTPException(status_code=409, detail={"code": "requirement_conflict", "message": message})


def _farmer_id(db: DbSession, user) -> int:
    from backend.app.database.domain.identity import FarmerProfile

    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == user.id).first()
    if profile is None:
        raise _invalid("Farmer profile not found.")
    return profile.id


# --------------------------------------------------------------------------- #
# Product discovery (Stage 2.2 — literal path declared before /{industry_id})
# --------------------------------------------------------------------------- #
@router.get(
    "/product-discovery/{product_id}",
    response_model=ProductDiscoveryResponse,
)
def get_product_discovery(
    product_id: str,
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    crop_id: Optional[str] = Query(default=None, max_length=64),
    state: Optional[str] = Query(default=None, max_length=64),
    district: Optional[str] = Query(default=None, max_length=64),
    category: Optional[str] = Query(default=None, max_length=32),
    search: Optional[str] = Query(default=None, max_length=120),
    sort_by: str = Query(
        default="industry_name",
        pattern="^(industry_name|state|district|category)$",
    ),
):
    """Authenticated product discovery with strict eligibility gates."""
    try:
        request = ProductDiscoveryRequest(
            crop_id=crop_id,
            state=state,
            district=district,
            category=category,
            search=search,
            sort_by=sort_by,
            page=pagination.page,
            page_size=pagination.page_size,
        )
        return ProductDiscoveryService.discover(db, product_id, request)
    except ProductDiscoveryNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "product_not_found", "message": str(exc)},
        ) from exc
    except ProductDiscoveryInvalidError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


# --------------------------------------------------------------------------- #
# Farmer matching (literal paths declared before /{industry_id})
# --------------------------------------------------------------------------- #
@router.post("/match", response_model=List[MatchResult])
def match_industries(payload: MatchRequest, db: DbSession, user: FarmerUser):
    try:
        resolved = MatchingService.resolve_request(db, _farmer_id(db, user), payload)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    return MatchingService.match(db, resolved)


@router.post("/match/listing/{listing_code}", response_model=List[MatchResult])
def match_listing(listing_code: str, db: DbSession, user: FarmerUser):
    payload = MatchRequest(listing_code=listing_code)
    try:
        resolved = MatchingService.resolve_request(db, _farmer_id(db, user), payload)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    return MatchingService.match(db, resolved)


# --------------------------------------------------------------------------- #
# Owner listing (static path before /{industry_id})
# --------------------------------------------------------------------------- #
@router.get("/mine/list", response_model=IndustryListResponse)
def list_my_industries(db: DbSession, user: ApprovedBuyerUser, pagination: Pagination):
    total, items = IndustryService.list_mine(
        db, user.id, pagination.page, pagination.page_size
    )
    return IndustryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[IndustryService.to_out(item, include_contact=True) for item in items],
    )


@router.post("", response_model=IndustryOut, status_code=201)
def create_industry(payload: IndustryCreate, db: DbSession, user: ApprovedBuyerUser, request: Request):
    try:
        industry = IndustryService.create(db, user.id, payload)
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_created",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
        metadata={"industry_name": industry.industry_name},
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


# --------------------------------------------------------------------------- #
# Admin verification (static path before /{industry_id})
# --------------------------------------------------------------------------- #
@router.get("/admin/pending", response_model=IndustryListResponse)
def list_pending_industries(db: DbSession, user: AdminUser, pagination: Pagination):
    total, items = IndustryService.list_pending(
        db, pagination.page, pagination.page_size
    )
    return IndustryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[IndustryService.to_out(item, include_contact=True) for item in items],
    )


@router.get("/admin/history", response_model=IndustryVerificationEventListResponse)
def list_verification_history(
    db: DbSession,
    user: AdminUser,
    pagination: Pagination,
    industry_id: Optional[int] = None,
):
    total, items = IndustryService.list_history(
        db,
        pagination.page,
        pagination.page_size,
        industry_id=industry_id,
    )
    return IndustryVerificationEventListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[IndustryService.event_out(event) for event in items],
    )


@router.post("/{industry_id}/submit-review", response_model=IndustryOut)
def submit_industry_review(
    industry_id: int, db: DbSession, user: CurrentUser, request: Request
):
    try:
        industry = IndustryService.submit_review(db, user, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_submitted_for_review",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
        metadata={"workflow_state": workflow_state(industry)},
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


@router.get(
    "/{industry_id}/verification-history",
    response_model=IndustryVerificationHistoryResponse,
)
def get_industry_verification_history(
    industry_id: int, db: DbSession, user: CurrentUser
):
    role = getattr(getattr(user, "role", None), "value", getattr(user, "role", None))
    try:
        if role == UserRole.ADMIN.value:
            IndustryService.get(db, industry_id)
        else:
            IndustryService.get_for_owner(db, user.id, industry_id)
        events = IndustryService.get_history(db, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return IndustryVerificationHistoryResponse(
        industry_id=industry_id,
        total=len(events),
        items=[IndustryService.event_out(event) for event in events],
    )


@router.post("/{industry_id}/verify", response_model=IndustryOut)
def verify_industry(
    industry_id: int,
    approved: bool,
    db: DbSession,
    user: AdminUser,
    request: Request,
    decision: Optional[VerificationDecision] = None,
):
    try:
        industry = IndustryService.verify(
            db, industry_id, approved, actor=user, decision=decision
        )
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_verified" if approved else "industry_rejected",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
        metadata={
            "verification": industry.verification.value,
            "workflow_state": workflow_state(industry),
            "evidence_type": decision.evidence_type if decision else None,
            "evidence_reference": decision.evidence_reference if decision else None,
        },
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


@router.post("/{industry_id}/suspend", response_model=IndustryOut)
def suspend_industry(
    industry_id: int,
    payload: SuspendIndustryRequest,
    db: DbSession,
    user: AdminUser,
    request: Request,
):
    try:
        industry = IndustryService.suspend(
            db, user, industry_id, payload.reason, payload.notes
        )
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_suspended",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
        metadata={"reason": payload.reason},
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


@router.post("/{industry_id}/reinstate", response_model=IndustryOut)
def reinstate_industry(
    industry_id: int,
    payload: ReinstateIndustryRequest,
    db: DbSession,
    user: AdminUser,
    request: Request,
):
    try:
        industry = IndustryService.reinstate(
            db, user, industry_id, payload.reason, payload.notes
        )
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_reinstated",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
        metadata={"workflow_state": workflow_state(industry)},
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


@router.post("/{industry_id}/admin-deactivate", response_model=IndustryOut)
def admin_deactivate_industry(industry_id: int, db: DbSession, user: AdminUser, request: Request):
    try:
        industry = IndustryService.get(db, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    industry.is_active = False
    record_audit(
        db,
        action="industry_deactivated_by_admin",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
    )
    db.commit()
    db.refresh(industry)
    return IndustryService.to_out(industry, include_contact=True)


# --------------------------------------------------------------------------- #
# Requirements — owner management and lifecycle (Stage 6.2)
# --------------------------------------------------------------------------- #
@router.get("/requirements/mine", response_model=IndustryRequirementListResponse)
def list_my_requirements(
    db: DbSession, user: ApprovedBuyerUser, pagination: Pagination
):
    RequirementService.expire_due(db)
    total, items = RequirementService.list_mine(
        db, user.id, pagination.page, pagination.page_size
    )
    return IndustryRequirementListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[IndustryService.requirement_out(item) for item in items],
    )


@router.get("/requirements/admin/all", response_model=IndustryRequirementListResponse)
def list_all_requirements(
    db: DbSession,
    user: AdminUser,
    pagination: Pagination,
    status: Optional[str] = None,
    industry_id: Optional[int] = None,
):
    RequirementService.expire_due(db)
    total, items = RequirementService.list_admin(
        db,
        pagination.page,
        pagination.page_size,
        status=status,
        industry_id=industry_id,
    )
    return IndustryRequirementListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[IndustryService.requirement_out(item) for item in items],
    )


@router.get(
    "/requirements/{requirement_id}/matches",
    response_model=RequirementMatchListResponse,
)
def match_requirement_listings(
    requirement_id: int,
    db: DbSession,
    user: CurrentUser,
    state: Optional[str] = Query(default=None, max_length=64),
    district: Optional[str] = Query(default=None, max_length=64),
    min_quantity_kg: Optional[float] = Query(default=None, ge=0),
    grade: Optional[str] = Query(default=None, max_length=12),
    sort_by: str = Query(default="score", pattern="^(score|distance)$"),
    eligible_only: bool = False,
    min_score: Optional[float] = Query(default=None, ge=0, le=100),
):
    """Industry-side matching: published listings for one procurement requirement."""
    try:
        return MatchingService.match_requirement_listings(
            db,
            user,
            requirement_id,
            state=state,
            district=district,
            min_quantity_kg=min_quantity_kg,
            grade=grade,
            sort_by=sort_by,
            eligible_only=eligible_only,
            min_score=min_score,
        )
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc


@router.get("/requirements/{requirement_id}", response_model=IndustryRequirementOut)
def get_requirement(requirement_id: int, db: DbSession, user: OptionalUser):
    RequirementService.expire_due(db)
    try:
        requirement = RequirementService.get_for_read(db, requirement_id, user)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return IndustryService.requirement_out(requirement)


@router.get(
    "/requirements/{requirement_id}/history",
    response_model=IndustryRequirementHistoryResponse,
)
def get_requirement_history(
    requirement_id: int, db: DbSession, user: CurrentUser
):
    role = getattr(getattr(user, "role", None), "value", getattr(user, "role", None))
    try:
        if role == UserRole.ADMIN.value:
            requirement = RequirementService.get_for_read(db, requirement_id, user)
        else:
            requirement, _industry = RequirementService._owned(
                db, user.id, requirement_id
            )
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    events = RequirementService.get_history(db, requirement.id)
    return IndustryRequirementHistoryResponse(
        requirement_id=requirement.id,
        total=len(events),
        items=[RequirementService.event_out(event) for event in events],
    )


@router.patch("/requirements/{requirement_id}", response_model=IndustryRequirementOut)
def update_requirement(
    requirement_id: int,
    payload: IndustryRequirementUpdate,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request,
):
    try:
        requirement = RequirementService.update(db, user.id, requirement_id, payload)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryRequirementConflictError as exc:
        raise _conflict(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_requirement_updated",
        user=user,
        entity_type="industry_requirement",
        entity_id=requirement.id,
        request=request,
        metadata={"status": requirement.status.value if hasattr(requirement.status, "value") else requirement.status},
    )
    db.commit()
    return IndustryService.requirement_out(requirement)


def _transition_response(db: DbSession, user, request: Request, action: str, callback):
    try:
        requirement = callback()
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryRequirementConflictError as exc:
        raise _conflict(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action=action,
        user=user,
        entity_type="industry_requirement",
        entity_id=requirement.id,
        request=request,
        metadata={
            "status": requirement.status.value
            if hasattr(requirement.status, "value")
            else requirement.status
        },
    )
    db.commit()
    return IndustryService.requirement_out(requirement)


@router.post(
    "/requirements/{requirement_id}/publish", response_model=IndustryRequirementOut
)
def publish_requirement(
    requirement_id: int,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request,
    payload: Optional[RequirementTransitionRequest] = None,
):
    return _transition_response(
        db,
        user,
        request,
        "industry_requirement_published",
        lambda: RequirementService.publish(db, user.id, requirement_id, payload),
    )


@router.post(
    "/requirements/{requirement_id}/pause", response_model=IndustryRequirementOut
)
def pause_requirement(
    requirement_id: int,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request,
    payload: Optional[RequirementTransitionRequest] = None,
):
    return _transition_response(
        db,
        user,
        request,
        "industry_requirement_paused",
        lambda: RequirementService.pause(db, user.id, requirement_id, payload),
    )


@router.post(
    "/requirements/{requirement_id}/resume", response_model=IndustryRequirementOut
)
def resume_requirement(
    requirement_id: int,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request,
    payload: Optional[RequirementTransitionRequest] = None,
):
    return _transition_response(
        db,
        user,
        request,
        "industry_requirement_resumed",
        lambda: RequirementService.resume(db, user.id, requirement_id, payload),
    )


@router.post(
    "/requirements/{requirement_id}/close", response_model=IndustryRequirementOut
)
def close_requirement(
    requirement_id: int,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request,
    payload: Optional[RequirementTransitionRequest] = None,
):
    return _transition_response(
        db,
        user,
        request,
        "industry_requirement_closed",
        lambda: RequirementService.close(db, user.id, requirement_id, payload),
    )


@router.post("/requirements/{requirement_id}/deactivate", response_model=IndustryRequirementOut)
def deactivate_requirement(
    requirement_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request
):
    return _transition_response(
        db,
        user,
        request,
        "industry_requirement_deactivated",
        lambda: RequirementService.deactivate(db, user.id, requirement_id),
    )


# --------------------------------------------------------------------------- #
# Public directory
# --------------------------------------------------------------------------- #
@router.get("", response_model=IndustryListResponse)
def list_industries(
    db: DbSession,
    pagination: Pagination,
    crop_id: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    verified_only: bool = False,
    search: Optional[str] = Query(default=None, max_length=120),
):
    total, items = IndustryService.list_public(
        db,
        pagination.page,
        pagination.page_size,
        crop_id,
        state,
        district,
        category,
        verified_only,
        search,
    )
    return IndustryListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[IndustryService.to_out(item) for item in items],
    )


@router.get("/{industry_id}", response_model=IndustryOut)
def get_industry(industry_id: int, db: DbSession):
    try:
        industry = IndustryService.get(db, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return IndustryService.to_out(industry)


@router.get("/{industry_id}/contact", response_model=ContactDetailsOut)
def get_industry_contact(industry_id: int, db: DbSession):
    try:
        industry = IndustryService.get(db, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return IndustryService.contact(industry)


@router.patch("/{industry_id}", response_model=IndustryOut)
def update_industry(
    industry_id: int, payload: IndustryUpdate, db: DbSession, user: ApprovedBuyerUser, request: Request
):
    try:
        industry = IndustryService.update(db, user.id, industry_id, payload)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_updated",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
        metadata={"fields": [k for k, v in payload.model_dump().items() if v is not None]},
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


@router.post("/{industry_id}/deactivate", response_model=IndustryOut)
def deactivate_industry(industry_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request):
    try:
        industry = IndustryService.deactivate(db, user.id, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    record_audit(
        db,
        action="industry_deactivated",
        user=user,
        entity_type="industry",
        entity_id=industry.id,
        request=request,
    )
    db.commit()
    return IndustryService.to_out(industry, include_contact=True)


@router.get(
    "/{industry_id}/requirements",
    response_model=List[IndustryRequirementOut],
)
def list_requirements(
    industry_id: int, db: DbSession, user: OptionalUser
):
    # Persist any deadline that has elapsed before answering so the response can
    # never advertise an opportunity the server already considers expired.
    RequirementService.expire_due(db)
    try:
        industry = IndustryService.get(db, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc

    is_owner = False
    role = getattr(getattr(user, "role", None), "value", getattr(user, "role", None))
    if user is not None and role == UserRole.BUYER.value:
        buyer_id = _buyer_id_for_user(db, user.id)
        is_owner = buyer_id is not None and industry.buyer_id == buyer_id

    # Admins and the owning organisation can see every lifecycle state. Anonymous
    # and unrelated callers only see eligible, currently-live opportunities.
    visible = [
        req
        for req in (industry.requirements or [])
        if (role == UserRole.ADMIN.value or is_owner or _requirement_current(req))
    ]
    return [IndustryService.requirement_out(req) for req in visible]


@router.post("/{industry_id}/requirements", response_model=IndustryRequirementOut, status_code=201)
def create_requirement(
    industry_id: int,
    payload: IndustryRequirementCreate,
    db: DbSession,
    user: ApprovedBuyerUser,
    request: Request,
):
    try:
        requirement = RequirementService.create(db, user.id, industry_id, payload)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_requirement_created",
        user=user,
        entity_type="industry_requirement",
        entity_id=requirement.id,
        request=request,
        metadata={"industry_id": industry_id, "crop_id": requirement.crop_id},
    )
    db.commit()
    return IndustryService.requirement_out(requirement)
