"""
Stage 6.5 — farmer enquiry and industry response service.

This module is intentionally a *communication* workflow. It never creates a
purchase offer, contract, committed quantity, payment or delivery record. Every
eligibility decision is delegated to the existing Stage 6.4 ``MatchingService``;
browser-supplied scores or eligibility claims are never accepted.
"""
from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Tuple

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.enquiries import (
    IndustryEnquiry,
    IndustryEnquiryEvent,
)
from backend.app.database.domain.enums import (
    DataOrigin,
    EnquiryStatus,
    UserRole,
    VerificationStatus,
)
from backend.app.database.domain.identity import (
    BuyerProfile,
    FarmerProfile,
    Industry,
    IndustryRequirement,
    User,
)
from backend.app.schemas.enquiries import (
    ENQUIRY_DISCLAIMER,
    EnquiryEventOut,
    EnquiryListingSnapshot,
    EnquiryOut,
    EnquiryRequirementSnapshot,
)
from backend.app.services.industries_service import (
    MatchingService,
    _requirement_current,
    requirement_status,
)
from backend.app.services.listings_service import OPEN_STATUS_VALUES
from backend.app.services.notifications_service import NotificationService

TERMINAL_STATUSES = (
    EnquiryStatus.ACCEPTED.value,
    EnquiryStatus.REJECTED.value,
    EnquiryStatus.WITHDRAWN.value,
)
# Live enquiry states where an actor may still progress the conversation.
ACTIVE_STATUSES = (
    EnquiryStatus.SUBMITTED.value,
    EnquiryStatus.UNDER_REVIEW.value,
    EnquiryStatus.INFORMATION_REQUESTED.value,
)
# A second enquiry is refused while any of these statuses exists for the same
# farmer/listing/requirement pair (accepted is included deliberately).
DUPLICATE_BLOCK_STATUSES = ACTIVE_STATUSES + (EnquiryStatus.ACCEPTED.value,)
ENQUIRY_STATUS_VALUES = tuple(status.value for status in EnquiryStatus)


class EnquiryNotFoundError(LookupError):
    """The enquiry does not exist *or* is not visible to this caller."""


class EnquiryInvalidError(ValueError):
    """The requested action is not valid in the current workflow state."""


class EnquiryConflictError(ValueError):
    """Optimistic concurrency or a simultaneous duplicate submission lost."""


class EnquiryPermissionError(PermissionError):
    """The authenticated actor may not perform this action."""


def _status_value(value) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _role(actor) -> Optional[str]:
    role = getattr(actor, "role", None)
    return getattr(role, "value", role)


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _text(value) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _num(value) -> Optional[float]:
    return float(value) if value is not None else None


def _enquiry_code() -> str:
    return f"ENQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _farmer_for_user(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _buyer_for_user(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


def _listing_current(listing: ProduceListing) -> bool:
    """Mirror the Stage 6.3/6.4 definition of a currently published listing."""
    today = date.today()
    if _status_value(listing.status) not in OPEN_STATUS_VALUES:
        return False
    if listing.quantity_kg is None or float(listing.quantity_kg) <= 0:
        return False
    if listing.available_from is not None and listing.available_from > today:
        return False
    if listing.available_until is not None and listing.available_until < today:
        return False
    return True


def _industry_eligible(industry: Industry) -> bool:
    return bool(
        industry.is_active
        and industry.verification == VerificationStatus.VERIFIED
        and industry.data_origin != DataOrigin.DEMONSTRATION
    )


