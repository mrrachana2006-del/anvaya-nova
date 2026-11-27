"""Industry discovery, requirements and matching (Phase B).

No industry data is invented here: rows come from buyer registrations or from
explicitly-labelled demonstration records already present in the database.
"""
from __future__ import annotations

import math
import re
from datetime import date
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from backend.app.database.domain.enums import (
    DataOrigin,
    IndustryCategory,
    VerificationStatus,
)
from backend.app.database.domain.identity import BuyerProfile, Industry, IndustryRequirement
from backend.app.schemas.industries import (
    ContactDetailsOut,
    IndustryCreate,
    IndustryOut,
    IndustryRequirementCreate,
    IndustryRequirementOut,
    IndustryRequirementUpdate,
    IndustryUpdate,
    MatchCriterion,
    MatchRequest,
    MatchResult,
)

DISCLAIMER = (
    "A match is an algorithmic comparison of published requirements against your declared "
    "produce. It is not an offer, reservation or confirmed purchase. Confirm terms directly "
    "or through the procurement workflow."
)

CATEGORY_VALUES = {c.value for c in IndustryCategory}


class IndustryNotFoundError(LookupError):
    pass


class IndustryInvalidError(ValueError):
    pass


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
    if not req.is_active:
        return False
    if req.valid_from and req.valid_from > today:
        return False
    if req.valid_to and req.valid_to < today:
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
    def create(db: Session, user_id: int, payload: IndustryCreate) -> Industry:
        buyer_id = IndustryService._require_buyer(db, user_id)
        if payload.category not in CATEGORY_VALUES:
            raise IndustryInvalidError(
                f"Unknown industry category. Allowed: {', '.join(sorted(CATEGORY_VALUES))}"
            )
        industry = Industry(
            buyer_id=buyer_id,
            industry_name=payload.industry_name.strip(),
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
    def list_mine(db: Session, user_id: int) -> List[Industry]:
        buyer_id = _buyer_id_for_user(db, user_id)
        if buyer_id is None:
            return []
        return (
            db.query(Industry)
            .options(joinedload(Industry.requirements))
            .filter(Industry.buyer_id == buyer_id)
            .order_by(Industry.industry_name)
            .all()
        )

    @staticmethod
    def list_pending(db: Session) -> List[Industry]:
        return (
            db.query(Industry)
            .options(joinedload(Industry.requirements))
            .filter(Industry.verification == VerificationStatus.PENDING)
            .order_by(Industry.created_at)
            .all()
        )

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
        for field in (
            "industry_name",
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
            "is_active",
        ):
            value = getattr(payload, field, None)
            if value is not None:
                setattr(industry, field, value)
        db.commit()
        db.refresh(industry)
        return industry

    @staticmethod
    def verify(db: Session, industry_id: int, approved: bool) -> Industry:
        industry = IndustryService.get(db, industry_id)
        if industry.data_origin == DataOrigin.DEMONSTRATION:
            raise IndustryInvalidError(
                "Demonstration records cannot be verified as real facilities."
            )
        industry.verification = (
            VerificationStatus.VERIFIED if approved else VerificationStatus.REJECTED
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
            created_at=_iso(req.created_at) or "",
            updated_at=_iso(req.updated_at) or "",
        )

    @staticmethod
    def to_out(industry: Industry, include_contact: bool = False) -> IndustryOut:
        verified = industry.verification == VerificationStatus.VERIFIED
        requirements = [
            IndustryService.requirement_out(req)
            for req in (industry.requirements or [])
            if req.is_active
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
            data_origin=_text(industry.data_origin),
            verification=_text(industry.verification),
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
    def create(
        db: Session, user_id: int, industry_id: int, payload: IndustryRequirementCreate
    ) -> IndustryRequirement:
        industry = IndustryService.get_for_owner(db, user_id, industry_id)
        if industry.verification != VerificationStatus.VERIFIED:
            raise IndustryInvalidError(
                "Unapproved industries cannot publish active requirements."
            )
        IndustryService._require_buyer(db, user_id)
        RequirementService._validate_crop(db, payload.crop_id)
        if payload.max_quantity_kg is not None and payload.max_quantity_kg < payload.min_quantity_kg:
            raise IndustryInvalidError("max_quantity_kg must be greater than or equal to min_quantity_kg.")
        valid_from = RequirementService._parse_date(payload.valid_from, "valid_from")
        valid_to = RequirementService._parse_date(payload.valid_to, "valid_to")
        if valid_from and valid_to and valid_to < valid_from:
            raise IndustryInvalidError("valid_to must be on or after valid_from.")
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
            is_active=payload.is_active,
        )
        db.add(requirement)
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def update(
        db: Session, user_id: int, requirement_id: int, payload: IndustryRequirementUpdate
    ) -> IndustryRequirement:
        requirement = (
            db.query(IndustryRequirement)
            .filter(IndustryRequirement.id == requirement_id)
            .first()
        )
        if requirement is None:
            raise IndustryNotFoundError("Requirement not found.")
        industry = IndustryService.get_for_owner(db, user_id, requirement.industry_id)
        if industry.verification != VerificationStatus.VERIFIED:
            raise IndustryInvalidError(
                "Unapproved industries cannot publish active requirements."
            )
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
            "is_active",
        ):
            value = getattr(payload, field, None)
            if value is not None:
                setattr(requirement, field, value)
        if payload.valid_from is not None:
            requirement.valid_from = RequirementService._parse_date(payload.valid_from, "valid_from")
        if payload.valid_to is not None:
            requirement.valid_to = RequirementService._parse_date(payload.valid_to, "valid_to")
        if (
            requirement.max_quantity_kg is not None
            and requirement.max_quantity_kg < (requirement.min_quantity_kg or 0)
        ):
            raise IndustryInvalidError("max_quantity_kg must be greater than or equal to min_quantity_kg.")
        db.commit()
        db.refresh(requirement)
        return requirement

    @staticmethod
    def deactivate(db: Session, user_id: int, requirement_id: int) -> IndustryRequirement:
        return RequirementService.update(
            db, user_id, requirement_id, IndustryRequirementUpdate(is_active=False)
        )


