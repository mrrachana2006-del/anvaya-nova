"""Industry discovery, requirements and matching (Phase B).

No industry data is invented here: rows come from buyer registrations or from
explicitly-labelled demonstration records already present in the database.
"""
from __future__ import annotations

import json
import math
import re
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.base import utcnow
from backend.app.database.domain.enums import (
    AnalysisSource,
    DataOrigin,
    IndustryCategory,
    ListingStatus,
    RequirementStatus,
    UserRole,
    VerificationStatus,
)
from backend.app.database.domain.identity import (
    BuyerProfile,
    Industry,
    IndustryRequirement,
    IndustryRequirementEvent,
    IndustryVerificationEvent,
)
from backend.app.schemas.industries import (
    ContactDetailsOut,
    IndustryCreate,
    IndustryOut,
    IndustryRequirementCreate,
    IndustryRequirementEventOut,
    IndustryRequirementOut,
    IndustryRequirementUpdate,
    IndustryUpdate,
    IndustryVerificationEventOut,
    ListingMatchResult,
    MatchCriterion,
    MatchRequest,
    MatchResult,
    MatchScoreFactor,
    RequirementMatchListResponse,
    RequirementTransitionRequest,
    VerificationDecision,
    DEFAULT_MATCH_WEIGHTS,
)
from backend.app.services.listings_service import (
    FRESHNESS_TO_SCORE,
    OPEN_LISTING_STATUSES,
    OPEN_STATUS_VALUES,
    PRICE_UNIT_TO_KG,
    UNIT_TO_KG,
    _expire_due as expire_due_listings,
)
from backend.app.services.notifications_service import NotificationService

DISCLAIMER = (
    "A match is an algorithmic comparison of published requirements against your declared "
    "produce. It is not an offer, reservation or confirmed purchase. Confirm terms directly "
    "or through the procurement workflow. Quality grades may come from AI-assisted farmer "
    "assessments; they are not an independent laboratory certificate or food-safety "
    "verification."
)

CATEGORY_VALUES = {c.value for c in IndustryCategory}

# Workflow states are derived, not stored. ``VerificationStatus`` keeps its
# historical four values so existing databases never need an enum rewrite.
WORKFLOW_REGISTERED = "registered"
WORKFLOW_UNDER_REVIEW = "under_review"
WORKFLOW_VERIFIED = "verified"
WORKFLOW_REJECTED = "rejected"
WORKFLOW_SUSPENDED = "suspended"

# Stage 6.2 procurement requirement lifecycle.
REQUIREMENT_UNIT = "kg"
REQUIREMENT_PRICE_UNIT = "INR_per_kg"
REQUIREMENT_CURRENCY = "INR"
REQUIREMENT_DEFAULT_VALIDITY_DAYS = 90


class IndustryNotFoundError(LookupError):
    pass


class IndustryInvalidError(ValueError):
    pass


class IndustryRequirementConflictError(ValueError):
    """The client's optimistic-concurrency token is stale."""


def requirement_status(req: IndustryRequirement) -> str:
    """Return the stored lifecycle status as a plain string."""
    return _text(req.status)


def _requirement_status_value(value) -> str:
    return getattr(value, "value", value) or ""


def _as_utc_date(value) -> Optional[date]:
    return value.date() if hasattr(value, "date") else value


def workflow_state(industry: Industry) -> str:
    """Derive the registry workflow state from stored fields."""
    status = industry.verification
    if status == VerificationStatus.VERIFIED:
        return WORKFLOW_VERIFIED
    if status == VerificationStatus.REJECTED:
        return WORKFLOW_REJECTED
    if status == VerificationStatus.SUSPENDED:
        return WORKFLOW_SUSPENDED
    if industry.review_started_at is not None:
        return WORKFLOW_UNDER_REVIEW
    return WORKFLOW_REGISTERED


def _clean_commodities(values: Optional[Iterable[str]]) -> List[str]:
    """Normalise a commodity list while preserving order and dropping blanks."""
    if not values:
        return []
    if isinstance(values, str):
        values = values.split(",")
    cleaned: List[str] = []
    seen: set[str] = set()
    for raw in values:
        value = str(raw).strip()
        if not value or value in seen:
            continue
        seen.add(value)
        cleaned.append(value)
    return cleaned


def _commodities_text(values: Optional[Iterable[str]]) -> Optional[str]:
    cleaned = _clean_commodities(values)
    return ",".join(cleaned) if cleaned else None


def _commodities_list(value: Optional[str]) -> List[str]:
    return _clean_commodities(value)


def _iso(value):
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _text(value) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _buyer_id_for_user(db: Session, user_id: int) -> Optional[int]:
    profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()
    return profile.id if profile else None


def _requirement_current(req: IndustryRequirement, today: Optional[date] = None) -> bool:
    today = today or date.today()
    if requirement_status(req) != RequirementStatus.PUBLISHED.value:
        return False
    if not req.is_active:
        return False
    if req.valid_from and _as_utc_date(req.valid_from) > today:
        return False
    if req.valid_to and _as_utc_date(req.valid_to) < today:
        return False
    return True


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return round(2 * radius * math.asin(math.sqrt(a)), 1)


def _defect_limit(text: Optional[str]) -> Optional[float]:
    """Parse a free-text defect tolerance such as '<=10%' into a numeric percentage."""
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    return float(match.group(1)) if match else None