class EnquiryService:
    """All enquiry reads and writes, including lifecycle validation."""

    # ------------------------------------------------------------------ #
    # Projection helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _query(db: Session):
        return db.query(IndustryEnquiry).options(
            joinedload(IndustryEnquiry.farmer).joinedload(FarmerProfile.user),
            joinedload(IndustryEnquiry.listing),
            joinedload(IndustryEnquiry.requirement),
            joinedload(IndustryEnquiry.industry),
        )

    @staticmethod
    def listing_snapshot(listing: ProduceListing) -> EnquiryListingSnapshot:
        return EnquiryListingSnapshot(
            listing_id=listing.id,
            listing_code=listing.listing_code,
            title=listing.title,
            crop_id=listing.crop_id,
            variety=listing.variety,
            grade=_status_value(listing.grade) or None,
            quantity_kg=_num(listing.quantity_kg),
            unit=listing.unit or "kg",
            available_from=_iso(listing.available_from),
            available_until=_iso(listing.available_until),
            state=listing.state,
            district=listing.district,
            village=listing.village,
            collection_location=listing.collection_location,
            asking_price_per_kg=_num(listing.asking_price_per_kg),
            price_unit=listing.price_unit or "INR_per_kg",
            status=_status_value(listing.status),
        )

    @staticmethod
    def requirement_snapshot(
        requirement: IndustryRequirement,
    ) -> EnquiryRequirementSnapshot:
        return EnquiryRequirementSnapshot(
            requirement_id=requirement.id,
            industry_id=requirement.industry_id,
            title=requirement.title,
            crop_id=requirement.crop_id,
            variety=requirement.variety,
            required_grades=requirement.required_grades or "A,B",
            min_quantity_kg=_num(requirement.min_quantity_kg) or 0.0,
            max_quantity_kg=_num(requirement.max_quantity_kg),
            offered_price_per_kg=_num(requirement.offered_price_per_kg),
            price_unit=requirement.price_unit or "INR_per_kg",
            price_type=requirement.price_type or "indicative",
            valid_from=_iso(requirement.valid_from),
            valid_to=_iso(requirement.valid_to),
            status=requirement_status(requirement),
        )

    @staticmethod
    def to_out(enquiry: IndustryEnquiry) -> EnquiryOut:
        farmer = enquiry.farmer
        owner = getattr(farmer, "user", None)
        industry = enquiry.industry
        status = _status_value(enquiry.status)
        return EnquiryOut(
            id=enquiry.id,
            enquiry_code=enquiry.enquiry_code,
            status=status,
            is_terminal=status in TERMINAL_STATUSES,
            awaits_farmer_response=status
            == EnquiryStatus.INFORMATION_REQUESTED.value,
            message=enquiry.message,
            last_response=enquiry.last_response,
            last_farmer_message=enquiry.last_farmer_message,
            version=int(enquiry.version or 1),
            farmer_id=enquiry.farmer_id,
            farmer_name=getattr(owner, "full_name", None),
            farmer_code=getattr(farmer, "farmer_code", None),
            listing_id=enquiry.listing_id,
            listing_code=enquiry.listing_code,
            industry_id=enquiry.industry_id,
            industry_name=getattr(industry, "industry_name", None),
            industry_category=_status_value(getattr(industry, "category", None)) or None,
            buyer_id=enquiry.buyer_id,
            requirement_id=enquiry.requirement_id,
            crop_id=enquiry.crop_id,
            quantity_kg=_num(enquiry.quantity_kg),
            listing=EnquiryService.listing_snapshot(enquiry.listing),
            requirement=EnquiryService.requirement_snapshot(enquiry.requirement),
            submitted_at=_iso(enquiry.submitted_at),
            review_started_at=_iso(enquiry.review_started_at),
            information_requested_at=_iso(enquiry.information_requested_at),
            accepted_at=_iso(enquiry.accepted_at),
            rejected_at=_iso(enquiry.rejected_at),
            withdrawn_at=_iso(enquiry.withdrawn_at),
            created_at=_iso(enquiry.created_at) or "",
            updated_at=_iso(enquiry.updated_at) or "",
            disclaimer=ENQUIRY_DISCLAIMER,
        )

    @staticmethod
    def event_out(event: IndustryEnquiryEvent) -> EnquiryEventOut:
        return EnquiryEventOut(
            id=event.id,
            enquiry_id=event.enquiry_id,
            action=event.action,
            from_status=event.from_status,
            to_status=event.to_status,
            actor_user_id=event.actor_user_id,
            actor_role=event.actor_role,
            reason=event.reason,
            message=event.message,
            created_at=_iso(event.created_at) or "",
        )

    @staticmethod
    def _record_event(
        db: Session,
        enquiry: IndustryEnquiry,
        *,
        action: str,
        from_status: Optional[str],
        to_status: Optional[str],
        actor: User,
        reason: Optional[str] = None,
        message: Optional[str] = None,
    ) -> IndustryEnquiryEvent:
        event = IndustryEnquiryEvent(
            enquiry_id=enquiry.id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_user_id=getattr(actor, "id", None),
            actor_role=_role(actor),
            reason=reason,
            message=message,
        )
        db.add(event)
        return event

    # ------------------------------------------------------------------ #
    # Eligibility (delegated to Stage 6.4)
    # ------------------------------------------------------------------ #
    @staticmethod
    def _evaluate(
        db: Session, listing: ProduceListing, requirement: IndustryRequirement
    ) -> Tuple[Industry, object]:
        """Revalidate a Stage 6.4 opportunity; never trust client claims."""
        industry = (
            db.query(Industry).filter(Industry.id == requirement.industry_id).first()
        )
        if industry is None:
            raise EnquiryInvalidError("The industry for this requirement no longer exists.")
        if not _requirement_current(requirement):
            raise EnquiryInvalidError(
                "This procurement requirement is no longer published and active."
            )
        if not _industry_eligible(industry):
            raise EnquiryInvalidError(
                "This industry is not currently verified, active and eligible for enquiries."
            )
        if listing.crop_id != requirement.crop_id:
            raise EnquiryInvalidError(
                "The listing commodity does not match the procurement requirement."
            )
        result = MatchingService.evaluate(
            industry, requirement, MatchingService.payload_from_listing(listing)
        )
        if not result.eligible:
            raise EnquiryInvalidError(
                "This opportunity is no longer an eligible Stage 6.4 match."
            )
        return industry, result

    @staticmethod
    def _revalidate_for_accept(
        db: Session, enquiry: IndustryEnquiry
    ) -> None:
        listing = db.get(ProduceListing, enquiry.listing_id)
        requirement = db.get(IndustryRequirement, enquiry.requirement_id)
        if listing is None or requirement is None:
            raise EnquiryInvalidError(
                "The listing or procurement requirement no longer exists; this enquiry cannot be accepted."
            )
        if listing.farmer_id != enquiry.farmer_id:
            raise EnquiryInvalidError(
                "The listing is no longer owned by the farmer who submitted this enquiry."
            )
        if not _listing_current(listing):
            raise EnquiryInvalidError(
                "The produce listing is no longer published, available or unexpired."
            )
        industry, _result = EnquiryService._evaluate(db, listing, requirement)
        if industry.id != enquiry.industry_id:
            raise EnquiryInvalidError(
                "The procurement requirement is no longer owned by this industry."
            )

    # ------------------------------------------------------------------ #
    # Creation and duplicate idempotency
    # ------------------------------------------------------------------ #
    @staticmethod
    def _find_duplicate(
        db: Session,
        farmer_id: int,
        listing_id: int,
        requirement_id: int,
    ) -> Optional[IndustryEnquiry]:
        return (
            EnquiryService._query(db)
            .filter(
                IndustryEnquiry.farmer_id == farmer_id,
                IndustryEnquiry.listing_id == listing_id,
                IndustryEnquiry.requirement_id == requirement_id,
                IndustryEnquiry.status.in_(DUPLICATE_BLOCK_STATUSES),
            )
            .order_by(IndustryEnquiry.id.desc())
            .first()
        )

    @staticmethod
    def create(
        db: Session, actor: User, *, listing_code: str, requirement_id: int,
        message: Optional[str],
    ) -> Tuple[IndustryEnquiry, bool]:
        farmer = _farmer_for_user(db, actor.id)
        if farmer is None:
            raise EnquiryPermissionError(
                "A farmer profile is required to send an enquiry."
            )
        listing = (
            db.query(ProduceListing)
            .filter(
                ProduceListing.listing_code == listing_code.strip(),
                ProduceListing.farmer_id == farmer.id,
            )
            .first()
        )
        if listing is None:
            raise EnquiryNotFoundError("Listing not found.")
        if not _listing_current(listing):
            raise EnquiryInvalidError(
                "Only a published, current listing can be used to send an enquiry."
            )
        requirement = (
            db.query(IndustryRequirement)
            .filter(IndustryRequirement.id == requirement_id)
            .first()
        )
        if requirement is None:
            raise EnquiryNotFoundError("Requirement not found.")
        industry, _result = EnquiryService._evaluate(db, listing, requirement)

        existing = EnquiryService._find_duplicate(
            db, farmer.id, listing.id, requirement.id
        )
        if existing is not None:
            return existing, False

        enquiry = IndustryEnquiry(
            enquiry_code=_enquiry_code(),
            farmer_id=farmer.id,
            listing_id=listing.id,
            listing_code=listing.listing_code,
            industry_id=industry.id,
            buyer_id=industry.buyer_id,
            requirement_id=requirement.id,
            crop_id=requirement.crop_id,
            quantity_kg=listing.quantity_kg,
            status=EnquiryStatus.SUBMITTED,
            message=_text(message),
            version=1,
            submitted_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.add(enquiry)
        try:
            db.flush()
        except IntegrityError as exc:  # simultaneous duplicate submission
            db.rollback()
            existing = EnquiryService._find_duplicate(
                db, farmer.id, listing.id, requirement.id
            )
            if existing is not None:
                return existing, False
            raise EnquiryConflictError(
                "A live enquiry already exists for this listing and requirement."
            ) from exc

        event = EnquiryService._record_event(
            db,
            enquiry,
            action="submitted",
            from_status=None,
            to_status=EnquiryStatus.SUBMITTED.value,
            actor=actor,
            message=enquiry.message,
        )
        NotificationService.notify_enquiry_event(
            db,
            enquiry,
            action="submitted",
            actor=actor,
            event=event,
        )
        db.commit()
        db.refresh(enquiry)
        return enquiry, True

    # ------------------------------------------------------------------ #
    # Scoped reads
    # ------------------------------------------------------------------ #
    @staticmethod
    def _status_counts(db: Session, filters) -> Dict[str, int]:
        counts = {value: 0 for value in ENQUIRY_STATUS_VALUES}
        rows = (
            db.query(IndustryEnquiry.status, sa.func.count(IndustryEnquiry.id))
            .filter(*filters)
            .group_by(IndustryEnquiry.status)
            .all()
        )
        for status, count in rows:
            counts[_status_value(status)] = int(count)
        return counts

    @staticmethod
    def _validate_status(status: Optional[str]) -> Optional[str]:
        if status is None or status == "":
            return None
        value = status.strip().lower()
        if value not in ENQUIRY_STATUS_VALUES:
            raise EnquiryInvalidError(
                f"Unknown enquiry status. Allowed: {', '.join(ENQUIRY_STATUS_VALUES)}."
            )
        return value

    @staticmethod
    def list_mine(
        db: Session,
        actor: User,
        *,
        page: int,
        page_size: int,
        status: Optional[str] = None,
        crop_id: Optional[str] = None,
    ):
        if _role(actor) != UserRole.FARMER.value:
            raise EnquiryPermissionError("Only farmers can view their own enquiries.")
        farmer = _farmer_for_user(db, actor.id)
        if farmer is None:
            raise EnquiryNotFoundError("Farmer profile not found.")
        status = EnquiryService._validate_status(status)
        base_filters = [IndustryEnquiry.farmer_id == farmer.id]
        if crop_id:
            base_filters.append(IndustryEnquiry.crop_id == crop_id.strip())
        query = EnquiryService._query(db).filter(*base_filters)
        if status:
            query = query.filter(IndustryEnquiry.status == status)
        total = query.count()
        items = (
            query.order_by(
                IndustryEnquiry.submitted_at.desc(), IndustryEnquiry.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return (
            total,
            items,
            EnquiryService._status_counts(
                db, [IndustryEnquiry.farmer_id == farmer.id] + (
                    [IndustryEnquiry.crop_id == crop_id.strip()] if crop_id else []
                )
            ),
        )

    @staticmethod
    def list_incoming(
        db: Session,
        actor: User,
        *,
        page: int,
        page_size: int,
        status: Optional[str] = None,
        crop_id: Optional[str] = None,
    ):
        role = _role(actor)
        if role == UserRole.FARMER.value:
            raise EnquiryPermissionError(
                "Farmers cannot view industry incoming enquiries."
            )
        filters = []
        if role == UserRole.BUYER.value:
            buyer = _buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise EnquiryPermissionError(
                    "Administrator approval is required before viewing incoming enquiries."
                )
            filters.append(IndustryEnquiry.buyer_id == buyer.id)
        elif role != UserRole.ADMIN.value:
            raise EnquiryPermissionError("This account cannot view enquiries.")
        status = EnquiryService._validate_status(status)
        base_filters = list(filters)
        if crop_id:
            base_filters.append(IndustryEnquiry.crop_id == crop_id.strip())
        query = EnquiryService._query(db).filter(*base_filters)
        if status:
            query = query.filter(IndustryEnquiry.status == status)
        total = query.count()
        items = (
            query.order_by(
                IndustryEnquiry.submitted_at.desc(), IndustryEnquiry.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items, EnquiryService._status_counts(db, base_filters)

    @staticmethod
    def _visible(db: Session, actor: User, enquiry_id: int) -> IndustryEnquiry:
        enquiry = EnquiryService._query(db).filter(
            IndustryEnquiry.id == enquiry_id
        ).first()
        if enquiry is None:
            raise EnquiryNotFoundError("Enquiry not found.")
        role = _role(actor)
        if role == UserRole.FARMER.value:
            farmer = _farmer_for_user(db, actor.id)
            if farmer is None or enquiry.farmer_id != farmer.id:
                raise EnquiryNotFoundError("Enquiry not found.")
            return enquiry
        if role == UserRole.BUYER.value:
            buyer = _buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise EnquiryPermissionError(
                    "Administrator approval is required before viewing enquiries."
                )
            if enquiry.buyer_id != buyer.id:
                raise EnquiryNotFoundError("Enquiry not found.")
            return enquiry
        if role == UserRole.ADMIN.value:
            return enquiry
        raise EnquiryPermissionError("This account cannot view enquiries.")

    @staticmethod
    def get(db: Session, actor: User, enquiry_id: int) -> IndustryEnquiry:
        return EnquiryService._visible(db, actor, enquiry_id)

    @staticmethod
    def history(db: Session, actor: User, enquiry_id: int) -> List[IndustryEnquiryEvent]:
        enquiry = EnquiryService._visible(db, actor, enquiry_id)
        return (
            db.query(IndustryEnquiryEvent)
            .filter(IndustryEnquiryEvent.enquiry_id == enquiry.id)
            .order_by(
                IndustryEnquiryEvent.created_at.asc(),
                IndustryEnquiryEvent.id.asc(),
            )
            .all()
        )

    # ------------------------------------------------------------------ #
    # Actor guards
    # ------------------------------------------------------------------ #
    @staticmethod
    def _for_industry(
        db: Session, actor: User, enquiry_id: int
    ) -> IndustryEnquiry:
        role = _role(actor)
        if role == UserRole.ADMIN.value:
            raise EnquiryPermissionError(
                "Administrators can view enquiry history but cannot act on behalf of an industry."
            )
        if role != UserRole.BUYER.value:
            raise EnquiryPermissionError(
                "Only the owning industry organisation can respond to an enquiry."
            )
        buyer = _buyer_for_user(db, actor.id)
        if buyer is None or not buyer.is_approved:
            raise EnquiryPermissionError(
                "Administrator approval is required before responding to enquiries."
            )
        enquiry = db.query(IndustryEnquiry).filter(
            IndustryEnquiry.id == enquiry_id
        ).first()
        if enquiry is None or enquiry.buyer_id != buyer.id:
            raise EnquiryNotFoundError("Enquiry not found.")
        return enquiry

    @staticmethod
    def _for_farmer(
        db: Session, actor: User, enquiry_id: int
    ) -> IndustryEnquiry:
        if _role(actor) != UserRole.FARMER.value:
            raise EnquiryPermissionError(
                "Only the farmer who submitted the enquiry can perform this action."
            )
        farmer = _farmer_for_user(db, actor.id)
        enquiry = db.query(IndustryEnquiry).filter(
            IndustryEnquiry.id == enquiry_id
        ).first()
        if enquiry is None or farmer is None or enquiry.farmer_id != farmer.id:
            raise EnquiryNotFoundError("Enquiry not found.")
        return enquiry

    @staticmethod
    def _check_version(
        enquiry: IndustryEnquiry, expected_version: Optional[int]
    ) -> None:
        if expected_version is not None and int(enquiry.version or 1) != int(
            expected_version
        ):
            raise EnquiryConflictError(
                "This enquiry was changed by another request. Reload it before acting."
            )

    @staticmethod
    def _apply(
        db: Session,
        enquiry: IndustryEnquiry,
        *,
        actor: User,
        target: EnquiryStatus,
        allowed_from,
        action: str,
        expected_version: Optional[int],
        reason: Optional[str] = None,
        message: Optional[str] = None,
        timestamp_field: Optional[str] = None,
    ) -> IndustryEnquiry:
        current = _status_value(enquiry.status)
        EnquiryService._check_version(enquiry, expected_version)
        if current == target.value:
            # Repeating the exact same successful action is idempotent and does
            # not append a duplicate history row.
            return enquiry
        if current in TERMINAL_STATUSES:
            raise EnquiryInvalidError(
                f"This enquiry is already {current.replace('_', ' ')} and cannot be reopened."
            )
        if current not in allowed_from:
            raise EnquiryInvalidError(
                f"Cannot {action.replace('_', ' ')} an enquiry that is "
                f"{current.replace('_', ' ')}."
            )
        enquiry.status = target
        if timestamp_field:
            setattr(
                enquiry,
                timestamp_field,
                datetime.now(timezone.utc).replace(tzinfo=None),
            )
        enquiry.version = int(enquiry.version or 1) + 1
        event = EnquiryService._record_event(
            db,
            enquiry,
            action=action,
            from_status=current,
            to_status=target.value,
            actor=actor,
            reason=reason,
            message=message,
        )
        NotificationService.notify_enquiry_event(
            db,
            enquiry,
            action=action,
            actor=actor,
            event=event,
            reason=reason,
            message=message,
        )
        db.commit()
        db.refresh(enquiry)
        return enquiry

    # ------------------------------------------------------------------ #
    # Industry actions
    # ------------------------------------------------------------------ #
    @staticmethod
    def review(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        expected_version: Optional[int] = None,
        message: Optional[str] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_industry(db, actor, enquiry_id)
        current = _status_value(enquiry.status)
        if current == EnquiryStatus.INFORMATION_REQUESTED.value:
            raise EnquiryInvalidError(
                "Additional information was requested; the farmer must respond before review resumes."
            )
        if current == EnquiryStatus.UNDER_REVIEW.value:
            return enquiry
        enquiry = EnquiryService._apply(
            db,
            enquiry,
            actor=actor,
            target=EnquiryStatus.UNDER_REVIEW,
            allowed_from=(EnquiryStatus.SUBMITTED.value,),
            action="reviewed",
            expected_version=expected_version,
            message=_text(message),
            timestamp_field="review_started_at",
        )
        return enquiry

    @staticmethod
    def request_information(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        reason: Optional[str],
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_industry(db, actor, enquiry_id)
        text = _text(reason) or _text(message)
        if not text:
            raise EnquiryInvalidError(
                "A reason describing the additional information needed is required."
            )
        current = _status_value(enquiry.status)
        EnquiryService._check_version(enquiry, expected_version)
        if current == EnquiryStatus.INFORMATION_REQUESTED.value:
            return enquiry
        enquiry = EnquiryService._apply(
            db,
            enquiry,
            actor=actor,
            target=EnquiryStatus.INFORMATION_REQUESTED,
            allowed_from=(
                EnquiryStatus.SUBMITTED.value,
                EnquiryStatus.UNDER_REVIEW.value,
            ),
            action="information_requested",
            expected_version=expected_version,
            reason=text,
            timestamp_field="information_requested_at",
        )
        enquiry.last_response = text
        db.commit()
        db.refresh(enquiry)
        return enquiry

    @staticmethod
    def respond(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        message: Optional[str],
        expected_version: Optional[int] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_industry(db, actor, enquiry_id)
        text = _text(message)
        if not text:
            raise EnquiryInvalidError("A response message is required.")
        current = _status_value(enquiry.status)
        EnquiryService._check_version(enquiry, expected_version)
        if current in TERMINAL_STATUSES:
            raise EnquiryInvalidError(
                f"This enquiry is already {current.replace('_', ' ')} and cannot receive a new response."
            )
        # Idempotent replay of the most recent identical response.
        last = (
            db.query(IndustryEnquiryEvent)
            .filter(IndustryEnquiryEvent.enquiry_id == enquiry.id)
            .order_by(IndustryEnquiryEvent.id.desc())
            .first()
        )
        if (
            last is not None
            and last.action == "responded"
            and last.message == text
            and last.actor_user_id == actor.id
        ):
            return enquiry
        enquiry.last_response = text
        enquiry.version = int(enquiry.version or 1) + 1
        event = EnquiryService._record_event(
            db,
            enquiry,
            action="responded",
            from_status=current,
            to_status=current,
            actor=actor,
            message=text,
        )
        NotificationService.notify_enquiry_event(
            db,
            enquiry,
            action="responded",
            actor=actor,
            event=event,
            message=text,
        )
        db.commit()
        db.refresh(enquiry)
        return enquiry

    @staticmethod
    def accept(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_industry(db, actor, enquiry_id)
        if _status_value(enquiry.status) == EnquiryStatus.ACCEPTED.value:
            return enquiry
        # Revalidate against live Stage 6.4 eligibility immediately before the
        # irreversible transition. A stale or incompatible enquiry is refused.
        EnquiryService._revalidate_for_accept(db, enquiry)
        enquiry = EnquiryService._apply(
            db,
            enquiry,
            actor=actor,
            target=EnquiryStatus.ACCEPTED,
            # Acceptance waits for the farmer to answer a pending information
            # request; otherwise the "awaits farmer response" state and an
            # accepted terminal record would contradict each other.
            allowed_from=(
                EnquiryStatus.SUBMITTED.value,
                EnquiryStatus.UNDER_REVIEW.value,
            ),
            action="accepted",
            expected_version=expected_version,
            message=_text(message),
            timestamp_field="accepted_at",
        )
        return enquiry

    @staticmethod
    def reject(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        reason: Optional[str],
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_industry(db, actor, enquiry_id)
        text = _text(reason) or _text(message)
        if not text:
            raise EnquiryInvalidError("A reason is required to reject an enquiry.")
        current = _status_value(enquiry.status)
        EnquiryService._check_version(enquiry, expected_version)
        if current == EnquiryStatus.REJECTED.value:
            return enquiry
        enquiry = EnquiryService._apply(
            db,
            enquiry,
            actor=actor,
            target=EnquiryStatus.REJECTED,
            allowed_from=ACTIVE_STATUSES,
            action="rejected",
            expected_version=expected_version,
            reason=text,
            timestamp_field="rejected_at",
        )
        enquiry.last_response = text
        db.commit()
        db.refresh(enquiry)
        return enquiry

    # ------------------------------------------------------------------ #
    # Farmer actions
    # ------------------------------------------------------------------ #
    @staticmethod
    def withdraw(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        reason: Optional[str] = None,
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_farmer(db, actor, enquiry_id)
        return EnquiryService._apply(
            db,
            enquiry,
            actor=actor,
            target=EnquiryStatus.WITHDRAWN,
            allowed_from=ACTIVE_STATUSES,
            action="withdrawn",
            expected_version=expected_version,
            reason=_text(reason) or _text(message),
            timestamp_field="withdrawn_at",
        )

    @staticmethod
    def provide_information(
        db: Session,
        actor: User,
        enquiry_id: int,
        *,
        message: Optional[str],
        expected_version: Optional[int] = None,
    ) -> IndustryEnquiry:
        enquiry = EnquiryService._for_farmer(db, actor, enquiry_id)
        text = _text(message)
        if not text:
            raise EnquiryInvalidError(
                "A message containing the requested information is required."
            )
        current = _status_value(enquiry.status)
        EnquiryService._check_version(enquiry, expected_version)
        if current == EnquiryStatus.UNDER_REVIEW.value and enquiry.last_farmer_message:
            # The information was already supplied and the enquiry moved on.
            return enquiry
        if current != EnquiryStatus.INFORMATION_REQUESTED.value:
            raise EnquiryInvalidError(
                "Additional information can only be supplied when the industry has requested it."
            )
        enquiry.status = EnquiryStatus.UNDER_REVIEW
        enquiry.last_farmer_message = text
        if enquiry.review_started_at is None:
            enquiry.review_started_at = datetime.now(timezone.utc).replace(tzinfo=None)
        enquiry.version = int(enquiry.version or 1) + 1
        event = EnquiryService._record_event(
            db,
            enquiry,
            action="information_provided",
            from_status=current,
            to_status=EnquiryStatus.UNDER_REVIEW.value,
            actor=actor,
            message=text,
        )
        NotificationService.notify_enquiry_event(
            db,
            enquiry,
            action="information_provided",
            actor=actor,
            event=event,
            message=text,
        )
        db.commit()
        db.refresh(enquiry)
        return enquiry
