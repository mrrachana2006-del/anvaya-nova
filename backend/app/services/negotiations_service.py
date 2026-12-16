"""Stage 6.6 — enquiry-originated negotiation service.

A negotiation always starts from an *accepted* Stage 6.5 enquiry. It records an
append-only sequence of proposals and counterproposals between the farmer and the
owning industry organisation. Proposal terms are immutable once created: a
counterproposal is a new row and the parent is marked ``countered``. Accepting a
proposal records negotiated terms only; an agreement is a separate, explicit
record and never confirms payment or physical delivery.

Authorisation mirrors Stage 6.5: a farmer sees only their own negotiations, a
buyer sees only negotiations owned by their organisation, and administrators may
read history but never act for either party.
"""
from __future__ import annotations

import secrets
from datetime import date, datetime, time, timezone
from typing import Dict, List, Optional, Tuple

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.enquiries import IndustryEnquiry
from backend.app.database.domain.enums import (
    DataOrigin,
    EnquiryStatus,
    NegotiationStatus,
    ProposalStatus,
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
from backend.app.database.domain.negotiations import (
    EnquiryNegotiation,
    EnquiryNegotiationEvent,
    EnquiryProposal,
)
from backend.app.schemas.negotiations import (
    NEGOTIATION_DISCLAIMER,
    NegotiationEventOut,
    NegotiationOut,
    ProposalCreate,
    ProposalOut,
)
from backend.app.services.listings_service import QUANTITY_UNITS, UNIT_TO_KG
from backend.app.services.notifications_service import NotificationService

NEGOTIATION_STATUS_VALUES = tuple(status.value for status in NegotiationStatus)
PROPOSAL_STATUS_VALUES = tuple(status.value for status in ProposalStatus)
TERMINAL_STATUSES = (
    NegotiationStatus.AGREED.value,
    NegotiationStatus.REJECTED.value,
    NegotiationStatus.CANCELLED.value,
    NegotiationStatus.EXPIRED.value,
)
ACTIVE_STATUSES = (
    NegotiationStatus.INITIATED.value,
    NegotiationStatus.NEGOTIATING.value,
    NegotiationStatus.PROPOSAL_SUBMITTED.value,
    NegotiationStatus.COUNTER_PROPOSED.value,
)
LIVE_PROPOSAL_STATUSES = (ProposalStatus.PENDING.value,)
NEGOTIATION_DISCLAIMER_TEXT = NEGOTIATION_DISCLAIMER


class NegotiationNotFoundError(LookupError):
    """The negotiation does not exist *or* is not visible to this caller."""


class NegotiationInvalidError(ValueError):
    """The requested action is not valid in the current workflow state."""


class NegotiationConflictError(ValueError):
    """Optimistic concurrency or a simultaneous duplicate submission lost."""


class NegotiationPermissionError(PermissionError):
    """The authenticated actor may not perform this action."""


# --------------------------------------------------------------------------- #
# Shared helpers (also used by the agreement service)
# --------------------------------------------------------------------------- #
def role_value(actor) -> Optional[str]:
    role = getattr(actor, "role", None)
    return getattr(role, "value", role)


def status_value(value) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def iso_value(value) -> Optional[str]:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def text_value(value) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def number(value) -> Optional[float]:
    return float(value) if value is not None else None


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def farmer_for_user(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def buyer_for_user(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


def industry_eligible(industry: Industry) -> bool:
    return bool(
        industry.is_active
        and industry.verification == VerificationStatus.VERIFIED
        and industry.data_origin != DataOrigin.DEMONSTRATION
    )


def _negotiation_code() -> str:
    return f"NEG-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _proposal_code() -> str:
    return f"PROP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _normalise_unit(unit: Optional[str]) -> str:
    value = (unit or "").strip().lower()
    if value == "ton":
        value = "tonne"
    if value not in QUANTITY_UNITS:
        raise NegotiationInvalidError("Unit must be one of: kg, quintal or tonne.")
    return value


def _parse_expiry(value: Optional[str]) -> Optional[datetime]:
    text = text_value(value)
    if text is None:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.combine(date.fromisoformat(text), time(23, 59, 59))
        except ValueError as exc:
            raise NegotiationInvalidError(
                "Expiry must be an ISO date or date-time."
            ) from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    if parsed <= now_utc():
        raise NegotiationInvalidError("The negotiation expiry must be in the future.")
    return parsed


class NegotiationService:
    """All negotiation reads/writes, including proposal lifecycle validation."""

    # ------------------------------------------------------------------ #
    # Query and projection helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _query(db: Session):
        return db.query(EnquiryNegotiation).options(
            joinedload(EnquiryNegotiation.farmer).joinedload(FarmerProfile.user),
            joinedload(EnquiryNegotiation.listing),
            joinedload(EnquiryNegotiation.requirement),
            joinedload(EnquiryNegotiation.industry),
            joinedload(EnquiryNegotiation.buyer),
            joinedload(EnquiryNegotiation.proposals),
            joinedload(EnquiryNegotiation.agreement),
        )

    @staticmethod
    def proposal_out(proposal: EnquiryProposal) -> ProposalOut:
        return ProposalOut(
            id=proposal.id,
            proposal_code=proposal.proposal_code,
            negotiation_id=proposal.negotiation_id,
            parent_proposal_id=proposal.parent_proposal_id,
            actor_user_id=proposal.actor_user_id,
            actor_role=proposal.actor_role,
            quantity=number(proposal.quantity_value) or 0.0,
            unit=proposal.unit or "kg",
            quantity_kg=number(proposal.quantity_kg) or 0.0,
            price_per_unit=number(proposal.price_per_unit) or 0.0,
            price_per_kg=number(proposal.price_per_kg) or 0.0,
            currency=proposal.currency or "INR",
            total_value=number(proposal.total_value) or 0.0,
            collection_or_delivery_date=iso_value(
                proposal.collection_or_delivery_date
            ),
            location=proposal.location,
            terms=proposal.terms,
            status=status_value(proposal.status),
            status_changed_at=iso_value(proposal.status_changed_at),
            created_at=iso_value(proposal.created_at) or "",
        )

    @staticmethod
    def to_out(negotiation: EnquiryNegotiation) -> NegotiationOut:
        farmer = negotiation.farmer
        owner = getattr(farmer, "user", None)
        industry = negotiation.industry
        listing = negotiation.listing
        requirement = negotiation.requirement
        buyer = negotiation.buyer
        proposal_rows = list(negotiation.proposals or [])
        latest = proposal_rows[-1] if proposal_rows else None
        agreement = getattr(negotiation, "agreement", None)
        status = status_value(negotiation.status)
        awaiting = None
        if latest is not None and status_value(latest.status) == ProposalStatus.PENDING.value:
            awaiting = "industry" if latest.actor_role == UserRole.FARMER.value else "farmer"
        return NegotiationOut(
            id=negotiation.id,
            negotiation_code=negotiation.negotiation_code,
            status=status,
            is_terminal=status in TERMINAL_STATUSES,
            awaiting_party=awaiting,
            version=int(negotiation.version or 1),
            enquiry_id=negotiation.enquiry_id,
            enquiry_code=getattr(negotiation.enquiry, "enquiry_code", None),
            farmer_id=negotiation.farmer_id,
            farmer_name=getattr(owner, "full_name", None),
            farmer_code=getattr(farmer, "farmer_code", None),
            listing_id=negotiation.listing_id,
            listing_code=negotiation.listing_code,
            listing_title=getattr(listing, "title", None),
            industry_id=negotiation.industry_id,
            industry_name=getattr(industry, "industry_name", None),
            buyer_id=negotiation.buyer_id,
            buyer_organization=getattr(buyer, "organization_name", None),
            requirement_id=negotiation.requirement_id,
            requirement_title=getattr(requirement, "title", None),
            crop_id=negotiation.crop_id,
            initiation_note=negotiation.initiation_note,
            expires_at=iso_value(negotiation.expires_at),
            agreed_at=iso_value(negotiation.agreed_at),
            rejected_at=iso_value(negotiation.rejected_at),
            expired_at=iso_value(negotiation.expired_at),
            cancelled_at=iso_value(negotiation.cancelled_at),
            cancelled_by_role=negotiation.cancelled_by_role,
            cancellation_reason=negotiation.cancellation_reason,
            proposal_count=len(proposal_rows),
            proposals=[NegotiationService.proposal_out(row) for row in proposal_rows],
            latest_proposal=(
                NegotiationService.proposal_out(latest) if latest is not None else None
            ),
            agreement_id=getattr(agreement, "id", None),
            agreement_code=getattr(agreement, "agreement_code", None),
            created_at=iso_value(negotiation.created_at) or "",
            updated_at=iso_value(negotiation.updated_at) or "",
            disclaimer=NEGOTIATION_DISCLAIMER_TEXT,
        )

    @staticmethod
    def event_out(event: EnquiryNegotiationEvent) -> NegotiationEventOut:
        return NegotiationEventOut(
            id=event.id,
            negotiation_id=event.negotiation_id,
            proposal_id=event.proposal_id,
            action=event.action,
            from_status=event.from_status,
            to_status=event.to_status,
            actor_user_id=event.actor_user_id,
            actor_role=event.actor_role,
            reason=event.reason,
            message=event.message,
            created_at=iso_value(event.created_at) or "",
        )

    @staticmethod
    def _record_event(
        db: Session,
        negotiation: EnquiryNegotiation,
        *,
        action: str,
        from_status: Optional[str],
        to_status: Optional[str],
        actor: Optional[User],
        proposal: Optional[EnquiryProposal] = None,
        reason: Optional[str] = None,
        message: Optional[str] = None,
    ) -> EnquiryNegotiationEvent:
        event = EnquiryNegotiationEvent(
            negotiation_id=negotiation.id,
            proposal_id=getattr(proposal, "id", None),
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_user_id=getattr(actor, "id", None),
            actor_role=role_value(actor) if actor is not None else "system",
            reason=reason,
            message=message,
        )
        db.add(event)
        return event

    # ------------------------------------------------------------------ #
    # Party and eligibility guards
    # ------------------------------------------------------------------ #
    @staticmethod
    def _party_of(db: Session, actor: User, negotiation: EnquiryNegotiation) -> str:
        """Return ``farmer`` or ``industry`` for an acting party."""
        role = role_value(actor)
        if role == UserRole.FARMER.value:
            farmer = farmer_for_user(db, actor.id)
            if farmer is None or negotiation.farmer_id != farmer.id:
                raise NegotiationNotFoundError("Negotiation not found.")
            return "farmer"
        if role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before negotiating."
                )
            if negotiation.buyer_id != buyer.id:
                raise NegotiationNotFoundError("Negotiation not found.")
            return "industry"
        if role == UserRole.ADMIN.value:
            raise NegotiationPermissionError(
                "Administrators can view negotiation history but cannot act on behalf of a party."
            )
        raise NegotiationPermissionError("This account cannot participate in negotiations.")

    @staticmethod
    def _assert_industry_eligible(negotiation: EnquiryNegotiation) -> None:
        industry = negotiation.industry
        if industry is None or not industry_eligible(industry):
            raise NegotiationInvalidError(
                "This industry is not currently verified, active and eligible for negotiations."
            )

    @staticmethod
    def _visible(db: Session, actor: User, negotiation_id: int) -> EnquiryNegotiation:
        negotiation = (
            NegotiationService._query(db)
            .filter(EnquiryNegotiation.id == negotiation_id)
            .first()
        )
        if negotiation is None:
            raise NegotiationNotFoundError("Negotiation not found.")
        role = role_value(actor)
        if role == UserRole.FARMER.value:
            farmer = farmer_for_user(db, actor.id)
            if farmer is None or negotiation.farmer_id != farmer.id:
                raise NegotiationNotFoundError("Negotiation not found.")
            return negotiation
        if role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before viewing negotiations."
                )
            if negotiation.buyer_id != buyer.id:
                raise NegotiationNotFoundError("Negotiation not found.")
            return negotiation
        if role == UserRole.ADMIN.value:
            return negotiation
        raise NegotiationPermissionError("This account cannot view negotiations.")

    @staticmethod
    def _for_party(
        db: Session, actor: User, negotiation_id: int
    ) -> Tuple[EnquiryNegotiation, str]:
        negotiation = NegotiationService._query(db).filter(
            EnquiryNegotiation.id == negotiation_id
        ).first()
        if negotiation is None:
            raise NegotiationNotFoundError("Negotiation not found.")
        party = NegotiationService._party_of(db, actor, negotiation)
        return negotiation, party

    @staticmethod
    def _check_version(
        negotiation: EnquiryNegotiation, expected_version: Optional[int]
    ) -> None:
        if expected_version is not None and int(negotiation.version or 1) != int(
            expected_version
        ):
            raise NegotiationConflictError(
                "This negotiation was changed by another request. Reload it before acting."
            )

    @staticmethod
    def _assert_active(negotiation: EnquiryNegotiation, action: str) -> None:
        current = status_value(negotiation.status)
        if current in TERMINAL_STATUSES:
            raise NegotiationInvalidError(
                f"This negotiation is already {current.replace('_', ' ')} and cannot be changed."
            )
        if current not in ACTIVE_STATUSES:
            raise NegotiationInvalidError(
                f"Cannot {action.replace('_', ' ')} a negotiation that is "
                f"{current.replace('_', ' ')}."
            )

    # ------------------------------------------------------------------ #
    # Expiry pass
    # ------------------------------------------------------------------ #
    @staticmethod
    def _expire_one(
        db: Session, negotiation: EnquiryNegotiation, *, commit: bool
    ) -> bool:
        if status_value(negotiation.status) not in ACTIVE_STATUSES:
            return False
        if negotiation.expires_at is None or negotiation.expires_at > now_utc():
            return False
        current = status_value(negotiation.status)
        now = now_utc()
        negotiation.status = NegotiationStatus.EXPIRED
        negotiation.expired_at = now
        negotiation.version = int(negotiation.version or 1) + 1
        for proposal in list(negotiation.proposals or []):
            if status_value(proposal.status) == ProposalStatus.PENDING.value:
                proposal.status = ProposalStatus.EXPIRED
                proposal.status_changed_at = now
                proposal.status_changed_by_user_id = None
                proposal.status_changed_by_role = "system"
        NegotiationService._record_event(
            db,
            negotiation,
            action="negotiation_expired",
            from_status=current,
            to_status=NegotiationStatus.EXPIRED.value,
            actor=None,
            reason="The negotiation reached its expiry date.",
        )
        if commit:
            db.commit()
            db.refresh(negotiation)
        return True

    @staticmethod
    def _expire_due(db: Session, filters=None) -> None:
        query = db.query(EnquiryNegotiation).options(
            joinedload(EnquiryNegotiation.proposals)
        ).filter(
            EnquiryNegotiation.status.in_(ACTIVE_STATUSES),
            EnquiryNegotiation.expires_at.isnot(None),
            EnquiryNegotiation.expires_at <= now_utc(),
        )
        if filters is not None:
            query = query.filter(*filters)
        rows = query.all()
        if not rows:
            return
        for row in rows:
            NegotiationService._expire_one(db, row, commit=False)
        db.commit()

    # ------------------------------------------------------------------ #
    # Creation
    # ------------------------------------------------------------------ #
    @staticmethod
    def _validate_create_origin(
        db: Session, actor: User, enquiry: IndustryEnquiry
    ) -> Industry:
        role = role_value(actor)
        if role == UserRole.FARMER.value:
            farmer = farmer_for_user(db, actor.id)
            if farmer is None or enquiry.farmer_id != farmer.id:
                raise NegotiationNotFoundError("Enquiry not found.")
        elif role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before starting a negotiation."
                )
            if enquiry.buyer_id != buyer.id:
                raise NegotiationNotFoundError("Enquiry not found.")
        else:
            raise NegotiationPermissionError(
                "Only the farmer or the owning industry can start a negotiation."
            )
        if status_value(enquiry.status) != EnquiryStatus.ACCEPTED.value:
            raise NegotiationInvalidError(
                "A negotiation can start only from an accepted enquiry."
            )
        listing = db.get(ProduceListing, enquiry.listing_id)
        requirement = db.get(IndustryRequirement, enquiry.requirement_id)
        if listing is None or requirement is None:
            raise NegotiationInvalidError(
                "The listing or procurement requirement for this enquiry no longer exists."
            )
        if listing.farmer_id != enquiry.farmer_id:
            raise NegotiationInvalidError(
                "The listing is no longer owned by the farmer who submitted the enquiry."
            )
        if requirement.industry_id != enquiry.industry_id:
            raise NegotiationInvalidError(
                "The procurement requirement is no longer owned by this industry."
            )
        industry = db.get(Industry, enquiry.industry_id)
        if industry is None or not industry_eligible(industry):
            raise NegotiationInvalidError(
                "This industry is not currently verified, active and eligible for negotiations."
            )
        return industry

    @staticmethod
    def _existing_for_enquiry(
        db: Session, enquiry_id: int
    ) -> Optional[EnquiryNegotiation]:
        return (
            NegotiationService._query(db)
            .filter(EnquiryNegotiation.enquiry_id == enquiry_id)
            .first()
        )

    @staticmethod
    def create(
        db: Session,
        actor: User,
        *,
        enquiry_id: int,
        message: Optional[str] = None,
        expires_at: Optional[str] = None,
        initial_proposal: Optional[ProposalCreate] = None,
    ) -> Tuple[EnquiryNegotiation, bool]:
        enquiry = db.query(IndustryEnquiry).filter(
            IndustryEnquiry.id == enquiry_id
        ).first()
        if enquiry is None:
            raise NegotiationNotFoundError("Enquiry not found.")
        industry = NegotiationService._validate_create_origin(db, actor, enquiry)

        existing = NegotiationService._existing_for_enquiry(db, enquiry.id)
        if existing is not None:
            return existing, False

        expiry = _parse_expiry(expires_at)
        negotiation = EnquiryNegotiation(
            negotiation_code=_negotiation_code(),
            enquiry_id=enquiry.id,
            farmer_id=enquiry.farmer_id,
            listing_id=enquiry.listing_id,
            listing_code=enquiry.listing_code,
            industry_id=enquiry.industry_id,
            buyer_id=enquiry.buyer_id,
            requirement_id=enquiry.requirement_id,
            crop_id=enquiry.crop_id,
            status=NegotiationStatus.INITIATED,
            initiation_note=text_value(message),
            expires_at=expiry,
            version=1,
        )
        db.add(negotiation)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            existing = NegotiationService._existing_for_enquiry(db, enquiry.id)
            if existing is not None:
                return existing, False
            raise NegotiationConflictError(
                "A negotiation already exists for this enquiry."
            ) from exc

        NegotiationService._record_event(
            db,
            negotiation,
            action="negotiation_initiated",
            from_status=None,
            to_status=NegotiationStatus.INITIATED.value,
            actor=actor,
            message=negotiation.initiation_note,
        )

        if initial_proposal is not None:
            NegotiationService._add_proposal(
                db, negotiation, actor, initial_proposal, parent=None
            )

        db.commit()
        db.refresh(negotiation)
        return negotiation, True

    # ------------------------------------------------------------------ #
    # Proposal validation and creation
    # ------------------------------------------------------------------ #
    @staticmethod
    def _validate_terms(
        db: Session,
        negotiation: EnquiryNegotiation,
        payload: ProposalCreate,
    ) -> Dict[str, object]:
        unit = _normalise_unit(payload.unit)
        quantity = float(payload.quantity)
        price = float(payload.price_per_unit)
        if abs(round(quantity, 3) - quantity) > 1e-9:
            raise NegotiationInvalidError(
                "Quantity may have at most three decimal places."
            )
        if abs(round(price, 2) - price) > 1e-9:
            raise NegotiationInvalidError(
                "Price may have at most two decimal places (INR paise)."
            )
        currency = (payload.currency or "").strip().upper()
        if currency != "INR":
            raise NegotiationInvalidError("Only INR currency is supported.")
        factor = UNIT_TO_KG[unit]
        quantity_kg = round(quantity * factor, 2)
        price_per_kg = round(price / factor, 2)
        if quantity_kg <= 0 or price_per_kg <= 0:
            raise NegotiationInvalidError("Quantity and price must be greater than zero.")
        if price_per_kg > 99_999_999.99:
            raise NegotiationInvalidError("Price is too large.")
        total_value = round(quantity * price, 2)
        if total_value <= 0:
            raise NegotiationInvalidError("The total value must be greater than zero.")

        if (
            payload.collection_or_delivery_date is not None
            and payload.collection_or_delivery_date < date.today()
        ):
            raise NegotiationInvalidError(
                "The collection or delivery date cannot be in the past."
            )

        listing = negotiation.listing
        requirement = negotiation.requirement
        if listing is None or requirement is None:
            raise NegotiationInvalidError(
                "The listing or procurement requirement no longer exists."
            )
        if listing.quantity_kg is not None and quantity_kg > float(listing.quantity_kg) + 0.001:
            raise NegotiationInvalidError(
                "The proposed quantity exceeds the available listing quantity."
            )
        max_quantity = number(requirement.max_quantity_kg)
        if max_quantity is not None and quantity_kg > max_quantity + 0.001:
            raise NegotiationInvalidError(
                "The proposed quantity exceeds the requirement's maximum quantity."
            )
        min_quantity = number(requirement.min_quantity_kg) or 0.0
        if min_quantity and quantity_kg + 0.001 < min_quantity:
            raise NegotiationInvalidError(
                "The proposed quantity is below the requirement's minimum quantity."
            )

        return {
            "quantity_value": round(quantity, 3),
            "unit": unit,
            "quantity_kg": quantity_kg,
            "price_per_unit": round(price, 2),
            "price_per_kg": price_per_kg,
            "currency": "INR",
            "total_value": total_value,
            "collection_or_delivery_date": payload.collection_or_delivery_date,
            "location": text_value(payload.location),
            "terms": text_value(payload.terms),
        }

    @staticmethod
    def _same_terms(proposal: EnquiryProposal, payload: ProposalCreate) -> bool:
        unit = _normalise_unit(payload.unit)
        if str(payload.currency or "").strip().upper() != "INR":
            return False
        return bool(
            abs(float(proposal.quantity_value) - float(payload.quantity)) < 1e-9
            and (proposal.unit or "kg") == unit
            and abs(float(proposal.price_per_unit) - float(payload.price_per_unit)) < 1e-9
            and proposal.collection_or_delivery_date
            == payload.collection_or_delivery_date
            and (proposal.location or None) == text_value(payload.location)
            and (proposal.terms or None) == text_value(payload.terms)
        )

    @staticmethod
    def _add_proposal(
        db: Session,
        negotiation: EnquiryNegotiation,
        actor: User,
        payload: ProposalCreate,
        *,
        parent: Optional[EnquiryProposal],
    ) -> Tuple[EnquiryProposal, bool]:
        if parent is not None and NegotiationService._same_terms(parent, payload):
            raise NegotiationInvalidError(
                "An identical counterproposal is not a counteroffer; accept the pending proposal explicitly instead."
            )
        terms = NegotiationService._validate_terms(db, negotiation, payload)
        current = status_value(negotiation.status)
        now = now_utc()
        proposal = EnquiryProposal(
            proposal_code=_proposal_code(),
            negotiation_id=negotiation.id,
            parent_proposal_id=getattr(parent, "id", None),
            actor_user_id=getattr(actor, "id", None),
            actor_role=role_value(actor),
            status=ProposalStatus.PENDING,
            **terms,
        )
        db.add(proposal)
        db.flush()

        if parent is not None:
            parent.status = ProposalStatus.COUNTERED
            parent.status_changed_at = now
            parent.status_changed_by_user_id = getattr(actor, "id", None)
            parent.status_changed_by_role = role_value(actor)

        negotiation.status = (
            NegotiationStatus.COUNTER_PROPOSED
            if parent is not None
            else NegotiationStatus.PROPOSAL_SUBMITTED
        )
        negotiation.version = int(negotiation.version or 1) + 1
        event = NegotiationService._record_event(
            db,
            negotiation,
            action="proposal_countered" if parent is not None else "proposal_submitted",
            from_status=current,
            to_status=status_value(negotiation.status),
            actor=actor,
            proposal=proposal,
            message=proposal.terms or proposal.location,
        )
        NotificationService.notify_proposal_event(
            db,
            negotiation,
            proposal,
            action="countered" if parent is not None else "submitted",
            actor=actor,
        )
        return proposal, True

    @staticmethod
    def submit_proposal(
        db: Session,
        actor: User,
        negotiation_id: int,
        payload: ProposalCreate,
        *,
        expected_version: Optional[int] = None,
    ) -> Tuple[EnquiryNegotiation, EnquiryProposal, bool]:
        negotiation, _party = NegotiationService._for_party(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            raise NegotiationInvalidError("This negotiation has expired.")
        NegotiationService._check_version(negotiation, expected_version)
        NegotiationService._assert_active(negotiation, "submit_proposal")
        NegotiationService._assert_industry_eligible(negotiation)

        latest = (
            db.query(EnquiryProposal)
            .filter(EnquiryProposal.negotiation_id == negotiation.id)
            .order_by(EnquiryProposal.id.desc())
            .first()
        )
        parent: Optional[EnquiryProposal] = None
        if payload.parent_proposal_id is not None:
            parent = (
                db.query(EnquiryProposal)
                .filter(
                    EnquiryProposal.id == payload.parent_proposal_id,
                    EnquiryProposal.negotiation_id == negotiation.id,
                )
                .first()
            )
            if parent is None:
                raise NegotiationNotFoundError("Proposal not found.")

        if latest is not None and status_value(latest.status) == ProposalStatus.PENDING.value:
            if latest.actor_role == role_value(actor):
                if NegotiationService._same_terms(latest, payload):
                    return negotiation, latest, False
                raise NegotiationInvalidError(
                    "You already have a pending proposal. Withdraw it or wait for the other party's response."
                )
            if parent is None or parent.id != latest.id:
                raise NegotiationInvalidError(
                    "A proposal from the other party is pending; respond to it with a counterproposal."
                )
        elif parent is not None and status_value(parent.status) != ProposalStatus.PENDING.value:
            raise NegotiationInvalidError(
                "The proposal being countered is no longer awaiting a response."
            )

        if parent is not None and parent.actor_role == role_value(actor):
            raise NegotiationInvalidError(
                "You cannot counter your own proposal; wait for the other party's response."
            )
        if parent is not None and status_value(parent.status) != ProposalStatus.PENDING.value:
            raise NegotiationInvalidError(
                "The proposal being countered is no longer awaiting a response."
            )

        proposal, created = NegotiationService._add_proposal(
            db, negotiation, actor, payload, parent=parent
        )
        db.commit()
        db.refresh(negotiation)
        db.refresh(proposal)
        return negotiation, proposal, created

    # ------------------------------------------------------------------ #
    # Proposal responses
    # ------------------------------------------------------------------ #
    @staticmethod
    def _proposal_of(
        db: Session, negotiation_id: int, proposal_id: int
    ) -> EnquiryProposal:
        proposal = (
            db.query(EnquiryProposal)
            .filter(
                EnquiryProposal.id == proposal_id,
                EnquiryProposal.negotiation_id == negotiation_id,
            )
            .first()
        )
        if proposal is None:
            raise NegotiationNotFoundError("Proposal not found.")
        return proposal

    @staticmethod
    def accept_proposal(
        db: Session,
        actor: User,
        negotiation_id: int,
        proposal_id: int,
        *,
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> EnquiryNegotiation:
        negotiation, _party = NegotiationService._for_party(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            raise NegotiationInvalidError("This negotiation has expired.")
        proposal = NegotiationService._proposal_of(db, negotiation.id, proposal_id)
        NegotiationService._check_version(negotiation, expected_version)
        if (
            status_value(proposal.status) == ProposalStatus.ACCEPTED.value
            and status_value(negotiation.status) == NegotiationStatus.AGREED.value
        ):
            return negotiation
        NegotiationService._assert_active(negotiation, "accept_proposal")
        NegotiationService._assert_industry_eligible(negotiation)
        if status_value(proposal.status) != ProposalStatus.PENDING.value:
            raise NegotiationInvalidError(
                "Only a pending proposal can be accepted."
            )
        if proposal.actor_role == role_value(actor):
            raise NegotiationInvalidError(
                "A party cannot accept its own proposal; the other party must accept explicitly."
            )

        current = status_value(negotiation.status)
        now = now_utc()
        proposal.status = ProposalStatus.ACCEPTED
        proposal.status_changed_at = now
        proposal.status_changed_by_user_id = getattr(actor, "id", None)
        proposal.status_changed_by_role = role_value(actor)
        negotiation.status = NegotiationStatus.AGREED
        negotiation.agreed_at = now
        negotiation.version = int(negotiation.version or 1) + 1
        NegotiationService._record_event(
            db,
            negotiation,
            action="proposal_accepted",
            from_status=current,
            to_status=NegotiationStatus.AGREED.value,
            actor=actor,
            proposal=proposal,
            message=text_value(message),
        )
        NotificationService.notify_proposal_response(
            db,
            negotiation,
            proposal,
            action="accepted",
            actor=actor,
        )
        db.commit()
        db.refresh(negotiation)
        return negotiation

    @staticmethod
    def reject_proposal(
        db: Session,
        actor: User,
        negotiation_id: int,
        proposal_id: int,
        *,
        reason: Optional[str],
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> EnquiryNegotiation:
        negotiation, _party = NegotiationService._for_party(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            raise NegotiationInvalidError("This negotiation has expired.")
        proposal = NegotiationService._proposal_of(db, negotiation.id, proposal_id)
        text = text_value(reason) or text_value(message)
        if not text:
            raise NegotiationInvalidError("A reason is required to reject a proposal.")
        NegotiationService._check_version(negotiation, expected_version)
        if (
            status_value(proposal.status) == ProposalStatus.REJECTED.value
            and status_value(negotiation.status) == NegotiationStatus.REJECTED.value
        ):
            return negotiation
        NegotiationService._assert_active(negotiation, "reject_proposal")
        if status_value(proposal.status) != ProposalStatus.PENDING.value:
            raise NegotiationInvalidError(
                "Only a pending proposal can be rejected."
            )
        if proposal.actor_role == role_value(actor):
            raise NegotiationInvalidError(
                "A party cannot reject its own proposal; withdraw it instead."
            )

        current = status_value(negotiation.status)
        now = now_utc()
        proposal.status = ProposalStatus.REJECTED
        proposal.status_changed_at = now
        proposal.status_changed_by_user_id = getattr(actor, "id", None)
        proposal.status_changed_by_role = role_value(actor)
        negotiation.status = NegotiationStatus.REJECTED
        negotiation.rejected_at = now
        negotiation.version = int(negotiation.version or 1) + 1
        NegotiationService._record_event(
            db,
            negotiation,
            action="proposal_rejected",
            from_status=current,
            to_status=NegotiationStatus.REJECTED.value,
            actor=actor,
            proposal=proposal,
            reason=text,
        )
        NotificationService.notify_proposal_response(
            db,
            negotiation,
            proposal,
            action="rejected",
            actor=actor,
            reason=text,
        )
        db.commit()
        db.refresh(negotiation)
        return negotiation

    @staticmethod
    def withdraw_proposal(
        db: Session,
        actor: User,
        negotiation_id: int,
        proposal_id: int,
        *,
        reason: Optional[str] = None,
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> EnquiryNegotiation:
        negotiation, _party = NegotiationService._for_party(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            raise NegotiationInvalidError("This negotiation has expired.")
        proposal = NegotiationService._proposal_of(db, negotiation.id, proposal_id)
        NegotiationService._check_version(negotiation, expected_version)
        if status_value(proposal.status) == ProposalStatus.WITHDRAWN.value:
            return negotiation
        NegotiationService._assert_active(negotiation, "withdraw_proposal")
        if status_value(proposal.status) != ProposalStatus.PENDING.value:
            raise NegotiationInvalidError(
                "Only a pending proposal can be withdrawn."
            )
        if proposal.actor_role != role_value(actor):
            raise NegotiationInvalidError(
                "Only the party that made a proposal can withdraw it."
            )

        current = status_value(negotiation.status)
        now = now_utc()
        proposal.status = ProposalStatus.WITHDRAWN
        proposal.status_changed_at = now
        proposal.status_changed_by_user_id = getattr(actor, "id", None)
        proposal.status_changed_by_role = role_value(actor)
        negotiation.status = NegotiationStatus.NEGOTIATING
        negotiation.version = int(negotiation.version or 1) + 1
        NegotiationService._record_event(
            db,
            negotiation,
            action="proposal_withdrawn",
            from_status=current,
            to_status=NegotiationStatus.NEGOTIATING.value,
            actor=actor,
            proposal=proposal,
            reason=text_value(reason) or text_value(message),
        )
        db.commit()
        db.refresh(negotiation)
        return negotiation

    # ------------------------------------------------------------------ #
    # Negotiation-level lifecycle
    # ------------------------------------------------------------------ #
    @staticmethod
    def cancel(
        db: Session,
        actor: User,
        negotiation_id: int,
        *,
        reason: Optional[str],
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> EnquiryNegotiation:
        negotiation, _party = NegotiationService._for_party(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            raise NegotiationInvalidError("This negotiation has expired.")
        text = text_value(reason) or text_value(message)
        if not text:
            raise NegotiationInvalidError("A reason is required to cancel a negotiation.")
        NegotiationService._check_version(negotiation, expected_version)
        if status_value(negotiation.status) == NegotiationStatus.CANCELLED.value:
            return negotiation
        NegotiationService._assert_active(negotiation, "cancel")
        current = status_value(negotiation.status)
        now = now_utc()
        negotiation.status = NegotiationStatus.CANCELLED
        negotiation.cancelled_at = now
        negotiation.cancelled_by_user_id = getattr(actor, "id", None)
        negotiation.cancelled_by_role = role_value(actor)
        negotiation.cancellation_reason = text
        negotiation.version = int(negotiation.version or 1) + 1
        for proposal in list(negotiation.proposals or []):
            if status_value(proposal.status) == ProposalStatus.PENDING.value:
                proposal.status = ProposalStatus.WITHDRAWN
                proposal.status_changed_at = now
                proposal.status_changed_by_user_id = getattr(actor, "id", None)
                proposal.status_changed_by_role = role_value(actor)
        NegotiationService._record_event(
            db,
            negotiation,
            action="negotiation_cancelled",
            from_status=current,
            to_status=NegotiationStatus.CANCELLED.value,
            actor=actor,
            reason=text,
        )
        db.commit()
        db.refresh(negotiation)
        return negotiation

    @staticmethod
    def reject(
        db: Session,
        actor: User,
        negotiation_id: int,
        *,
        reason: Optional[str],
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> EnquiryNegotiation:
        negotiation, _party = NegotiationService._for_party(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            raise NegotiationInvalidError("This negotiation has expired.")
        text = text_value(reason) or text_value(message)
        if not text:
            raise NegotiationInvalidError("A reason is required to reject a negotiation.")
        NegotiationService._check_version(negotiation, expected_version)
        if status_value(negotiation.status) == NegotiationStatus.REJECTED.value:
            return negotiation
        NegotiationService._assert_active(negotiation, "reject")
        current = status_value(negotiation.status)
        now = now_utc()
        negotiation.status = NegotiationStatus.REJECTED
        negotiation.rejected_at = now
        negotiation.version = int(negotiation.version or 1) + 1
        for proposal in list(negotiation.proposals or []):
            if status_value(proposal.status) == ProposalStatus.PENDING.value:
                proposal.status = ProposalStatus.REJECTED
                proposal.status_changed_at = now
                proposal.status_changed_by_user_id = getattr(actor, "id", None)
                proposal.status_changed_by_role = role_value(actor)
        NegotiationService._record_event(
            db,
            negotiation,
            action="negotiation_rejected",
            from_status=current,
            to_status=NegotiationStatus.REJECTED.value,
            actor=actor,
            reason=text,
        )
        db.commit()
        db.refresh(negotiation)
        return negotiation

    # ------------------------------------------------------------------ #
    # Scoped reads
    # ------------------------------------------------------------------ #
    @staticmethod
    def _status_counts(db: Session, filters) -> Dict[str, int]:
        counts = {value: 0 for value in NEGOTIATION_STATUS_VALUES}
        rows = (
            db.query(EnquiryNegotiation.status, sa.func.count(EnquiryNegotiation.id))
            .filter(*filters)
            .group_by(EnquiryNegotiation.status)
            .all()
        )
        for status, count in rows:
            counts[status_value(status)] = int(count)
        return counts

    @staticmethod
    def _validate_status(status: Optional[str]) -> Optional[str]:
        if status is None or status == "":
            return None
        value = status.strip().lower()
        if value not in NEGOTIATION_STATUS_VALUES:
            raise NegotiationInvalidError(
                f"Unknown negotiation status. Allowed: {', '.join(NEGOTIATION_STATUS_VALUES)}."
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
    ):
        if role_value(actor) != UserRole.FARMER.value:
            raise NegotiationPermissionError(
                "Only farmers can view their own negotiations."
            )
        farmer = farmer_for_user(db, actor.id)
        if farmer is None:
            raise NegotiationNotFoundError("Farmer profile not found.")
        NegotiationService._expire_due(
            db, [EnquiryNegotiation.farmer_id == farmer.id]
        )
        status = NegotiationService._validate_status(status)
        base_filters = [EnquiryNegotiation.farmer_id == farmer.id]
        query = NegotiationService._query(db).filter(*base_filters)
        if status:
            query = query.filter(EnquiryNegotiation.status == status)
        total = query.count()
        items = (
            query.order_by(
                EnquiryNegotiation.created_at.desc(), EnquiryNegotiation.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return (
            total,
            items,
            NegotiationService._status_counts(db, base_filters),
        )

    @staticmethod
    def list_incoming(
        db: Session,
        actor: User,
        *,
        page: int,
        page_size: int,
        status: Optional[str] = None,
    ):
        role = role_value(actor)
        if role == UserRole.FARMER.value:
            raise NegotiationPermissionError(
                "Farmers cannot view industry incoming negotiations."
            )
        filters = []
        if role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before viewing negotiations."
                )
            filters.append(EnquiryNegotiation.buyer_id == buyer.id)
        elif role != UserRole.ADMIN.value:
            raise NegotiationPermissionError("This account cannot view negotiations.")
        NegotiationService._expire_due(db, filters)
        status = NegotiationService._validate_status(status)
        base_filters = list(filters)
        query = NegotiationService._query(db).filter(*base_filters)
        if status:
            query = query.filter(EnquiryNegotiation.status == status)
        total = query.count()
        items = (
            query.order_by(
                EnquiryNegotiation.created_at.desc(), EnquiryNegotiation.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items, NegotiationService._status_counts(db, base_filters)

    @staticmethod
    def get(db: Session, actor: User, negotiation_id: int) -> EnquiryNegotiation:
        negotiation = NegotiationService._visible(db, actor, negotiation_id)
        if NegotiationService._expire_one(db, negotiation, commit=True):
            negotiation = NegotiationService._visible(db, actor, negotiation_id)
        return negotiation

    @staticmethod
    def history(
        db: Session, actor: User, negotiation_id: int
    ) -> List[EnquiryNegotiationEvent]:
        negotiation = NegotiationService.get(db, actor, negotiation_id)
        return (
            db.query(EnquiryNegotiationEvent)
            .filter(EnquiryNegotiationEvent.negotiation_id == negotiation.id)
            .order_by(
                EnquiryNegotiationEvent.created_at.asc(),
                EnquiryNegotiationEvent.id.asc(),
            )
            .all()
        )