class MatchingService:
    """Deterministic, explainable comparison of a farmer lot against requirements."""

    @staticmethod
    def resolve_request(
        db: Session, farmer_id: int, payload: MatchRequest
    ) -> MatchRequest:
        """Fill match inputs from a saved listing when listing_code is supplied."""
        if not payload.listing_code:
            if not payload.crop_id:
                raise IndustryInvalidError("Provide listing_code or crop_id.")
            return payload
        from backend.app.database.domain.agriculture import ProduceListing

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
        data = payload.model_dump()
        data.update(
            {
                "crop_id": listing.crop_id,
                "variety": payload.variety or listing.variety,
                "grade": payload.grade or _text(listing.grade) or None,
                "freshness_score": payload.freshness_score
                if payload.freshness_score is not None
                else listing.freshness_score,
                "quantity_kg": payload.quantity_kg
                if payload.quantity_kg is not None
                else float(listing.quantity_kg or 0),
                "asking_price_per_kg": payload.asking_price_per_kg
                if payload.asking_price_per_kg is not None
                else (float(listing.asking_price_per_kg) if listing.asking_price_per_kg is not None else None),
                "state": payload.state or listing.state,
                "district": payload.district or listing.district,
            }
        )
        return MatchRequest(**data)

    @staticmethod
    def match(db: Session, payload: MatchRequest) -> List[MatchResult]:
        query = (
            db.query(Industry)
            .options(joinedload(Industry.requirements))
            .filter(Industry.is_active.is_(True))
            .filter(Industry.verification == VerificationStatus.VERIFIED)
        )
        results: List[MatchResult] = []
        for industry in query.all():
            for requirement in industry.requirements or []:
                if requirement.crop_id != payload.crop_id:
                    continue
                if not _requirement_current(requirement):
                    continue
                results.append(MatchingService.evaluate(industry, requirement, payload))
        results.sort(
            key=lambda r: (r.match_status != "matched", -(r.match_score or 0.0))
        )
        return results

    @staticmethod
    def evaluate(
        industry: Industry, requirement: IndustryRequirement, payload: MatchRequest
    ) -> MatchResult:
        matched: List[MatchCriterion] = []
        unmatched: List[MatchCriterion] = []
        missing: List[str] = []
        rejection_reasons: List[str] = []
        failed: List[str] = []

        def ok(name: str, detail: str) -> None:
            matched.append(MatchCriterion(criterion=name, matched=True, detail=detail))

        def fail(name: str, detail: str) -> None:
            unmatched.append(MatchCriterion(criterion=name, matched=False, detail=detail))
            rejection_reasons.append(f"{name}: {detail}")
            failed.append(name)

        def need(name: str, detail: str) -> None:
            unmatched.append(MatchCriterion(criterion=name, matched=False, detail=detail))
            missing.append(name)

        # 1. Crop compatibility
        if requirement.crop_id == payload.crop_id:
            ok("crop", f"accepts {requirement.crop_id}")
        else:
            fail("crop", f"requires {requirement.crop_id}, lot is {payload.crop_id}")

        # 2. Variety compatibility
        if requirement.variety:
            if payload.variety is None:
                need("variety", f"industry requires variety '{requirement.variety}'")
            elif requirement.variety.lower() in payload.variety.lower():
                ok("variety", f"variety compatible with '{requirement.variety}'")
            else:
                fail("variety", f"requires '{requirement.variety}', lot is '{payload.variety}'")
        else:
            ok("variety", "no variety restriction")

        # 3. Grade compatibility
        grades = [g.strip().upper() for g in (requirement.required_grades or "").split(",") if g.strip()]
        if not grades:
            ok("grade", "no grade restriction")
        elif payload.grade is None:
            need("grade", f"industry accepts grades {', '.join(grades)}; lot grade not declared")
        elif payload.grade.strip().upper() in grades:
            ok("grade", f"grade {payload.grade.upper()} accepted")
        else:
            fail("grade", f"accepts {', '.join(grades)}, lot is {payload.grade.upper()}")

        # 4. Freshness compatibility
        if requirement.min_freshness_pct is None:
            ok("freshness", "no freshness threshold")
        elif payload.freshness_score is None:
            need("freshness", f"requires freshness >= {requirement.min_freshness_pct}%")
        elif payload.freshness_score >= requirement.min_freshness_pct:
            ok("freshness", f"{payload.freshness_score}% >= {requirement.min_freshness_pct}%")
        else:
            fail("freshness", f"{payload.freshness_score}% below required {requirement.min_freshness_pct}%")

        # 5. Defects compatibility (only when the industry publishes a tolerance)
        defect_limit = _defect_limit(industry.acceptable_defects)
        if defect_limit is None:
            ok("defects", "no published defect tolerance")
        elif payload.defects_pct is None:
            need("defects", f"tolerance is {industry.acceptable_defects!r}; lot defects not declared")
        elif payload.defects_pct <= defect_limit:
            ok("defects", f"{payload.defects_pct}% within tolerance {defect_limit}%")
        else:
            fail("defects", f"{payload.defects_pct}% exceeds tolerance {defect_limit}%")

        # 6. Quantity compatibility
        if payload.quantity_kg is None:
            need("quantity", "lot quantity not declared")
        else:
            qty = float(payload.quantity_kg)
            minimum = float(requirement.min_quantity_kg or 0)
            maximum = float(requirement.max_quantity_kg) if requirement.max_quantity_kg is not None else None
            if qty < minimum:
                fail("quantity", f"{qty} kg below minimum {minimum} kg")
            elif maximum is not None and qty > maximum:
                fail("quantity", f"{qty} kg above maximum {maximum} kg")
            else:
                span = f"{minimum}-{maximum} kg" if maximum is not None else f">= {minimum} kg"
                ok("quantity", f"{qty} kg within {span}")

        # 7. Preferred location compatibility
        pref_state = requirement.preferred_state or industry.state
        pref_district = requirement.preferred_district or industry.district
        if not pref_state and not pref_district:
            ok("location", "no preferred location published")
        elif payload.state is None:
            need("location", f"prefers {pref_district or pref_state}; lot location not declared")
        elif pref_state and payload.state.lower() != pref_state.lower():
            fail("location", f"prefers state {pref_state}, lot is {payload.state}")
        elif (
            pref_district
            and payload.district
            and payload.district.lower() != pref_district.lower()
        ):
            fail("location", f"prefers district {pref_district}, lot is {payload.district}")
        else:
            ok("location", "location compatible")

        # 8. Distance compatibility (only with coordinates)
        distance_km = None
        if industry.latitude is None or industry.longitude is None:
            missing.append("industry_coordinates")
        elif payload.latitude is None or payload.longitude is None:
            missing.append("farmer_coordinates")
        else:
            distance_km = _haversine_km(
                industry.latitude, industry.longitude, payload.latitude, payload.longitude
            )
            limit = requirement.max_distance_km
            if limit is None:
                ok("distance", f"{distance_km} km away (no distance limit published)")
            elif distance_km <= limit:
                ok("distance", f"{distance_km} km within {limit} km limit")
            else:
                fail("distance", f"{distance_km} km exceeds {limit} km limit")

        # 9. Price compatibility (only when both sides published)
        if requirement.offered_price_per_kg is None:
            missing.append("industry_price")
        elif payload.asking_price_per_kg is None:
            missing.append("farmer_price")
        elif float(payload.asking_price_per_kg) <= float(requirement.offered_price_per_kg):
            ok(
                "price",
                f"asking Rs {payload.asking_price_per_kg}/kg <= offered Rs "
                f"{float(requirement.offered_price_per_kg)}/kg",
            )
        else:
            fail(
                "price",
                f"asking Rs {payload.asking_price_per_kg}/kg exceeds offered Rs "
                f"{float(requirement.offered_price_per_kg)}/kg",
            )

        # 10. Processing compatibility (declared purpose must exist and be non-trivial)
        purpose = requirement.processing_purpose or industry.processing_purpose
        if purpose:
            ok("processing", f"processing purpose: {purpose}")
        else:
            missing.append("processing_purpose")

        # 11. Pickup compatibility
        if industry.pickup_available is True:
            ok("pickup", "industry arranges pickup")
        elif industry.pickup_available is False:
            fail("pickup", "industry does not offer pickup; farmer delivery required")
        else:
            missing.append("pickup_availability")

        # Any explicit incompatibility rejects the match. Missing information never counts
        # as success and never as rejection: the outcome is "partial" instead.
        if failed:
            status = "not_matched"
        elif missing:
            status = "partial"
        else:
            status = "matched"

        evaluated = matched + unmatched
        score = round(100.0 * len(matched) / len(evaluated), 1) if evaluated else None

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
        )
