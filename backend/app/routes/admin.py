"""Administrator-only buyer verification routes."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from backend.app.core.audit import record_audit
from backend.app.core.deps import AdminUser, DbSession, Pagination
from backend.app.database.domain.enums import VerificationStatus
from backend.app.database.domain.identity import BuyerProfile, User

router = APIRouter(prefix="/admin", tags=["Administration"])


class RejectRequest(BaseModel):
    reason: Optional[str] = None


def _buyer_view(profile: BuyerProfile, user: User) -> dict:
    return {
        "id": profile.id,
        "user_id": profile.user_id,
        "buyer_code": profile.buyer_code,
        "organization_name": profile.organization_name,
        "organization_type": profile.organization_type,
        "contact_person": profile.contact_person,
        "contact_email": profile.contact_email,
        "contact_phone": profile.contact_phone,
        "gstin": profile.gstin,
        "verification": profile.verification.value if hasattr(profile.verification, "value") else str(profile.verification),
        "is_approved": profile.is_approved,
        "approved_by": profile.approved_by,
        "approved_at": profile.approved_at.isoformat() if profile.approved_at else None,
        "rejection_reason": profile.rejection_reason,
        "user_email": user.email,
        "user_full_name": user.full_name,
        "user_is_active": user.is_active,
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
    }


@router.get("/buyers")
def list_buyers(
    db: DbSession,
    user: AdminUser,
    pagination: Pagination,
    status_filter: Optional[str] = Query(None, alias="status"),
):
    q = db.query(BuyerProfile).join(User, User.id == BuyerProfile.user_id)
    if status_filter == "pending":
        q = q.filter(BuyerProfile.is_approved.is_(False), BuyerProfile.rejection_reason.is_(None))
    elif status_filter == "approved":
        q = q.filter(BuyerProfile.is_approved.is_(True))
    elif status_filter == "rejected":
        q = q.filter(BuyerProfile.rejection_reason.isnot(None))
    total = q.count()
    profiles = (
        q.options(joinedload(BuyerProfile.user))
        .order_by(BuyerProfile.created_at.desc(), BuyerProfile.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
        .all()
    )
    result = [_buyer_view(p, p.user) for p in profiles]
    return {
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "buyers": result,
    }


@router.get("/buyers/{buyer_id}")
def get_buyer(buyer_id: int, db: DbSession, user: AdminUser):
    profile = db.get(BuyerProfile, buyer_id)
    if profile is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Buyer not found."})
    u = db.get(User, profile.user_id)
    return _buyer_view(profile, u)


@router.post("/buyers/{buyer_id}/approve")
def approve_buyer(buyer_id: int, db: DbSession, user: AdminUser, request: Request):
    profile = db.get(BuyerProfile, buyer_id)
    if profile is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Buyer not found."})
    if profile.user_id == user.id:
        raise HTTPException(status_code=403, detail={"code": "self_approval", "message": "Administrators cannot approve themselves."})
    profile.is_approved = True
    profile.verification = VerificationStatus.VERIFIED
    profile.approved_by = user.id
    profile.approved_at = datetime.now(timezone.utc)
    profile.rejection_reason = None
    db.commit()
    db.refresh(profile)
    u = db.get(User, profile.user_id)
    record_audit(db, action="buyer_approved", user=user, entity_type="buyer_profile", entity_id=profile.id,
                 request=request, metadata={"buyer_code": profile.buyer_code})
    db.commit()
    return _buyer_view(profile, u)


@router.post("/buyers/{buyer_id}/reject")
def reject_buyer(buyer_id: int, payload: RejectRequest, db: DbSession, user: AdminUser, request: Request):
    profile = db.get(BuyerProfile, buyer_id)
    if profile is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Buyer not found."})
    if profile.user_id == user.id:
        raise HTTPException(status_code=403, detail={"code": "self_rejection", "message": "Administrators cannot reject themselves."})
    profile.is_approved = False
    profile.verification = VerificationStatus.REJECTED
    profile.rejection_reason = (payload.reason or "").strip() or None
    profile.approved_by = user.id
    profile.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    u = db.get(User, profile.user_id)
    record_audit(db, action="buyer_rejected", user=user, entity_type="buyer_profile", entity_id=profile.id,
                 request=request, metadata={"buyer_code": profile.buyer_code, "reason": profile.rejection_reason})
    db.commit()
    return _buyer_view(profile, u)


@router.get("/dashboard")
def get_admin_dashboard(db: DbSession, user: AdminUser):
    """Stage 6.7 — persisted-record metrics for the administration workspace."""
    from backend.app.services.dashboard_service import DashboardService

    return DashboardService.admin_summary(db, user.id)