"""Industry discovery, requirements, matching and admin verification (Phase B)."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from backend.app.core.audit import record_audit
from backend.app.core.deps import AdminUser, ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.industries import (
    ContactDetailsOut,
    IndustryCreate,
    IndustryListResponse,
    IndustryOut,
    IndustryRequirementCreate,
    IndustryRequirementOut,
    IndustryRequirementUpdate,
    IndustryUpdate,
    MatchRequest,
    MatchResult,
)
from backend.app.services.industries_service import (
    IndustryInvalidError,
    IndustryNotFoundError,
    IndustryService,
    MatchingService,
    RequirementService,
)

router = APIRouter(prefix="/industries", tags=["Industries"])


def _not_found(message: str = "Industry not found.") -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": message})


def _invalid(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail={"code": "invalid_industry", "message": message})


def _farmer_id(db: DbSession, user) -> int:
    from backend.app.database.domain.identity import FarmerProfile

    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == user.id).first()
    if profile is None:
        raise _invalid("Farmer profile not found.")
    return profile.id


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
@router.get("/mine/list", response_model=List[IndustryOut])
def list_my_industries(db: DbSession, user: ApprovedBuyerUser):
    return [
        IndustryService.to_out(item, include_contact=True)
        for item in IndustryService.list_mine(db, user.id)
    ]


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
@router.get("/admin/pending", response_model=List[IndustryOut])
def list_pending_industries(db: DbSession, user: AdminUser):
    return [
        IndustryService.to_out(item, include_contact=True) for item in IndustryService.list_pending(db)
    ]


@router.post("/{industry_id}/verify", response_model=IndustryOut)
def verify_industry(
    industry_id: int, approved: bool, db: DbSession, user: AdminUser, request: Request
):
    try:
        industry = IndustryService.verify(db, industry_id, approved)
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
        metadata={"verification": industry.verification.value},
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
# Requirements
# --------------------------------------------------------------------------- #
@router.get("/requirements/{requirement_id}", response_model=IndustryRequirementOut)
def get_requirement(requirement_id: int, db: DbSession):
    from backend.app.database.domain.identity import IndustryRequirement

    requirement = db.query(IndustryRequirement).filter(IndustryRequirement.id == requirement_id).first()
    if requirement is None:
        raise _not_found("Requirement not found.")
    return IndustryService.requirement_out(requirement)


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
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_requirement_updated",
        user=user,
        entity_type="industry_requirement",
        entity_id=requirement.id,
        request=request,
        metadata={"is_active": requirement.is_active},
    )
    db.commit()
    return IndustryService.requirement_out(requirement)


@router.post("/requirements/{requirement_id}/deactivate", response_model=IndustryRequirementOut)
def deactivate_requirement(
    requirement_id: int, db: DbSession, user: ApprovedBuyerUser, request: Request
):
    try:
        requirement = RequirementService.deactivate(db, user.id, requirement_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    except IndustryInvalidError as exc:
        raise _invalid(str(exc)) from exc
    record_audit(
        db,
        action="industry_requirement_deactivated",
        user=user,
        entity_type="industry_requirement",
        entity_id=requirement.id,
        request=request,
    )
    db.commit()
    return IndustryService.requirement_out(requirement)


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


@router.get("/{industry_id}/requirements", response_model=List[IndustryRequirementOut])
def list_requirements(industry_id: int, db: DbSession):
    try:
        industry = IndustryService.get(db, industry_id)
    except IndustryNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return [
        IndustryService.requirement_out(req)
        for req in (industry.requirements or [])
        if req.is_active
    ]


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