class IndustryService:
    @staticmethod
    def _require_buyer(db: Session, user_id: int) -> int:
        buyer_id = _buyer_id_for_user(db, user_id)
        if buyer_id is None:
            raise IndustryInvalidError("Only registered buyer accounts can own industries.")
        return buyer_id

    @staticmethod
    def _validate_commodities(db: Session, values: Optional[Iterable[str]]) -> Optional[str]:
        cleaned = _clean_commodities(values)
        if not cleaned:
            return None
        from backend.app.database.models import CropModel

        known = {
            row[0]
            for row in db.query(CropModel.crop_id)
            .filter(CropModel.crop_id.in_(cleaned))
            .all()
        }
        unknown = [crop_id for crop_id in cleaned if crop_id not in known]
        if unknown:
            raise IndustryInvalidError(
                "Unknown supported commodity: " + ", ".join(sorted(unknown))
            )
        return ",".join(cleaned)

    @staticmethod
    def create(db: Session, user_id: int, payload: IndustryCreate) -> Industry:
        buyer_id = IndustryService._require_buyer(db, user_id)
        if payload.category not in CATEGORY_VALUES:
            raise IndustryInvalidError(
                f"Unknown industry category. Allowed: {', '.join(sorted(CATEGORY_VALUES))}"
            )
        industry_name = payload.industry_name.strip()
        duplicate = (
            db.query(Industry.id)
            .filter(
                Industry.buyer_id == buyer_id,
                func.lower(Industry.industry_name) == industry_name.lower(),
            )
            .first()
        )
        if duplicate is not None:
            raise IndustryInvalidError(
                "An industry with this name already exists for your organisation."
            )
        industry = Industry(
            buyer_id=buyer_id,
            industry_name=industry_name,
            category=payload.category,
            description=payload.description,
            address_line=payload.address_line,
            city=payload.city,
            state=payload.state,
            district=payload.district,
            pin_code=payload.pin_code,
            latitude=payload.latitude,
            longitude=payload.longitude,
            annual_capacity_mt=payload.annual_capacity_mt,
            contact_person=payload.contact_person,
            contact_phone=payload.contact_phone,
            contact_email=payload.contact_email,
            website=payload.website,
            acceptable_defects=payload.acceptable_defects,
            processing_purpose=payload.processing_purpose,
            pickup_available=payload.pickup_available,
            business_registration_number=payload.business_registration_number,
            business_registration_type=payload.business_registration_type,
            gstin=payload.gstin,
            supported_commodities=IndustryService._validate_commodities(
                db, payload.supported_commodities
            ),
            processing_capacity_note=payload.processing_capacity_note,
            data_origin=DataOrigin.USER_REGISTERED,
            verification=VerificationStatus.PENDING,
            is_active=True,
        )
        db.add(industry)
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def list_public(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        crop_id: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        category: Optional[str] = None,
        verified_only: bool = False,
        search: Optional[str] = None,
    ) -> Tuple[int, List[Industry]]:
        RequirementService.expire_due(db)
        query = (
            db.query(Industry)
            .options(joinedload(Industry.requirements))
            .filter(Industry.is_active.is_(True))
        )
        if verified_only:
            query = query.filter(Industry.verification == VerificationStatus.VERIFIED)
        if state:
            query = query.filter(Industry.state.ilike(f"%{state}%"))
        if district:
            query = query.filter(Industry.district.ilike(f"%{district}%"))
        if category:
            query = query.filter(Industry.category == category)
        if search:
            query = query.filter(Industry.industry_name.ilike(f"%{search}%"))
        if crop_id:
            query = (
                query.join(IndustryRequirement, IndustryRequirement.industry_id == Industry.id)
                .filter(
                    IndustryRequirement.crop_id == crop_id,
                    IndustryRequirement.is_active.is_(True),
                    IndustryRequirement.status == RequirementStatus.PUBLISHED,
                )
                .distinct()
            )
        total = query.count()
        items = (
            query.order_by(Industry.industry_name)
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def list_mine(
        db: Session, user_id: int, page: int = 1, page_size: int = 20
    ) -> Tuple[int, List[Industry]]:
        RequirementService.expire_due(db)
        buyer_id = _buyer_id_for_user(db, user_id)
        if buyer_id is None:
            return 0, []
        query = db.query(Industry).filter(Industry.buyer_id == buyer_id)
        total = query.count()
        items = (
            query.options(joinedload(Industry.requirements))
            .order_by(Industry.industry_name.asc(), Industry.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def list_pending(
        db: Session, page: int = 1, page_size: int = 20
    ) -> Tuple[int, List[Industry]]:
        query = db.query(Industry).filter(
            Industry.verification == VerificationStatus.PENDING
        )
        total = query.count()
        items = (
            query.options(joinedload(Industry.requirements))
            .order_by(Industry.created_at.asc(), Industry.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get(db: Session, industry_id: int) -> Industry:
        industry = (
            db.query(Industry)
            .options(joinedload(Industry.requirements))
            .filter(Industry.id == industry_id)
            .first()
        )
        if industry is None:
            raise IndustryNotFoundError("Industry not found.")
        return industry

    @staticmethod
    def get_for_owner(db: Session, user_id: int, industry_id: int) -> Industry:
        industry = IndustryService.get(db, industry_id)
        buyer_id = _buyer_id_for_user(db, user_id)
        if buyer_id is None or industry.buyer_id != buyer_id:
            raise IndustryNotFoundError("Industry not found.")
        return industry

    @staticmethod
    def update(db: Session, user_id: int, industry_id: int, payload: IndustryUpdate) -> Industry:
        industry = IndustryService.get_for_owner(db, user_id, industry_id)
        if payload.category is not None and payload.category not in CATEGORY_VALUES:
            raise IndustryInvalidError(
                f"Unknown industry category. Allowed: {', '.join(sorted(CATEGORY_VALUES))}"
            )
        if payload.industry_name is not None:
            new_name = payload.industry_name.strip()
            duplicate = (
                db.query(Industry.id)
                .filter(
                    Industry.buyer_id == industry.buyer_id,
                    Industry.id != industry.id,
                    func.lower(Industry.industry_name) == new_name.lower(),
                )
                .first()
            )
            if duplicate is not None:
                raise IndustryInvalidError(
                    "Another industry with this name already exists for your organisation."
                )
            industry.industry_name = new_name
        for field in (
            "category",
            "description",
            "address_line",
            "city",
            "state",
            "district",
            "pin_code",
            "latitude",
            "longitude",
            "annual_capacity_mt",
            "contact_person",
            "contact_phone",
            "contact_email",
            "website",
            "acceptable_defects",
            "processing_purpose",
            "pickup_available",
            "business_registration_number",
            "business_registration_type",
            "gstin",
            "processing_capacity_note",
            "is_active",
        ):
            value = getattr(payload, field, None)
            if value is not None:
                setattr(industry, field, value)
        if payload.supported_commodities is not None:
            industry.supported_commodities = IndustryService._validate_commodities(
                db, payload.supported_commodities
            )
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def _actor_role(actor) -> Optional[str]:
        role = getattr(actor, "role", None)
        return getattr(role, "value", role)

    @staticmethod
    def _record_event(
        db: Session,
        industry: Industry,
        *,
        action: str,
        from_state: Optional[str],
        to_state: Optional[str],
        actor=None,
        reason: Optional[str] = None,
        evidence_type: Optional[str] = None,
        evidence_reference: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> IndustryVerificationEvent:
        event = IndustryVerificationEvent(
            industry_id=industry.id,
            action=action,
            from_state=from_state,
            to_state=to_state,
            actor_user_id=getattr(actor, "id", None),
            actor_role=IndustryService._actor_role(actor),
            reason=reason,
            evidence_type=evidence_type,
            evidence_reference=evidence_reference,
            notes=notes,
        )
        db.add(event)
        return event

    @staticmethod
    def submit_review(db: Session, actor, industry_id: int) -> Industry:
        """Move a registered/rejected facility to UNDER REVIEW.

        Owners submit their own facility; an administrator may start a review on
        behalf of a registered organisation. Repeating the action is idempotent.
        """
        role = IndustryService._actor_role(actor)
        if role == UserRole.ADMIN.value:
            industry = IndustryService.get(db, industry_id)
        else:
            industry = IndustryService.get_for_owner(db, getattr(actor, "id", 0), industry_id)
        if industry.data_origin == DataOrigin.DEMONSTRATION:
            raise IndustryInvalidError(
                "Demonstration records cannot be submitted for verification."
            )
        state = workflow_state(industry)
        if state == WORKFLOW_UNDER_REVIEW:
            return industry
        if state == WORKFLOW_VERIFIED:
            raise IndustryInvalidError("This industry is already verified.")
        if state == WORKFLOW_SUSPENDED:
            raise IndustryInvalidError(
                "A suspended industry must be reinstated before it can be reviewed again."
            )
        industry.verification = VerificationStatus.PENDING
        industry.review_started_at = utcnow()
        industry.reviewed_at = None
        industry.reviewed_by = None
        industry.suspended_at = None
        industry.verification_note = None
        IndustryService._record_event(
            db,
            industry,
            action="submitted_for_review",
            from_state=state,
            to_state=WORKFLOW_UNDER_REVIEW,
            actor=actor,
        )
        NotificationService.notify_industry_review_pending(
            db, industry, actor=actor, source="submitted"
        )
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def verify(
        db: Session,
        industry_id: int,
        approved: bool,
        actor=None,
        decision: Optional[VerificationDecision] = None,
    ) -> Industry:
        industry = IndustryService.get(db, industry_id)
        if industry.data_origin == DataOrigin.DEMONSTRATION:
            raise IndustryInvalidError(
                "Demonstration records cannot be verified as real facilities."
            )
        state = workflow_state(industry)
        if state != WORKFLOW_UNDER_REVIEW:
            raise IndustryInvalidError(
                "Only an industry under review can be approved or rejected. "
                "Submit the registration for review first."
            )
        reason = (decision.reason or "").strip() if decision else ""
        evidence_type = (decision.evidence_type or "").strip() if decision else ""
        evidence_reference = (
            (decision.evidence_reference or "").strip() if decision else ""
        )
        notes = (decision.notes or "").strip() if decision else ""
        if approved and not evidence_reference:
            raise IndustryInvalidError(
                "Verification evidence is required before approving an industry."
            )
        if not approved and not reason:
            raise IndustryInvalidError("A rejection reason is required.")

        industry.verification = (
            VerificationStatus.VERIFIED if approved else VerificationStatus.REJECTED
        )
        industry.reviewed_at = utcnow()
        industry.reviewed_by = getattr(actor, "id", None)
        industry.verification_note = reason or notes or None
        if not approved:
            industry.suspended_at = None
        IndustryService._record_event(
            db,
            industry,
            action="approved" if approved else "rejected",
            from_state=WORKFLOW_UNDER_REVIEW,
            to_state=WORKFLOW_VERIFIED if approved else WORKFLOW_REJECTED,
            actor=actor,
            reason=reason or None,
            evidence_type=evidence_type or None,
            evidence_reference=evidence_reference or None,
            notes=notes or None,
        )
        NotificationService.notify_industry_decision(
            db,
            industry,
            actor=actor,
            decision=industry.verification.value,
            reason=reason or notes or None,
        )
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def suspend(
        db: Session, actor, industry_id: int, reason: str, notes: Optional[str] = None
    ) -> Industry:
        industry = IndustryService.get(db, industry_id)
        if industry.data_origin == DataOrigin.DEMONSTRATION:
            raise IndustryInvalidError("Demonstration records cannot be suspended.")
        state = workflow_state(industry)
        if state == WORKFLOW_SUSPENDED:
            return industry
        industry.verification = VerificationStatus.SUSPENDED
        industry.suspended_at = utcnow()
        industry.reviewed_at = utcnow()
        industry.reviewed_by = getattr(actor, "id", None)
        industry.verification_note = reason
        # Published opportunities must not silently become valid again when the
        # facility is reinstated. Suspension pauses them; reinstatement never
        # re-publishes them automatically.
        RequirementService.pause_for_industry(
            db, industry, actor, reason=f"Industry suspended: {reason}"
        )
        IndustryService._record_event(
            db,
            industry,
            action="suspended",
            from_state=state,
            to_state=WORKFLOW_SUSPENDED,
            actor=actor,
            reason=reason,
            notes=notes,
        )
        NotificationService.notify_industry_decision(
            db,
            industry,
            actor=actor,
            decision=industry.verification.value,
            reason=reason,
        )
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def reinstate(
        db: Session, actor, industry_id: int, reason: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Industry:
        """Return a suspended industry to UNDER REVIEW; it is never auto-verified."""
        industry = IndustryService.get(db, industry_id)
        state = workflow_state(industry)
        if state != WORKFLOW_SUSPENDED:
            raise IndustryInvalidError("Only a suspended industry can be reinstated.")
        industry.verification = VerificationStatus.PENDING
        industry.suspended_at = None
        industry.review_started_at = utcnow()
        industry.reviewed_at = None
        industry.reviewed_by = None
        industry.verification_note = reason or None
        IndustryService._record_event(
            db,
            industry,
            action="reinstated",
            from_state=WORKFLOW_SUSPENDED,
            to_state=WORKFLOW_UNDER_REVIEW,
            actor=actor,
            reason=reason,
            notes=notes,
        )
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def deactivate(db: Session, user_id: int, industry_id: int) -> Industry:
        industry = IndustryService.get_for_owner(db, user_id, industry_id)
        industry.is_active = False
        db.commit()
        db.refresh(industry)
        return industry

    # ---- verification history ----

    @staticmethod
    def event_out(event: IndustryVerificationEvent) -> IndustryVerificationEventOut:
        return IndustryVerificationEventOut(
            id=event.id,
            industry_id=event.industry_id,
            action=event.action,
            from_state=event.from_state,
            to_state=event.to_state,
            actor_user_id=event.actor_user_id,
            actor_role=event.actor_role,
            reason=event.reason,
            evidence_type=event.evidence_type,
            evidence_reference=event.evidence_reference,
            notes=event.notes,
            created_at=_iso(event.created_at) or "",
        )

    @staticmethod
    def get_history(db: Session, industry_id: int) -> List[IndustryVerificationEvent]:
        IndustryService.get(db, industry_id)
        return (
            db.query(IndustryVerificationEvent)
            .filter(IndustryVerificationEvent.industry_id == industry_id)
            .order_by(
                IndustryVerificationEvent.created_at.asc(),
                IndustryVerificationEvent.id.asc(),
            )
            .all()
        )

    @staticmethod
    def list_history(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        industry_id: Optional[int] = None,
    ) -> Tuple[int, List[IndustryVerificationEvent]]:
        query = db.query(IndustryVerificationEvent)
        if industry_id is not None:
            query = query.filter(
                IndustryVerificationEvent.industry_id == industry_id
            )
        total = query.count()
        items = (
            query.order_by(
                IndustryVerificationEvent.created_at.desc(),
                IndustryVerificationEvent.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    # ---- serialisation ----

    @staticmethod
    def requirement_out(req: IndustryRequirement) -> IndustryRequirementOut:
        return IndustryRequirementOut(
            id=req.id,
            industry_id=req.industry_id,
            crop_id=req.crop_id,
            variety=req.variety,
            required_grades=req.required_grades,
            min_freshness_pct=req.min_freshness_pct,
            min_quantity_kg=float(req.min_quantity_kg or 0),
            max_quantity_kg=float(req.max_quantity_kg) if req.max_quantity_kg is not None else None,
            offered_price_per_kg=float(req.offered_price_per_kg)
            if req.offered_price_per_kg is not None
            else None,
            procurement_frequency=req.procurement_frequency,
            delivery_terms=req.delivery_terms,
            preferred_state=req.preferred_state,
            preferred_district=req.preferred_district,
            max_distance_km=req.max_distance_km,
            processing_purpose=req.processing_purpose,
            valid_from=_iso(req.valid_from),
            valid_to=_iso(req.valid_to),
            is_active=req.is_active,
            is_currently_valid=_requirement_current(req),
            status=requirement_status(req),
            title=req.title,
            total_quantity_kg=float(req.total_quantity_kg)
            if req.total_quantity_kg is not None
            else None,
            quantity_unit=req.quantity_unit or REQUIREMENT_UNIT,
            currency=req.currency or REQUIREMENT_CURRENCY,
            price_unit=req.price_unit or REQUIREMENT_PRICE_UNIT,
            price_type=req.price_type or "indicative",
            min_price_per_kg=float(req.min_price_per_kg)
            if req.min_price_per_kg is not None
            else None,
            max_price_per_kg=float(req.max_price_per_kg)
            if req.max_price_per_kg is not None
            else None,
            price_updated_at=_iso(req.price_updated_at),
            collection_location=req.collection_location,
            quality_requirements=req.quality_requirements,
            moisture_max_pct=req.moisture_max_pct,
            published_at=_iso(req.published_at),
            paused_at=_iso(req.paused_at),
            closed_at=_iso(req.closed_at),
            expired_at=_iso(req.expired_at),
            created_by=req.created_by,
            version=req.version or 1,
            created_at=_iso(req.created_at) or "",
            updated_at=_iso(req.updated_at) or "",
        )

    @staticmethod
    def to_out(industry: Industry, include_contact: bool = False) -> IndustryOut:
        verified = industry.verification == VerificationStatus.VERIFIED
        # Public responses only expose currently-active opportunities. Owners and
        # administrators (include_contact=True) see every lifecycle state.
        requirements = [
            IndustryService.requirement_out(req)
            for req in (industry.requirements or [])
            if include_contact or _requirement_current(req)
        ]
        return IndustryOut(
            id=industry.id,
            buyer_id=industry.buyer_id,
            industry_name=industry.industry_name,
            category=_text(industry.category),
            description=industry.description,
            address_line=industry.address_line,
            city=industry.city,
            state=industry.state,
            district=industry.district,
            pin_code=industry.pin_code,
            latitude=industry.latitude,
            longitude=industry.longitude,
            annual_capacity_mt=industry.annual_capacity_mt,
            contact_person=industry.contact_person if include_contact else None,
            contact_phone=industry.contact_phone if include_contact else None,
            contact_email=industry.contact_email if include_contact else None,
            website=industry.website if include_contact else None,
            acceptable_defects=industry.acceptable_defects,
            processing_purpose=industry.processing_purpose,
            pickup_available=industry.pickup_available,
            business_registration_number=industry.business_registration_number
            if include_contact
            else None,
            business_registration_type=industry.business_registration_type
            if include_contact
            else None,
            gstin=industry.gstin if include_contact else None,
            supported_commodities=_commodities_list(industry.supported_commodities),
            processing_capacity_note=industry.processing_capacity_note,
            data_origin=_text(industry.data_origin),
            verification=_text(industry.verification),
            workflow_state=workflow_state(industry),
            review_started_at=_iso(industry.review_started_at),
            reviewed_at=_iso(industry.reviewed_at),
            reviewed_by=industry.reviewed_by,
            verification_note=industry.verification_note,
            suspended_at=_iso(industry.suspended_at),
            is_active=industry.is_active,
            is_demonstration=industry.data_origin == DataOrigin.DEMONSTRATION,
            contact_visible=bool(include_contact and verified),
            requirements=requirements,
            created_at=_iso(industry.created_at) or "",
            updated_at=_iso(industry.updated_at) or "",
        )

    @staticmethod
    def contact(industry: Industry) -> ContactDetailsOut:
        verified = industry.verification == VerificationStatus.VERIFIED
        if verified:
            note = "Verified industry contact details."
            return ContactDetailsOut(
                industry_id=industry.id,
                industry_name=industry.industry_name,
                verification=_text(industry.verification),
                contact_person=industry.contact_person,
                contact_phone=industry.contact_phone,
                contact_email=industry.contact_email,
                website=industry.website,
                note=note,
            )
        return ContactDetailsOut(
            industry_id=industry.id,
            industry_name=industry.industry_name,
            verification=_text(industry.verification),
            note="Contact details are withheld until an administrator verifies this industry.",
        )


class RequirementService:
    """Procurement requirement lifecycle, validation and audit history.

    No scheduler exists in this codebase, so expiry is evaluated server-side on
    every read/matching path and persisted once. A published requirement can
    therefore never be treated as active after its deadline, even if no user
    explicitly opens the page.
    """

    EDITABLE_STATUSES = {
        RequirementStatus.DRAFT.value,
        RequirementStatus.PUBLISHED.value,
        RequirementStatus.PAUSED.value,
    }

    @staticmethod
    def _parse_date(value: Optional[str], field: str) -> Optional[date]:
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise IndustryInvalidError(f"{field} must be an ISO date (YYYY-MM-DD).") from exc

    @staticmethod
    def _validate_crop(db: Session, crop_id: str) -> None:
        from backend.app.database.models import CropModel

        exists = db.query(CropModel.id).filter(CropModel.crop_id == crop_id).first()
        if not exists:
            raise IndustryInvalidError(f"Unknown crop '{crop_id}'.")

    @staticmethod
    def _validate_units(quantity_unit: str, price_unit: str, currency: str) -> None:
        if (quantity_unit or "").strip().lower() != REQUIREMENT_UNIT:
            raise IndustryInvalidError(
                "Only kilograms (kg) are supported for requirement quantities."
            )
        if (price_unit or "").strip().upper() != REQUIREMENT_PRICE_UNIT.upper():
            raise IndustryInvalidError("Price unit must be INR_per_kg.")
        if (currency or "").strip().upper() != REQUIREMENT_CURRENCY:
            raise IndustryInvalidError("Only INR is supported for procurement prices.")

    @staticmethod
    def _validate_quantities(
        min_quantity: Optional[float],
        max_quantity: Optional[float],
        total_quantity: Optional[float],
        *,
        require_complete: bool,
    ) -> None:
        minimum = float(min_quantity or 0)
        maximum = float(max_quantity) if max_quantity is not None else None
        total = float(total_quantity) if total_quantity is not None else None

        if minimum < 0:
            raise IndustryInvalidError("Minimum quantity cannot be negative.")
        if maximum is not None and maximum < 0:
            raise IndustryInvalidError("Maximum quantity cannot be negative.")
        if total is not None and total <= 0:
            raise IndustryInvalidError("Total required quantity must be greater than zero.")
        if maximum is not None and maximum < minimum:
            raise IndustryInvalidError(
                "Maximum acceptable quantity cannot be below the minimum quantity."
            )
        if total is not None and minimum > total:
            raise IndustryInvalidError(
                "Minimum acceptable quantity cannot exceed the total required quantity."
            )
        if total is not None and maximum is not None and maximum > total:
            raise IndustryInvalidError(
                "Maximum acceptable quantity cannot exceed the total required quantity."
            )
        if require_complete:
            if minimum <= 0:
                raise IndustryInvalidError(
                    "Minimum acceptable quantity must be greater than zero."
                )
            if maximum is None or maximum <= 0:
                raise IndustryInvalidError(
                    "Maximum acceptable quantity must be greater than zero."
                )
            if total is None or total <= 0:
                raise IndustryInvalidError(
                    "Total required quantity must be greater than zero."
                )

    @staticmethod
    def _validate_prices(
        offered_price: Optional[float],
        min_price: Optional[float],
        max_price: Optional[float],
        *,
        require_price: bool,
    ) -> None:
        values = [v for v in (offered_price, min_price, max_price) if v is not None]
        if any(float(v) < 0 for v in values):
            raise IndustryInvalidError("Prices cannot be negative.")
        if min_price is not None and max_price is not None and max_price < min_price:
            raise IndustryInvalidError(
                "Maximum price cannot be below the minimum price."
            )
        if require_price and not any(float(v) > 0 for v in values):
            raise IndustryInvalidError(
                "An expected procurement price or price range is required before publishing."
            )

    @staticmethod
    def _default_title(crop_id: str) -> str:
        return f"Procurement requirement for {crop_id}"

    @staticmethod
    def _actor_role(actor) -> Optional[str]:
        role = getattr(actor, "role", None)
        return getattr(role, "value", role)

    @staticmethod
    def _record_event(
        db: Session,
        requirement: IndustryRequirement,
        *,
        action: str,
        from_status: Optional[str],
        to_status: Optional[str],
        actor=None,
        actor_user_id: Optional[int] = None,
        actor_role: Optional[str] = None,
        reason: Optional[str] = None,
        changes: Optional[dict] = None,
    ) -> IndustryRequirementEvent:
        event = IndustryRequirementEvent(
            requirement_id=requirement.id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_user_id=actor_user_id
            if actor_user_id is not None
            else getattr(actor, "id", None),
            actor_role=actor_role or RequirementService._actor_role(actor),
            reason=reason,
            changes=json.dumps(changes, sort_keys=True) if changes else None,
        )
        db.add(event)
        return event

    @staticmethod
    def _check_version(requirement: IndustryRequirement, expected_version: Optional[int]) -> None:
        if expected_version is not None and int(requirement.version or 1) != int(expected_version):
            raise IndustryRequirementConflictError(
                "This requirement was changed by another request. Reload it before saving."
            )

    @staticmethod
    def _owned(
        db: Session, user_id: int, requirement_id: int
    ) -> Tuple[IndustryRequirement, Industry]:
        requirement = (
            db.query(IndustryRequirement)
            .filter(IndustryRequirement.id == requirement_id)
            .first()
        )
        if requirement is None:
            raise IndustryNotFoundError("Requirement not found.")
        industry = IndustryService.get_for_owner(db, user_id, requirement.industry_id)
        return requirement, industry

    @staticmethod
    def _ensure_publishable(
        industry: Industry, requirement: IndustryRequirement, today: Optional[date] = None
    ) -> None:
        today = today or date.today()
        if industry.verification == VerificationStatus.SUSPENDED:
            raise IndustryInvalidError(
                "Suspended industries cannot publish procurement requirements."
            )
        if industry.verification != VerificationStatus.VERIFIED:
            raise IndustryInvalidError(
                "Unapproved industries cannot publish active requirements."
            )
        if not industry.is_active:
            raise IndustryInvalidError("Inactive industries cannot publish requirements.")
        if not (requirement.title or "").strip():
            raise IndustryInvalidError("A requirement title is required before publishing.")
        RequirementService._validate_quantities(
            requirement.min_quantity_kg,
            requirement.max_quantity_kg,
            requirement.total_quantity_kg,
            require_complete=True,
        )
        RequirementService._validate_prices(
            requirement.offered_price_per_kg,
            requirement.min_price_per_kg,
            requirement.max_price_per_kg,
            require_price=True,
        )
        RequirementService._validate_units(
            requirement.quantity_unit, requirement.price_unit, requirement.currency
        )
        if requirement.valid_to is None:
            raise IndustryInvalidError(
                "A procurement deadline (valid_to) is required before publishing."
            )
        if _as_utc_date(requirement.valid_to) < today:
            raise IndustryInvalidError("The procurement deadline has already passed.")

    @staticmethod
    def _expire_one(
        db: Session, requirement: IndustryRequirement, reason: str
    ) -> IndustryRequirement:
        from_status = requirement_status(requirement)
        requirement.status = RequirementStatus.EXPIRED
        requirement.is_active = False
        requirement.expired_at = utcnow()
        requirement.version = int(requirement.version or 1) + 1
        RequirementService._record_event(
            db,
            requirement,
            action="expired",
            from_status=from_status,
            to_status=RequirementStatus.EXPIRED.value,
            reason=reason,
        )
        return requirement

    @staticmethod
    def expire_due(db: Session, today: Optional[date] = None) -> int:
        """Persist EXPIRED for published/paused requirements past their deadline."""
        today = today or date.today()
        due = (
            db.query(IndustryRequirement)
            .filter(
                IndustryRequirement.status.in_(
                    [RequirementStatus.PUBLISHED, RequirementStatus.PAUSED]
                ),
                IndustryRequirement.valid_to.isnot(None),
                IndustryRequirement.valid_to < today,
            )
            .all()
        )
        for requirement in due:
            RequirementService._expire_one(
                db,
                requirement,
                "Procurement deadline passed; expired by the server-side expiry check.",
            )
        if due:
            db.commit()
        return len(due)

    @staticmethod
    def pause_for_industry(
        db: Session, industry: Industry, actor, *, reason: str
    ) -> int:
        """Pause every published requirement of a suspended industry (no commit)."""
        paused = 0
        for requirement in industry.requirements or []:
            if requirement_status(requirement) != RequirementStatus.PUBLISHED.value:
                continue
            requirement.status = RequirementStatus.PAUSED
            requirement.is_active = False
            requirement.paused_at = utcnow()
            requirement.version = int(requirement.version or 1) + 1
            RequirementService._record_event(
                db,
                requirement,
                action="paused",
                from_status=RequirementStatus.PUBLISHED.value,
                to_status=RequirementStatus.PAUSED.value,
                actor=actor,
                reason=reason,
            )
            paused += 1
        return paused

    @staticmethod
    def create(
        db: Session, user_id: int, industry_id: int, payload: IndustryRequirementCreate
    ) -> IndustryRequirement:
        industry = IndustryService.get_for_owner(db, user_id, industry_id)
        IndustryService._require_buyer(db, user_id)
        if industry.data_origin == DataOrigin.DEMONSTRATION:
            raise IndustryInvalidError(
                "Demonstration records cannot publish procurement requirements."
            )
        if not industry.is_active:
            raise IndustryInvalidError("Inactive industries cannot create requirements.")

        RequirementService._validate_crop(db, payload.crop_id)
        quantity_unit = (payload.quantity_unit or REQUIREMENT_UNIT).strip()
        price_unit = (payload.price_unit or REQUIREMENT_PRICE_UNIT).strip()
        currency = (payload.currency or REQUIREMENT_CURRENCY).strip()
        RequirementService._validate_units(quantity_unit, price_unit, currency)

        valid_from = RequirementService._parse_date(payload.valid_from, "valid_from")
        valid_to = RequirementService._parse_date(payload.valid_to, "valid_to")
        if valid_from and valid_to and valid_to < valid_from:
            raise IndustryInvalidError("valid_to must be on or after valid_from.")

        total_quantity = payload.total_quantity_kg
        if total_quantity is None:
            derived = payload.max_quantity_kg or payload.min_quantity_kg
            # A draft may legitimately omit quantities; never invent a zero total.
            total_quantity = derived if derived and derived > 0 else None
        if payload.status:
            requested_status = payload.status.lower()
        elif payload.is_active is False:
            # Backward compatibility: the historical create API used
            # ``is_active=False`` to save an unpublished requirement.
            requested_status = RequirementStatus.DRAFT.value
        else:
            requested_status = RequirementStatus.PUBLISHED.value
        if requested_status not in {
            RequirementStatus.DRAFT.value,
            RequirementStatus.PUBLISHED.value,
        }:
            raise IndustryInvalidError("A new requirement must start as draft or published.")

        if requested_status == RequirementStatus.PUBLISHED.value:
            if industry.verification == VerificationStatus.SUSPENDED:
                raise IndustryInvalidError(
                    "Suspended industries cannot publish procurement requirements."
                )
            if industry.verification != VerificationStatus.VERIFIED:
                raise IndustryInvalidError(
                    "Unapproved industries cannot publish active requirements."
                )

        RequirementService._validate_quantities(
            payload.min_quantity_kg,
            payload.max_quantity_kg,
            total_quantity,
            require_complete=requested_status == RequirementStatus.PUBLISHED.value,
        )
        RequirementService._validate_prices(
            payload.offered_price_per_kg,
            payload.min_price_per_kg,
            payload.max_price_per_kg,
            require_price=requested_status == RequirementStatus.PUBLISHED.value,
        )

        today = date.today()
        if requested_status == RequirementStatus.PUBLISHED.value and valid_to is None:
            valid_to = today + timedelta(days=REQUIREMENT_DEFAULT_VALIDITY_DAYS)

        requirement = IndustryRequirement(
            industry_id=industry_id,
            crop_id=payload.crop_id,
            variety=payload.variety,
            required_grades=payload.required_grades or "A,B",
            min_freshness_pct=payload.min_freshness_pct,
            min_quantity_kg=payload.min_quantity_kg,
            max_quantity_kg=payload.max_quantity_kg,
            offered_price_per_kg=payload.offered_price_per_kg,
            procurement_frequency=payload.procurement_frequency,
            delivery_terms=payload.delivery_terms,
            preferred_state=payload.preferred_state,
            preferred_district=payload.preferred_district,
            max_distance_km=payload.max_distance_km,
            processing_purpose=payload.processing_purpose,
            valid_from=valid_from,
            valid_to=valid_to,
            is_active=False,
            status=RequirementStatus.DRAFT,
            title=(payload.title or "").strip() or RequirementService._default_title(payload.crop_id),
            total_quantity_kg=total_quantity,
            quantity_unit=quantity_unit,
            currency=currency.upper(),
            price_unit=price_unit,
            price_type=payload.price_type or "indicative",
            min_price_per_kg=payload.min_price_per_kg,
            max_price_per_kg=payload.max_price_per_kg,
            price_updated_at=utcnow() if any(
                v is not None
                for v in (
                    payload.offered_price_per_kg,
                    payload.min_price_per_kg,
                    payload.max_price_per_kg,
                )
            ) else None,
            collection_location=payload.collection_location,
            quality_requirements=payload.quality_requirements,
            moisture_max_pct=payload.moisture_max_pct,
            created_by=user_id,
            version=1,
        )
        db.add(requirement)
        db.flush()

        final_status = requested_status
        if requested_status == RequirementStatus.PUBLISHED.value:
            if valid_to is not None and valid_to < today:
                # Historical compatibility: an already-past deadline is stored
                # as EXPIRED, never as an active opportunity.
                requirement.status = RequirementStatus.EXPIRED
                requirement.expired_at = utcnow()
                final_status = RequirementStatus.EXPIRED.value
            else:
                RequirementService._ensure_publishable(industry, requirement, today)
                requirement.status = RequirementStatus.PUBLISHED
                requirement.published_at = utcnow()
                requirement.is_active = True
                final_status = RequirementStatus.PUBLISHED.value

        RequirementService._record_event(
            db,
            requirement,
            action="created",
            from_status=None,
            to_status=final_status,
            actor_user_id=user_id,
            actor_role=UserRole.BUYER.value,
        )
        if final_status == RequirementStatus.EXPIRED.value:
            RequirementService._record_event(
                db,
                requirement,
                action="expired",
                from_status=RequirementStatus.PUBLISHED.value,
                to_status=RequirementStatus.EXPIRED.value,
                actor_user_id=user_id,
                actor_role=UserRole.BUYER.value,
                reason="The procurement deadline supplied at creation had already passed.",
            )
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def update(
        db: Session, user_id: int, requirement_id: int, payload: IndustryRequirementUpdate
    ) -> IndustryRequirement:
        requirement, _industry = RequirementService._owned(db, user_id, requirement_id)
        RequirementService._check_version(requirement, payload.expected_version)
        current = requirement_status(requirement)
        if current not in RequirementService.EDITABLE_STATUSES:
            raise IndustryInvalidError(
                "Closed or expired requirements cannot be edited."
            )

        before = RequirementService._snapshot(requirement)
        for field in (
            "variety",
            "required_grades",
            "min_freshness_pct",
            "min_quantity_kg",
            "max_quantity_kg",
            "offered_price_per_kg",
            "procurement_frequency",
            "delivery_terms",
            "preferred_state",
            "preferred_district",
            "max_distance_km",
            "processing_purpose",
            "title",
            "total_quantity_kg",
            "quantity_unit",
            "currency",
            "price_unit",
            "price_type",
            "min_price_per_kg",
            "max_price_per_kg",
            "collection_location",
            "quality_requirements",
            "moisture_max_pct",
        ):
            value = getattr(payload, field, None)
            if value is not None:
                setattr(requirement, field, value)

        if payload.valid_from is not None:
            requirement.valid_from = RequirementService._parse_date(
                payload.valid_from, "valid_from"
            )
        if payload.valid_to is not None:
            requirement.valid_to = RequirementService._parse_date(
                payload.valid_to, "valid_to"
            )
        if (
            requirement.valid_from
            and requirement.valid_to
            and requirement.valid_to < requirement.valid_from
        ):
            raise IndustryInvalidError("valid_to must be on or after valid_from.")

        RequirementService._validate_units(
            requirement.quantity_unit, requirement.price_unit, requirement.currency
        )
        RequirementService._validate_quantities(
            requirement.min_quantity_kg,
            requirement.max_quantity_kg,
            requirement.total_quantity_kg,
            require_complete=current == RequirementStatus.PUBLISHED.value,
        )
        RequirementService._validate_prices(
            requirement.offered_price_per_kg,
            requirement.min_price_per_kg,
            requirement.max_price_per_kg,
            require_price=current == RequirementStatus.PUBLISHED.value,
        )
        if any(
            getattr(payload, field, None) is not None
            for field in (
                "offered_price_per_kg",
                "min_price_per_kg",
                "max_price_per_kg",
                "price_type",
            )
        ):
            requirement.price_updated_at = utcnow()

        if payload.is_active is False:
            if current != RequirementStatus.PUBLISHED.value and current != RequirementStatus.PAUSED.value:
                raise IndustryInvalidError("Only a live requirement can be closed.")
            requirement.status = RequirementStatus.CLOSED
            requirement.closed_at = utcnow()
            requirement.is_active = False
        elif payload.is_active is True and current != RequirementStatus.PUBLISHED.value:
            raise IndustryInvalidError("Use the publish or resume action to make a requirement live.")

        if current == RequirementStatus.PUBLISHED.value:
            if requirement.valid_to is not None and _as_utc_date(requirement.valid_to) < date.today():
                RequirementService._expire_one(
                    db,
                    requirement,
                    "Procurement deadline passed after an edit.",
                )

        after = RequirementService._snapshot(requirement)
        requirement.version = int(requirement.version or 1) + 1
        RequirementService._record_event(
            db,
            requirement,
            action="updated",
            from_status=current,
            to_status=requirement_status(requirement),
            actor_user_id=user_id,
            actor_role=UserRole.BUYER.value,
            reason=None,
            changes=RequirementService._diff(before, after),
        )
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def _snapshot(requirement: IndustryRequirement) -> dict:
        return {
            "status": requirement_status(requirement),
            "title": requirement.title,
            "min_quantity_kg": _num(requirement.min_quantity_kg),
            "max_quantity_kg": _num(requirement.max_quantity_kg),
            "total_quantity_kg": _num(requirement.total_quantity_kg),
            "offered_price_per_kg": _num(requirement.offered_price_per_kg),
            "min_price_per_kg": _num(requirement.min_price_per_kg),
            "max_price_per_kg": _num(requirement.max_price_per_kg),
            "price_type": requirement.price_type,
            "valid_from": _iso(requirement.valid_from),
            "valid_to": _iso(requirement.valid_to),
            "required_grades": requirement.required_grades,
            "min_freshness_pct": requirement.min_freshness_pct,
            "moisture_max_pct": requirement.moisture_max_pct,
            "collection_location": requirement.collection_location,
            "quality_requirements": requirement.quality_requirements,
        }

    @staticmethod
    def _diff(before: dict, after: dict) -> dict:
        changes = {}
        for key, old in before.items():
            new = after.get(key)
            if old != new:
                changes[key] = {"from": old, "to": new}
        return changes

    @staticmethod
    def publish(
        db: Session,
        user_id: int,
        requirement_id: int,
        payload: Optional[RequirementTransitionRequest] = None,
    ) -> IndustryRequirement:
        requirement, industry = RequirementService._owned(db, user_id, requirement_id)
        if payload:
            RequirementService._check_version(requirement, payload.expected_version)
        if requirement_status(requirement) != RequirementStatus.DRAFT.value:
            raise IndustryInvalidError("Only a draft requirement can be published.")
        if requirement.valid_to is None:
            requirement.valid_to = date.today() + timedelta(
                days=REQUIREMENT_DEFAULT_VALIDITY_DAYS
            )
        RequirementService._ensure_publishable(industry, requirement)
        requirement.status = RequirementStatus.PUBLISHED
        requirement.is_active = True
        requirement.published_at = utcnow()
        requirement.paused_at = None
        requirement.version = int(requirement.version or 1) + 1
        RequirementService._record_event(
            db,
            requirement,
            action="published",
            from_status=RequirementStatus.DRAFT.value,
            to_status=RequirementStatus.PUBLISHED.value,
            actor_user_id=user_id,
            actor_role=UserRole.BUYER.value,
            reason=payload.reason if payload else None,
        )
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def pause(
        db: Session,
        user_id: int,
        requirement_id: int,
        payload: Optional[RequirementTransitionRequest] = None,
    ) -> IndustryRequirement:
        requirement, _industry = RequirementService._owned(db, user_id, requirement_id)
        if payload:
            RequirementService._check_version(requirement, payload.expected_version)
        if requirement_status(requirement) != RequirementStatus.PUBLISHED.value:
            raise IndustryInvalidError("Only a published requirement can be paused.")
        if requirement.valid_to is not None and _as_utc_date(requirement.valid_to) < date.today():
            RequirementService._expire_one(
                db, requirement, "Procurement deadline passed before pausing."
            )
            db.commit()
            raise IndustryInvalidError("This requirement has already expired.")
        requirement.status = RequirementStatus.PAUSED
        requirement.is_active = False
        requirement.paused_at = utcnow()
        requirement.version = int(requirement.version or 1) + 1
        RequirementService._record_event(
            db,
            requirement,
            action="paused",
            from_status=RequirementStatus.PUBLISHED.value,
            to_status=RequirementStatus.PAUSED.value,
            actor_user_id=user_id,
            actor_role=UserRole.BUYER.value,
            reason=payload.reason if payload else None,
        )
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def resume(
        db: Session,
        user_id: int,
        requirement_id: int,
        payload: Optional[RequirementTransitionRequest] = None,
    ) -> IndustryRequirement:
        requirement, industry = RequirementService._owned(db, user_id, requirement_id)
        if payload:
            RequirementService._check_version(requirement, payload.expected_version)
        if requirement_status(requirement) != RequirementStatus.PAUSED.value:
            raise IndustryInvalidError("Only a paused requirement can be resumed.")
        if requirement.valid_to is not None and _as_utc_date(requirement.valid_to) < date.today():
            RequirementService._expire_one(
                db, requirement, "Procurement deadline passed before resuming."
            )
            db.commit()
            raise IndustryInvalidError("This requirement has already expired.")
        RequirementService._ensure_publishable(industry, requirement)
        requirement.status = RequirementStatus.PUBLISHED
        requirement.is_active = True
        requirement.paused_at = None
        requirement.version = int(requirement.version or 1) + 1
        RequirementService._record_event(
            db,
            requirement,
            action="resumed",
            from_status=RequirementStatus.PAUSED.value,
            to_status=RequirementStatus.PUBLISHED.value,
            actor_user_id=user_id,
            actor_role=UserRole.BUYER.value,
            reason=payload.reason if payload else None,
        )
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def close(
        db: Session,
        user_id: int,
        requirement_id: int,
        payload: Optional[RequirementTransitionRequest] = None,
    ) -> IndustryRequirement:
        requirement, _industry = RequirementService._owned(db, user_id, requirement_id)
        if payload:
            RequirementService._check_version(requirement, payload.expected_version)
        current = requirement_status(requirement)
        if current not in {
            RequirementStatus.DRAFT.value,
            RequirementStatus.PUBLISHED.value,
            RequirementStatus.PAUSED.value,
        }:
            raise IndustryInvalidError("Only an open requirement can be closed.")
        requirement.status = RequirementStatus.CLOSED
        requirement.is_active = False
        requirement.closed_at = utcnow()
        requirement.version = int(requirement.version or 1) + 1
        RequirementService._record_event(
            db,
            requirement,
            action="closed",
            from_status=current,
            to_status=RequirementStatus.CLOSED.value,
            actor_user_id=user_id,
            actor_role=UserRole.BUYER.value,
            reason=payload.reason if payload else None,
        )
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def deactivate(db: Session, user_id: int, requirement_id: int) -> IndustryRequirement:
        return RequirementService.close(db, user_id, requirement_id)

    @staticmethod
    def get_history(db: Session, requirement_id: int) -> List[IndustryRequirementEvent]:
        return (
            db.query(IndustryRequirementEvent)
            .filter(IndustryRequirementEvent.requirement_id == requirement_id)
            .order_by(
                IndustryRequirementEvent.created_at.asc(),
                IndustryRequirementEvent.id.asc(),
            )
            .all()
        )

    @staticmethod
    def event_out(event: IndustryRequirementEvent) -> IndustryRequirementEventOut:
        return IndustryRequirementEventOut(
            id=event.id,
            requirement_id=event.requirement_id,
            action=event.action,
            from_status=event.from_status,
            to_status=event.to_status,
            actor_user_id=event.actor_user_id,
            actor_role=event.actor_role,
            reason=event.reason,
            changes=event.changes,
            created_at=_iso(event.created_at) or "",
        )

    @staticmethod
    def get_for_read(db: Session, requirement_id: int, user=None) -> IndustryRequirement:
        requirement = (
            db.query(IndustryRequirement)
            .options(joinedload(IndustryRequirement.industry))
            .filter(IndustryRequirement.id == requirement_id)
            .first()
        )
        if requirement is None:
            raise IndustryNotFoundError("Requirement not found.")
        if user is not None:
            role = RequirementService._actor_role(user)
            if role == UserRole.ADMIN.value:
                return requirement
            if role == UserRole.BUYER.value:
                buyer_id = _buyer_id_for_user(db, getattr(user, "id", 0))
                if buyer_id is not None and requirement.industry.buyer_id == buyer_id:
                    return requirement
        if not _requirement_current(requirement):
            raise IndustryNotFoundError("Requirement not found.")
        if (
            requirement.industry.verification != VerificationStatus.VERIFIED
            or not requirement.industry.is_active
        ):
            raise IndustryNotFoundError("Requirement not found.")
        return requirement

    @staticmethod
    def list_mine(
        db: Session, user_id: int, page: int = 1, page_size: int = 20
    ) -> Tuple[int, List[IndustryRequirement]]:
        buyer_id = IndustryService._require_buyer(db, user_id)
        query = (
            db.query(IndustryRequirement)
            .join(Industry, Industry.id == IndustryRequirement.industry_id)
            .filter(Industry.buyer_id == buyer_id)
        )
        total = query.count()
        items = (
            query.order_by(
                IndustryRequirement.updated_at.desc(), IndustryRequirement.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def list_admin(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        industry_id: Optional[int] = None,
    ) -> Tuple[int, List[IndustryRequirement]]:
        query = db.query(IndustryRequirement)
        if status:
            query = query.filter(IndustryRequirement.status == status)
        if industry_id is not None:
            query = query.filter(IndustryRequirement.industry_id == industry_id)
        total = query.count()
        items = (
            query.order_by(
                IndustryRequirement.updated_at.desc(), IndustryRequirement.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items


def _num(value) -> Optional[float]:
    return float(value) if value is not None else None


class MatchingService:
    """Deterministic, explainable, weighted comparison of produce and requirements.

    Stage 6.4 extends the original farmer-lot comparison in place:

    * every factor contributes an explicit weight and appears in
      ``score_breakdown`` so an overall score never hides an incompatibility;
    * commodity incompatibility and an ineligible procurement record are
      separately exposed through ``eligible``;
    * quantity is compared with the published band and the remaining
      procurement capacity (``total_quantity_kg``);
    * prices, quantities and distances are normalised before comparison and
      are reported as unavailable when the underlying data is missing;
    * the reverse direction (requirement -> published farmer listings) reuses
      exactly the same evaluation, so both dashboards explain matches in the
      same way.
    """

    FACTOR_LABELS: Dict[str, str] = {
        "commodity": "Commodity compatibility",
        "quality": "Quality compatibility",
        "quantity": "Quantity compatibility",
        "location": "Location compatibility",
        "distance": "Distance",
        "price": "Price compatibility",
        "availability": "Procurement availability",
    }

    @staticmethod
    def _weights(payload: MatchRequest) -> Dict[str, float]:
        weights = dict(DEFAULT_MATCH_WEIGHTS)
        if payload.weights is not None:
            for key, value in payload.weights.model_dump().items():
                if key in weights:
                    weights[key] = float(value)
        if sum(weights.values()) <= 0:
            raise IndustryInvalidError("At least one matching weight must be greater than zero.")
        return weights

    @staticmethod
    def _price_per_kg(value: Optional[float], price_unit: Optional[str]) -> Optional[float]:
        if value is None:
            return None
        factor = PRICE_UNIT_TO_KG.get((price_unit or "INR_per_kg").strip())
        if not factor:
            factor = 1.0
        return round(float(value) / factor, 4)

    @staticmethod
    def _quality_source(listing: ProduceListing) -> str:
        analysis = getattr(listing, "quality_analysis", None)
        if analysis is None:
            return "farmer_declared"
        source = _text(getattr(analysis, "source", None))
        if source == AnalysisSource.AI_TOMATO.value:
            return "ai_assisted"
        if source == AnalysisSource.MANUAL_DECLARED.value:
            return "manual_declared"
        return "farmer_declared"

    @staticmethod
    def _listing_current(listing: ProduceListing) -> bool:
        today = date.today()
        if _text(listing.status) not in OPEN_STATUS_VALUES:
            return False
        if listing.quantity_kg is None or float(listing.quantity_kg) <= 0:
            return False
        if listing.available_from is not None and listing.available_from > today:
            return False
        if listing.available_until is not None and listing.available_until < today:
            return False
        return True

    @staticmethod
    def resolve_request(
        db: Session, farmer_id: int, payload: MatchRequest
    ) -> MatchRequest:
        """Fill match inputs from a saved listing when listing_code is supplied.

        Only a live published listing (or a legacy open state) can be matched.
        Draft, withdrawn, sold and expired listings are rejected rather than
        advertised as current opportunities.
        """
        if not payload.listing_code:
            if not payload.crop_id:
                raise IndustryInvalidError("Provide listing_code or crop_id.")
            return payload

        listing = (
            db.query(ProduceListing)
            .filter(
                ProduceListing.listing_code == payload.listing_code,
                ProduceListing.farmer_id == farmer_id,
            )
            .first()
        )
        if listing is None:
            raise IndustryNotFoundError("Listing not found.")
        if not MatchingService._listing_current(listing):
            raise IndustryInvalidError(
                "Only a published, current listing can be matched. "
                "Draft, withdrawn, sold and expired listings are excluded."
            )

        data = payload.model_dump()
        analysis = listing.quality_analysis
        grade = (
            payload.grade
            or _text(listing.grade)
            or (_text(analysis.batch_grade) if analysis is not None else None)
            or None
        )
        data.update(
            {
                "crop_id": listing.crop_id,
                "variety": payload.variety or listing.variety,
                "grade": grade,
                "freshness_score": payload.freshness_score
                if payload.freshness_score is not None
                else listing.freshness_score,
                "quantity_kg": payload.quantity_kg
                if payload.quantity_kg is not None
                else float(listing.quantity_kg or 0),
                "asking_price_per_kg": payload.asking_price_per_kg
                if payload.asking_price_per_kg is not None
                else (
                    float(listing.asking_price_per_kg)
                    if listing.asking_price_per_kg is not None
                    else None
                ),
                "state": payload.state or listing.state,
                "district": payload.district or listing.district,
                "quality_source": payload.quality_source
                or MatchingService._quality_source(listing),
                "quality_certified": False,
            }
        )
        return MatchRequest(**data)

    @staticmethod
    def match(db: Session, payload: MatchRequest) -> List[MatchResult]:
        """Return every eligible industry/requirement match for the requested crop.

        PERF-02-G01 deferred limitation: the SQL prefilter removes inactive,
        unverified and demonstration industries and industries without a
        published requirement for the crop, but every surviving requirement is
        still evaluated in Python. This is intentional: the exact weighted
        score/ranking must not be replaced by an arbitrary candidate cap.

        Status is revalidated on every call. ``expire_due`` persists deadlines
        that have elapsed, and the listing expiry pass runs as well, so stale
        cached opportunities are never presented as active.
        """
        RequirementService.expire_due(db)
        expire_due_listings(db)

        matching_industry_ids = (
            select(IndustryRequirement.industry_id)
            .where(
                IndustryRequirement.crop_id == payload.crop_id,
                IndustryRequirement.is_active.is_(True),
                IndustryRequirement.status == RequirementStatus.PUBLISHED,
            )
        )
        query = (
            db.query(Industry)
            .options(joinedload(Industry.requirements))
            .filter(Industry.is_active.is_(True))
            .filter(Industry.verification == VerificationStatus.VERIFIED)
            .filter(Industry.data_origin != DataOrigin.DEMONSTRATION)
            .filter(Industry.id.in_(matching_industry_ids))
        )
        results: List[MatchResult] = []
        for industry in query.all():
            for requirement in industry.requirements or []:
                if requirement.crop_id != payload.crop_id:
                    continue
                if not _requirement_current(requirement):
                    continue
                results.append(MatchingService.evaluate(industry, requirement, payload))

        results = [
            item
            for item in results
            if not payload.eligible_only or item.eligible
        ]
        if payload.min_score is not None:
            results = [
                item
                for item in results
                if item.match_score is not None and item.match_score >= payload.min_score
            ]
        return MatchingService.sort_results(results, payload.sort_by)

    @staticmethod
    def _factor_status(entries: List[Tuple[str, str]]) -> Tuple[str, str]:
        statuses = [entry[0] for entry in entries]
        if "unmet" in statuses:
            status = "unmet"
        elif "missing" in statuses:
            status = "missing"
        elif "matched" in statuses:
            status = "matched"
        else:
            status = "not_applicable"
        detail = "; ".join(entry[1] for entry in entries if entry[1])
        return status, detail

    @staticmethod
    def evaluate(
        industry: Industry, requirement: IndustryRequirement, payload: MatchRequest
    ) -> MatchResult:
        matched: List[MatchCriterion] = []
        unmatched: List[MatchCriterion] = []
        missing: List[str] = []
        rejection_reasons: List[str] = []
        failed: List[str] = []
        factor_entries: Dict[str, List[Tuple[str, str]]] = {
            factor: [] for factor in DEFAULT_MATCH_WEIGHTS
        }
        distance_km: Optional[float] = None
        distance_note = ""

        def record(factor: str, name: str, state: str, detail: str) -> None:
            factor_entries.setdefault(factor, []).append((state, detail))
            if state == "not_applicable":
                return
            criterion = MatchCriterion(
                criterion=name, matched=state == "matched", detail=detail
            )
            if state == "matched":
                matched.append(criterion)
            else:
                unmatched.append(criterion)
            if state == "unmet":
                rejection_reasons.append(f"{name}: {detail}")
                failed.append(name)
            elif state == "missing":
                missing.append(name)

        # 1. Commodity compatibility -------------------------------------------------
        if requirement.crop_id == payload.crop_id:
            record("commodity", "crop", "matched", f"accepts {requirement.crop_id}")
        else:
            record(
                "commodity",
                "crop",
                "unmet",
                f"requires {requirement.crop_id}, lot is {payload.crop_id}",
            )

        # 2. Variety compatibility ---------------------------------------------------
        if requirement.variety:
            if payload.variety is None:
                record(
                    "commodity",
                    "variety",
                    "missing",
                    f"industry requires variety '{requirement.variety}'",
                )
            elif requirement.variety.lower() in payload.variety.lower():
                record(
                    "commodity",
                    "variety",
                    "matched",
                    f"variety compatible with '{requirement.variety}'",
                )
            else:
                record(
                    "commodity",
                    "variety",
                    "unmet",
                    f"requires '{requirement.variety}', lot is '{payload.variety}'",
                )
        else:
            record("commodity", "variety", "matched", "no variety restriction")

        # 3. Grade compatibility -----------------------------------------------------
        grades = [
            g.strip().upper()
            for g in (requirement.required_grades or "").split(",")
            if g.strip()
        ]
        source_label = (
            "AI-assisted " if (payload.quality_source or "") == "ai_assisted" else ""
        )
        if not grades:
            record("quality", "grade", "matched", "no grade restriction")
        elif payload.grade is None:
            record(
                "quality",
                "grade",
                "missing",
                f"industry accepts grades {', '.join(grades)}; lot grade not declared",
            )
        elif payload.grade.strip().upper() in grades:
            record(
                "quality",
                "grade",
                "matched",
                f"{source_label}grade {payload.grade.upper()} accepted",
            )
        else:
            record(
                "quality",
                "grade",
                "unmet",
                f"accepts {', '.join(grades)}, lot is {payload.grade.upper()}",
            )

        # 4. Freshness compatibility -------------------------------------------------
        if requirement.min_freshness_pct is None:
            record("quality", "freshness", "matched", "no freshness threshold")
        elif payload.freshness_score is None:
            record(
                "quality",
                "freshness",
                "missing",
                f"requires freshness >= {requirement.min_freshness_pct}%",
            )
        elif payload.freshness_score >= requirement.min_freshness_pct:
            record(
                "quality",
                "freshness",
                "matched",
                f"{payload.freshness_score}% >= {requirement.min_freshness_pct}%",
            )
        else:
            record(
                "quality",
                "freshness",
                "unmet",
                f"{payload.freshness_score}% below required {requirement.min_freshness_pct}%",
            )

        # 5. Defects compatibility ---------------------------------------------------
        defect_limit = _defect_limit(industry.acceptable_defects)
        if defect_limit is None:
            record("quality", "defects", "matched", "no published defect tolerance")
        elif payload.defects_pct is None:
            record(
                "quality",
                "defects",
                "missing",
                f"tolerance is {industry.acceptable_defects!r}; lot defects not declared",
            )
        elif payload.defects_pct <= defect_limit:
            record(
                "quality",
                "defects",
                "matched",
                f"{payload.defects_pct}% within tolerance {defect_limit}%",
            )
        else:
            record(
                "quality",
                "defects",
                "unmet",
                f"{payload.defects_pct}% exceeds tolerance {defect_limit}%",
            )

        # 6. Quantity and remaining capacity ----------------------------------------
        minimum = float(requirement.min_quantity_kg or 0)
        maximum = (
            float(requirement.max_quantity_kg)
            if requirement.max_quantity_kg is not None
            else None
        )
        capacity = (
            float(requirement.total_quantity_kg)
            if requirement.total_quantity_kg is not None
            else None
        )
        if payload.quantity_kg is None:
            record("quantity", "quantity", "missing", "lot quantity not declared")
        else:
            qty = float(payload.quantity_kg)
            problems: List[str] = []
            if qty < minimum:
                problems.append(f"{qty} kg below minimum {minimum} kg")
            if maximum is not None and qty > maximum:
                problems.append(f"{qty} kg above maximum {maximum} kg")
            if capacity is not None and qty > capacity:
                problems.append(
                    f"{qty} kg exceeds remaining procurement capacity {capacity} kg"
                )
            if problems:
                record("quantity", "quantity", "unmet", "; ".join(problems))
            else:
                span = (
                    f"{minimum}-{maximum} kg"
                    if maximum is not None
                    else f">= {minimum} kg"
                )
                if capacity is not None:
                    span += f" (remaining capacity {capacity} kg)"
                record("quantity", "quantity", "matched", f"{qty} kg within {span}")

        # 7. Preferred location ------------------------------------------------------
        pref_state = requirement.preferred_state or industry.state
        pref_district = requirement.preferred_district or industry.district
        if not pref_state and not pref_district:
            record("location", "location", "matched", "no preferred location published")
        elif payload.state is None:
            record(
                "location",
                "location",
                "missing",
                f"prefers {pref_district or pref_state}; lot location not declared",
            )
        elif pref_state and payload.state.lower() != pref_state.lower():
            record(
                "location",
                "location",
                "unmet",
                f"prefers state {pref_state}, lot is {payload.state}",
            )
        elif pref_district and payload.district is None:
            record(
                "location",
                "location",
                "missing",
                f"prefers district {pref_district}; lot district not declared",
            )
        elif (
            pref_district
            and payload.district
            and payload.district.lower() != pref_district.lower()
        ):
            record(
                "location",
                "location",
                "unmet",
                f"prefers district {pref_district}, lot is {payload.district}",
            )
        else:
            record("location", "location", "matched", "location compatible")

        # 8. Distance ----------------------------------------------------------------
        requirement_limit = requirement.max_distance_km
        effective_limit = requirement_limit
        if payload.max_distance_km is not None and (
            effective_limit is None or payload.max_distance_km < effective_limit
        ):
            effective_limit = payload.max_distance_km
        if industry.latitude is None or industry.longitude is None:
            distance_note = "Distance unavailable: the industry has not published coordinates."
            if effective_limit is not None:
                missing.append("industry_coordinates")
                record(
                    "distance",
                    "distance",
                    "missing",
                    f"{effective_limit} km limit cannot be verified without industry coordinates",
                )
            else:
                record("distance", "distance", "not_applicable", distance_note)
        elif payload.latitude is None or payload.longitude is None:
            distance_note = "Distance unavailable: the lot has no published coordinates."
            if effective_limit is not None:
                missing.append("farmer_coordinates")
                record(
                    "distance",
                    "distance",
                    "missing",
                    f"{effective_limit} km limit cannot be verified without lot coordinates",
                )
            else:
                record("distance", "distance", "not_applicable", distance_note)
        else:
            distance_km = _haversine_km(
                industry.latitude, industry.longitude, payload.latitude, payload.longitude
            )
            if effective_limit is None:
                record(
                    "distance",
                    "distance",
                    "matched",
                    f"{distance_km} km away (no distance limit published)",
                )
            elif distance_km <= effective_limit:
                record(
                    "distance",
                    "distance",
                    "matched",
                    f"{distance_km} km within {effective_limit} km limit",
                )
            else:
                record(
                    "distance",
                    "distance",
                    "unmet",
                    f"{distance_km} km exceeds {effective_limit} km limit",
                )

        # 9. Price -------------------------------------------------------------------
        offered = MatchingService._price_per_kg(
            requirement.offered_price_per_kg, requirement.price_unit
        )
        range_min = MatchingService._price_per_kg(
            requirement.min_price_per_kg, requirement.price_unit
        )
        range_max = MatchingService._price_per_kg(
            requirement.max_price_per_kg, requirement.price_unit
        )
        ceiling = offered if offered is not None else range_max or range_min
        price_type = (requirement.price_type or "indicative").lower()
        price_note = (
            "Indicative price only; it is not a confirmed buying offer."
            if price_type == "indicative"
            else "Buyer-confirmed price basis; a match is still not a purchase contract."
        )
        if ceiling is None:
            missing.append("industry_price")
            record("price", "price", "missing", "industry has not published a price")
        elif payload.asking_price_per_kg is None:
            missing.append("farmer_price")
            record(
                "price",
                "price",
                "missing",
                f"published {price_type} price is available; lot asking price not declared",
            )
        else:
            asking = float(payload.asking_price_per_kg)
            if asking <= ceiling:
                detail = (
                    f"asking Rs {asking}/kg within published {price_type} price "
                    f"Rs {ceiling}/kg"
                )
                if range_min is not None and asking < range_min:
                    detail += f" (below the published minimum Rs {range_min}/kg)"
                record("price", "price", "matched", detail)
            else:
                record(
                    "price",
                    "price",
                    "unmet",
                    f"asking Rs {asking}/kg exceeds published {price_type} price "
                    f"Rs {ceiling}/kg",
                )

        # 10. Procurement availability (processing purpose and pickup) ---------------
        purpose = requirement.processing_purpose or industry.processing_purpose
        if purpose:
            record(
                "availability", "processing", "matched", f"processing purpose: {purpose}"
            )
        else:
            record(
                "availability", "processing", "missing", "processing purpose not published"
            )

        if industry.pickup_available is True:
            record("availability", "pickup", "matched", "industry arranges pickup")
        elif industry.pickup_available is False:
            record(
                "availability",
                "pickup",
                "unmet",
                "industry does not offer pickup; farmer delivery required",
            )
        else:
            record(
                "availability", "pickup", "missing", "pickup availability not published"
            )

        # Weighted, explainable score -------------------------------------------------
        weights = MatchingService._weights(payload)
        breakdown: List[MatchScoreFactor] = []
        weight_total = 0.0
        contribution_total = 0.0
        for factor in DEFAULT_MATCH_WEIGHTS:
            entries = factor_entries.get(factor, [])
            status, detail = MatchingService._factor_status(entries)
            weight = float(weights.get(factor, 0.0))
            contribution = 0.0
            if status == "not_applicable":
                detail = detail or "No applicable requirement."
            else:
                weight_total += weight
                if status == "matched":
                    contribution = weight
                    contribution_total += weight
            breakdown.append(
                MatchScoreFactor(
                    factor=factor,
                    label=MatchingService.FACTOR_LABELS.get(factor, factor),
                    weight=round(weight, 4),
                    status=status,
                    contribution=round(contribution, 4),
                    detail=detail,
                )
            )

        score = (
            round(100.0 * contribution_total / weight_total, 1)
            if weight_total > 0
            else None
        )

        # Any explicit incompatibility rejects the match. Missing information never
        # counts as success and never as rejection: the outcome is "partial".
        if failed:
            status = "not_matched"
        elif missing:
            status = "partial"
        else:
            status = "matched"

        procurement_ok = (
            _requirement_current(requirement)
            and industry.is_active
            and industry.verification == VerificationStatus.VERIFIED
            and industry.data_origin != DataOrigin.DEMONSTRATION
        )
        commodity_ok = requirement.crop_id == payload.crop_id
        eligible = bool(procurement_ok and commodity_ok)

        matched_labels = [
            item.label
            for item in breakdown
            if item.status == "matched" and item.contribution > 0
        ]
        unmet_labels = [item.label for item in breakdown if item.status == "unmet"]
        missing_labels = [item.label for item in breakdown if item.status == "missing"]
        if eligible:
            explanation = (
                f"Recommended for {industry.industry_name}: "
                + (
                    "satisfies " + ", ".join(matched_labels)
                    if matched_labels
                    else "no weighted factor is fully satisfied"
                )
                + "."
            )
        else:
            explanation = (
                f"Not an eligible opportunity: {industry.industry_name} is not currently "
                "verified, active and accepting the listed commodity."
            )
        if unmet_labels:
            explanation += f" Not satisfied: {', '.join(unmet_labels)}."
        if missing_labels:
            explanation += (
                f" Missing information: {', '.join(missing_labels)}; it is treated as "
                "unknown, not as a pass."
            )
        if distance_note:
            explanation += f" {distance_note}"
        explanation += (
            " The score is a weighted rule-based comparison, not an AI accuracy "
            "percentage and not a guarantee of purchase."
        )

        reasons = [f"{c.criterion}: {c.detail}" for c in matched]
        if distance_km is not None:
            reasons.append(f"distance: {distance_km} km from the facility")

        return MatchResult(
            industry_id=industry.id,
            industry_name=industry.industry_name,
            requirement_id=requirement.id,
            industry_category=_text(industry.category),
            state=industry.state,
            district=industry.district,
            match_status=status,
            match_score=score,
            matched_criteria=matched,
            unmatched_criteria=unmatched,
            missing_information=missing,
            reasons=reasons,
            rejection_reasons=rejection_reasons,
            unmet_requirements=[item.label for item in breakdown if item.status == "unmet"],
            verification=_text(industry.verification),
            data_origin=_text(industry.data_origin),
            source="Industry requirement published by the buyer organisation.",
            contact_available=bool(industry.contact_phone or industry.contact_email),
            contact_phone=industry.contact_phone
            if industry.verification == VerificationStatus.VERIFIED
            else None,
            contact_email=industry.contact_email
            if industry.verification == VerificationStatus.VERIFIED
            else None,
            website=industry.website
            if industry.verification == VerificationStatus.VERIFIED
            else None,
            disclaimer=DISCLAIMER,
            eligible=eligible,
            score_breakdown=breakdown,
            explanation=explanation,
            distance_km=distance_km,
            quantity_kg=float(payload.quantity_kg)
            if payload.quantity_kg is not None
            else None,
            required_min_quantity_kg=minimum,
            required_max_quantity_kg=maximum,
            remaining_capacity_kg=capacity,
            required_grades=requirement.required_grades,
            min_freshness_pct=requirement.min_freshness_pct,
            max_distance_km=requirement_limit,
            offered_price_per_kg=offered,
            price_type=price_type,
            price_note=price_note,
            quality_source=payload.quality_source or "farmer_declared",
            quality_certified=False,
        )

    @staticmethod
    def sort_results(
        results: List[MatchResult], sort_by: str = "score"
    ) -> List[MatchResult]:
        rank = {"matched": 0, "partial": 1, "not_matched": 2}
        if sort_by == "distance":
            return sorted(
                results,
                key=lambda item: (
                    item.distance_km is None,
                    item.distance_km if item.distance_km is not None else float("inf"),
                    rank.get(item.match_status, 3),
                    -(item.match_score or 0.0),
                ),
            )
        return sorted(
            results,
            key=lambda item: (
                rank.get(item.match_status, 3),
                -(item.match_score or 0.0),
                item.distance_km is None,
                item.distance_km if item.distance_km is not None else float("inf"),
            ),
        )

    @staticmethod
    def payload_from_listing(listing: ProduceListing) -> MatchRequest:
        analysis = listing.quality_analysis
        grade = _text(listing.grade) or (
            _text(analysis.batch_grade) if analysis is not None else None
        )
        asking = (
            float(listing.asking_price_per_kg)
            if listing.asking_price_per_kg is not None
            else None
        )
        return MatchRequest(
            crop_id=listing.crop_id,
            variety=listing.variety,
            grade=grade or None,
            freshness_score=listing.freshness_score,
            quantity_kg=float(listing.quantity_kg),
            asking_price_per_kg=asking if asking and asking > 0 else None,
            state=listing.state,
            district=listing.district,
            quality_source=MatchingService._quality_source(listing),
            quality_certified=False,
        )

    @staticmethod
    def listing_result(
        listing: ProduceListing,
        result: MatchResult,
        requirement: IndustryRequirement,
    ) -> ListingMatchResult:
        """Project a farmer listing without exposing private farmer identity."""
        return ListingMatchResult(
            listing_id=listing.id,
            listing_code=listing.listing_code,
            title=listing.title,
            crop_id=listing.crop_id,
            variety=listing.variety,
            grade=_text(listing.grade)
            or (
                _text(listing.quality_analysis.batch_grade)
                if listing.quality_analysis is not None
                else None
            ),
            freshness_label=listing.freshness_label,
            freshness_score=listing.freshness_score,
            quantity_kg=float(listing.quantity_kg),
            unit=listing.unit or "kg",
            available_from=_iso(listing.available_from),
            available_until=_iso(listing.available_until),
            state=listing.state,
            district=listing.district,
            village=listing.village,
            collection_location=listing.collection_location,
            asking_price_per_kg=float(listing.asking_price_per_kg)
            if listing.asking_price_per_kg is not None
            else None,
            price_unit=listing.price_unit or "INR_per_kg",
            quality_source=result.quality_source,
            quality_certified=False,
            distance_km=result.distance_km,
            match_status=result.match_status,
            match_score=result.match_score,
            eligible=result.eligible,
            matched_criteria=result.matched_criteria,
            unmatched_criteria=result.unmatched_criteria,
            missing_information=result.missing_information,
            reasons=result.reasons,
            rejection_reasons=result.rejection_reasons,
            unmet_requirements=result.unmet_requirements,
            score_breakdown=result.score_breakdown,
            explanation=f"Listing {listing.listing_code}: {result.explanation}",
            disclaimer=DISCLAIMER,
        )

    @staticmethod
    def match_requirement_listings(
        db: Session,
        user,
        requirement_id: int,
        *,
        state: Optional[str] = None,
        district: Optional[str] = None,
        min_quantity_kg: Optional[float] = None,
        grade: Optional[str] = None,
        sort_by: str = "score",
        eligible_only: bool = False,
        min_score: Optional[float] = None,
    ) -> RequirementMatchListResponse:
        """Find currently-published farmer listings for one owned requirement.

        Only the owning buyer (or an administrator) may call this. The
        requirement and industry are revalidated before any listing is read.
        """
        RequirementService.expire_due(db)
        expire_due_listings(db)

        role = RequirementService._actor_role(user)
        if role == UserRole.ADMIN.value:
            requirement = RequirementService.get_for_read(db, requirement_id, user)
        elif role == UserRole.BUYER.value:
            from backend.app.core.deps import _approved_buyer_guard

            _approved_buyer_guard(user, db)
            requirement, _industry = RequirementService._owned(
                db, user.id, requirement_id
            )
        else:
            raise IndustryNotFoundError("Requirement not found.")

        industry = requirement.industry or IndustryService.get(
            db, requirement.industry_id
        )
        if not _requirement_current(requirement):
            raise IndustryInvalidError(
                "This procurement requirement is not currently published and cannot be matched."
            )
        if (
            industry.verification != VerificationStatus.VERIFIED
            or not industry.is_active
            or industry.data_origin == DataOrigin.DEMONSTRATION
        ):
            raise IndustryInvalidError(
                "This industry is not currently eligible for procurement matching."
            )

        today = date.today()
        query = db.query(ProduceListing).filter(
            ProduceListing.crop_id == requirement.crop_id,
            ProduceListing.status.in_(OPEN_LISTING_STATUSES),
            ProduceListing.quantity_kg > 0,
            (ProduceListing.available_from.is_(None))
            | (ProduceListing.available_from <= today),
            (ProduceListing.available_until.is_(None))
            | (ProduceListing.available_until >= today),
        )
        if state:
            query = query.filter(func.lower(ProduceListing.state) == state.strip().lower())
        if district:
            query = query.filter(
                func.lower(ProduceListing.district) == district.strip().lower()
            )
        if min_quantity_kg is not None:
            query = query.filter(ProduceListing.quantity_kg >= min_quantity_kg)
        if grade:
            query = query.filter(func.upper(ProduceListing.grade) == grade.strip().upper())

        items: List[ListingMatchResult] = []
        for listing in query.order_by(ProduceListing.updated_at.desc()).all():
            payload = MatchingService.payload_from_listing(listing)
            result = MatchingService.evaluate(industry, requirement, payload)
            item = MatchingService.listing_result(listing, result, requirement)
            if eligible_only and not item.eligible:
                continue
            if min_score is not None and (
                item.match_score is None or item.match_score < min_score
            ):
                continue
            items.append(item)

        rank = {"matched": 0, "partial": 1, "not_matched": 2}
        if sort_by == "distance":
            items.sort(
                key=lambda item: (
                    item.distance_km is None,
                    item.distance_km if item.distance_km is not None else float("inf"),
                    rank.get(item.match_status, 3),
                    -(item.match_score or 0.0),
                )
            )
        else:
            items.sort(
                key=lambda item: (
                    rank.get(item.match_status, 3),
                    -(item.match_score or 0.0),
                    item.distance_km is None,
                    item.distance_km if item.distance_km is not None else float("inf"),
                )
            )

        return RequirementMatchListResponse(
            requirement_id=requirement.id,
            industry_id=industry.id,
            total=len(items),
            eligible_total=sum(1 for item in items if item.eligible),
            sort_by=sort_by,
            items=items,
        )
