"""Stage 6.6 — procurement agreement tracking service.

An agreement is created explicitly from one *agreed* negotiation and its accepted
proposal. It freezes the agreed commercial terms and descriptive snapshots so
later listing/profile edits cannot rewrite the record. The lifecycle is
``draft -> confirmed -> in_progress -> completed`` with ``cancelled`` and
``disputed`` paths. A confirmed agreement records an arrangement only: it is not
proof of payment, physical delivery, settlement, quality acceptance or legal
execution.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.app.database.domain.enums import (
    AgreementStatus,
    NegotiationStatus,
    ProposalStatus,
    UserRole,
)
from backend.app.database.domain.identity import FarmerProfile, User
from backend.app.database.domain.negotiations import (
    EnquiryNegotiation,
    EnquiryProposal,
    ProcurementAgreement,
    ProcurementAgreementEvent,
)
from backend.app.schemas.negotiations import (
    AGREEMENT_DISCLAIMER,
    AgreementEventOut,
    AgreementOut,
)
from backend.app.services.negotiations_service import (
    NegotiationConflictError,
    NegotiationInvalidError,
    NegotiationNotFoundError,
    NegotiationPermissionError,
    buyer_for_user,
    farmer_for_user,
    industry_eligible,
    iso_value,
    now_utc,
    number,
    role_value,
    status_value,
    text_value,
)
from backend.app.services.notifications_service import NotificationService

AGREEMENT_STATUS_VALUES = tuple(status.value for status in AgreementStatus)
TERMINAL_STATUSES = (
    AgreementStatus.COMPLETED.value,
    AgreementStatus.CANCELLED.value,
)
# Explicit lifecycle. Completed and cancelled are terminal; a disputed agreement
# may be resolved back into an active state or cancelled.
ALLOWED_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    AgreementStatus.DRAFT.value: (
        AgreementStatus.CONFIRMED.value,
        AgreementStatus.CANCELLED.value,
    ),
    AgreementStatus.CONFIRMED.value: (
        AgreementStatus.IN_PROGRESS.value,
        AgreementStatus.CANCELLED.value,
        AgreementStatus.DISPUTED.value,
    ),
    AgreementStatus.IN_PROGRESS.value: (
        AgreementStatus.COMPLETED.value,
        AgreementStatus.CANCELLED.value,
        AgreementStatus.DISPUTED.value,
    ),
    AgreementStatus.DISPUTED.value: (
        AgreementStatus.CONFIRMED.value,
        AgreementStatus.IN_PROGRESS.value,
        AgreementStatus.COMPLETED.value,
        AgreementStatus.CANCELLED.value,
    ),
    AgreementStatus.COMPLETED.value: (),
    AgreementStatus.CANCELLED.value: (),
}
REASON_REQUIRED_STATUSES = (
    AgreementStatus.CANCELLED.value,
    AgreementStatus.DISPUTED.value,
)


def _agreement_code() -> str:
    return f"AGR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


class AgreementService:
    """All procurement agreement reads/writes and lifecycle transitions."""

    # ------------------------------------------------------------------ #
    # Projection helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _query(db: Session):
        return db.query(ProcurementAgreement).options(
            joinedload(ProcurementAgreement.farmer).joinedload(FarmerProfile.user),
            joinedload(ProcurementAgreement.negotiation),
            joinedload(ProcurementAgreement.accepted_proposal),
            joinedload(ProcurementAgreement.listing),
            joinedload(ProcurementAgreement.industry),
            joinedload(ProcurementAgreement.buyer),
            joinedload(ProcurementAgreement.requirement),
            joinedload(ProcurementAgreement.enquiry),
        )

    @staticmethod
    def to_out(agreement: ProcurementAgreement) -> AgreementOut:
        farmer = agreement.farmer
        owner = getattr(farmer, "user", None)
        status = status_value(agreement.status)
        return AgreementOut(
            id=agreement.id,
            agreement_code=agreement.agreement_code,
            status=status,
            is_terminal=status in TERMINAL_STATUSES,
            version=int(agreement.version or 1),
            negotiation_id=agreement.negotiation_id,
            negotiation_code=getattr(agreement.negotiation, "negotiation_code", None),
            accepted_proposal_id=agreement.accepted_proposal_id,
            proposal_code=getattr(
                agreement.accepted_proposal, "proposal_code", None
            ),
            enquiry_id=agreement.enquiry_id,
            enquiry_code=agreement.enquiry_code
            or getattr(agreement.enquiry, "enquiry_code", None),
            farmer_id=agreement.farmer_id,
            farmer_name=agreement.farmer_name or getattr(owner, "full_name", None),
            farmer_code=agreement.farmer_code
            or getattr(farmer, "farmer_code", None),
            listing_id=agreement.listing_id,
            listing_code=agreement.listing_code,
            industry_id=agreement.industry_id,
            industry_name=agreement.industry_name
            or getattr(agreement.industry, "industry_name", None),
            buyer_id=agreement.buyer_id,
            buyer_organization=agreement.buyer_organization
            or getattr(agreement.buyer, "organization_name", None),
            requirement_id=agreement.requirement_id,
            crop_id=agreement.crop_id,
            quantity=number(agreement.quantity_value) or 0.0,
            unit=agreement.unit or "kg",
            quantity_kg=number(agreement.quantity_kg) or 0.0,
            price_per_unit=number(agreement.price_per_unit) or 0.0,
            price_per_kg=number(agreement.price_per_kg) or 0.0,
            currency=agreement.currency or "INR",
            total_value=number(agreement.total_value) or 0.0,
            collection_or_delivery_date=iso_value(
                agreement.collection_or_delivery_date
            ),
            location=agreement.location,
            terms=agreement.terms,
            confirmed_at=iso_value(agreement.confirmed_at),
            in_progress_at=iso_value(agreement.in_progress_at),
            completed_at=iso_value(agreement.completed_at),
            cancelled_at=iso_value(agreement.cancelled_at),
            disputed_at=iso_value(agreement.disputed_at),
            cancelled_by_role=agreement.cancelled_by_role,
            cancellation_reason=agreement.cancellation_reason,
            dispute_reason=agreement.dispute_reason,
            created_at=iso_value(agreement.created_at) or "",
            updated_at=iso_value(agreement.updated_at) or "",
            disclaimer=AGREEMENT_DISCLAIMER,
        )

    @staticmethod
    def event_out(event: ProcurementAgreementEvent) -> AgreementEventOut:
        return AgreementEventOut(
            id=event.id,
            agreement_id=event.agreement_id,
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
        agreement: ProcurementAgreement,
        *,
        action: str,
        from_status: Optional[str],
        to_status: Optional[str],
        actor: Optional[User],
        reason: Optional[str] = None,
        message: Optional[str] = None,
    ) -> ProcurementAgreementEvent:
        event = ProcurementAgreementEvent(
            agreement_id=agreement.id,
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
    # Visibility and party guards
    # ------------------------------------------------------------------ #
    @staticmethod
    def _party_of(db: Session, actor: User, agreement: ProcurementAgreement) -> str:
        role = role_value(actor)
        if role == UserRole.FARMER.value:
            farmer = farmer_for_user(db, actor.id)
            if farmer is None or agreement.farmer_id != farmer.id:
                raise NegotiationNotFoundError("Agreement not found.")
            return "farmer"
        if role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before managing agreements."
                )
            if agreement.buyer_id != buyer.id:
                raise NegotiationNotFoundError("Agreement not found.")
            return "industry"
        if role == UserRole.ADMIN.value:
            raise NegotiationPermissionError(
                "Administrators can view agreement history but cannot act on behalf of a party."
            )
        raise NegotiationPermissionError("This account cannot manage agreements.")

    @staticmethod
    def _visible(db: Session, actor: User, agreement_id: int) -> ProcurementAgreement:
        agreement = (
            AgreementService._query(db)
            .filter(ProcurementAgreement.id == agreement_id)
            .first()
        )
        if agreement is None:
            raise NegotiationNotFoundError("Agreement not found.")
        role = role_value(actor)
        if role == UserRole.FARMER.value:
            farmer = farmer_for_user(db, actor.id)
            if farmer is None or agreement.farmer_id != farmer.id:
                raise NegotiationNotFoundError("Agreement not found.")
            return agreement
        if role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before viewing agreements."
                )
            if agreement.buyer_id != buyer.id:
                raise NegotiationNotFoundError("Agreement not found.")
            return agreement
        if role == UserRole.ADMIN.value:
            return agreement
        raise NegotiationPermissionError("This account cannot view agreements.")

    @staticmethod
    def _for_party(
        db: Session, actor: User, agreement_id: int
    ) -> ProcurementAgreement:
        agreement = AgreementService._query(db).filter(
            ProcurementAgreement.id == agreement_id
        ).first()
        if agreement is None:
            raise NegotiationNotFoundError("Agreement not found.")
        AgreementService._party_of(db, actor, agreement)
        return agreement

    @staticmethod
    def _check_version(
        agreement: ProcurementAgreement, expected_version: Optional[int]
    ) -> None:
        if expected_version is not None and int(agreement.version or 1) != int(
            expected_version
        ):
            raise NegotiationConflictError(
                "This agreement was changed by another request. Reload it before acting."
            )

    # ------------------------------------------------------------------ #
    # Creation from an agreed negotiation
    # ------------------------------------------------------------------ #
    @staticmethod
    def _existing_for_negotiation(
        db: Session, negotiation_id: int
    ) -> Optional[ProcurementAgreement]:
        return (
            AgreementService._query(db)
            .filter(ProcurementAgreement.negotiation_id == negotiation_id)
            .first()
        )

    @staticmethod
    def create(
        db: Session,
        actor: User,
        *,
        negotiation_id: int,
        note: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> Tuple[ProcurementAgreement, bool]:
        negotiation = (
            db.query(EnquiryNegotiation)
            .options(
                joinedload(EnquiryNegotiation.farmer).joinedload(
                    FarmerProfile.user
                ),
                joinedload(EnquiryNegotiation.listing),
                joinedload(EnquiryNegotiation.industry),
                joinedload(EnquiryNegotiation.buyer),
                joinedload(EnquiryNegotiation.requirement),
                joinedload(EnquiryNegotiation.enquiry),
            )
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
        elif role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before creating agreements."
                )
            if negotiation.buyer_id != buyer.id:
                raise NegotiationNotFoundError("Negotiation not found.")
        else:
            raise NegotiationPermissionError(
                "Only the farmer or the owning industry can create an agreement."
            )

        if status_value(negotiation.status) != NegotiationStatus.AGREED.value:
            raise NegotiationInvalidError(
                "An agreement can be created only from an agreed negotiation."
            )
        industry = negotiation.industry
        if industry is None or not industry_eligible(industry):
            raise NegotiationInvalidError(
                "This industry is not currently verified, active and eligible for agreements."
            )
        if expected_version is not None and int(negotiation.version or 1) != int(
            expected_version
        ):
            raise NegotiationConflictError(
                "This negotiation was changed by another request. Reload it before creating an agreement."
            )
        proposal = (
            db.query(EnquiryProposal)
            .filter(
                EnquiryProposal.negotiation_id == negotiation.id,
                EnquiryProposal.status == ProposalStatus.ACCEPTED.value,
            )
            .order_by(EnquiryProposal.id.desc())
            .first()
        )
        if proposal is None:
            raise NegotiationInvalidError(
                "The agreed negotiation has no accepted proposal to record."
            )

        existing = AgreementService._existing_for_negotiation(db, negotiation.id)
        if existing is not None:
            return existing, False

        owner = getattr(negotiation.farmer, "user", None)
        agreement = ProcurementAgreement(
            agreement_code=_agreement_code(),
            negotiation_id=negotiation.id,
            accepted_proposal_id=proposal.id,
            enquiry_id=negotiation.enquiry_id,
            farmer_id=negotiation.farmer_id,
            listing_id=negotiation.listing_id,
            listing_code=negotiation.listing_code,
            industry_id=negotiation.industry_id,
            buyer_id=negotiation.buyer_id,
            requirement_id=negotiation.requirement_id,
            crop_id=negotiation.crop_id,
            quantity_value=proposal.quantity_value,
            unit=proposal.unit,
            quantity_kg=proposal.quantity_kg,
            price_per_unit=proposal.price_per_unit,
            price_per_kg=proposal.price_per_kg,
            currency=proposal.currency,
            total_value=proposal.total_value,
            collection_or_delivery_date=proposal.collection_or_delivery_date,
            location=proposal.location,
            terms=proposal.terms,
            farmer_name=getattr(owner, "full_name", None),
            farmer_code=getattr(negotiation.farmer, "farmer_code", None),
            industry_name=getattr(industry, "industry_name", None),
            buyer_organization=getattr(negotiation.buyer, "organization_name", None),
            enquiry_code=getattr(negotiation.enquiry, "enquiry_code", None),
            negotiation_code=negotiation.negotiation_code,
            proposal_code=proposal.proposal_code,
            status=AgreementStatus.DRAFT,
            version=1,
        )
        db.add(agreement)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            existing = AgreementService._existing_for_negotiation(db, negotiation.id)
            if existing is not None:
                return existing, False
            raise NegotiationInvalidError(
                "An agreement already exists for this negotiation."
            ) from exc

        AgreementService._record_event(
            db,
            agreement,
            action="agreement_created",
            from_status=None,
            to_status=AgreementStatus.DRAFT.value,
            actor=actor,
            message=text_value(note),
        )
        db.commit()
        db.refresh(agreement)
        return agreement, True

    # ------------------------------------------------------------------ #
    # Status tracking
    # ------------------------------------------------------------------ #
    @staticmethod
    def update_status(
        db: Session,
        actor: User,
        agreement_id: int,
        *,
        target_status: str,
        reason: Optional[str] = None,
        message: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> ProcurementAgreement:
        agreement = AgreementService._for_party(db, actor, agreement_id)
        target = (target_status or "").strip().lower()
        if target not in AGREEMENT_STATUS_VALUES:
            raise NegotiationInvalidError(
                f"Unknown agreement status. Allowed: {', '.join(AGREEMENT_STATUS_VALUES)}."
            )
        AgreementService._check_version(agreement, expected_version)
        current = status_value(agreement.status)
        if current == target:
            # Repeating the same successful transition is idempotent.
            return agreement
        if current in TERMINAL_STATUSES:
            raise NegotiationInvalidError(
                f"This agreement is already {current.replace('_', ' ')} and cannot be changed."
            )
        allowed = ALLOWED_TRANSITIONS.get(current, ())
        if target not in allowed:
            raise NegotiationInvalidError(
                f"Cannot change an agreement from {current.replace('_', ' ')} to "
                f"{target.replace('_', ' ')}."
            )
        text = text_value(reason) or text_value(message)
        if target in REASON_REQUIRED_STATUSES and not text:
            raise NegotiationInvalidError(
                f"A reason is required to mark an agreement {target.replace('_', ' ')}."
            )

        now = now_utc()
        agreement.status = target
        if target == AgreementStatus.CONFIRMED.value and agreement.confirmed_at is None:
            agreement.confirmed_at = now
        if target == AgreementStatus.IN_PROGRESS.value and agreement.in_progress_at is None:
            agreement.in_progress_at = now
        if target == AgreementStatus.COMPLETED.value and agreement.completed_at is None:
            agreement.completed_at = now
        if target == AgreementStatus.DISPUTED.value:
            agreement.disputed_at = now
            agreement.dispute_reason = text
        if target == AgreementStatus.CANCELLED.value:
            agreement.cancelled_at = now
            agreement.cancelled_by_user_id = getattr(actor, "id", None)
            agreement.cancelled_by_role = role_value(actor)
            agreement.cancellation_reason = text
        agreement.version = int(agreement.version or 1) + 1
        AgreementService._record_event(
            db,
            agreement,
            action=f"agreement_{target}",
            from_status=current,
            to_status=target,
            actor=actor,
            reason=text,
        )
        NotificationService.notify_agreement_event(
            db,
            agreement,
            action=(
                "confirmed"
                if target == AgreementStatus.CONFIRMED.value
                else "status_changed"
            ),
            from_status=current,
            to_status=target,
            actor=actor,
        )
        db.commit()
        db.refresh(agreement)
        return agreement

    # ------------------------------------------------------------------ #
    # Scoped reads
    # ------------------------------------------------------------------ #
    @staticmethod
    def _status_counts(db: Session, filters) -> Dict[str, int]:
        counts = {value: 0 for value in AGREEMENT_STATUS_VALUES}
        rows = (
            db.query(ProcurementAgreement.status, sa.func.count(ProcurementAgreement.id))
            .filter(*filters)
            .group_by(ProcurementAgreement.status)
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
        if value not in AGREEMENT_STATUS_VALUES:
            raise NegotiationInvalidError(
                f"Unknown agreement status. Allowed: {', '.join(AGREEMENT_STATUS_VALUES)}."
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
                "Only farmers can view their own agreements."
            )
        farmer = farmer_for_user(db, actor.id)
        if farmer is None:
            raise NegotiationNotFoundError("Farmer profile not found.")
        status = AgreementService._validate_status(status)
        base_filters = [ProcurementAgreement.farmer_id == farmer.id]
        query = AgreementService._query(db).filter(*base_filters)
        if status:
            query = query.filter(ProcurementAgreement.status == status)
        total = query.count()
        items = (
            query.order_by(
                ProcurementAgreement.created_at.desc(), ProcurementAgreement.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items, AgreementService._status_counts(db, base_filters)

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
                "Farmers cannot view industry incoming agreements."
            )
        filters = []
        if role == UserRole.BUYER.value:
            buyer = buyer_for_user(db, actor.id)
            if buyer is None or not buyer.is_approved:
                raise NegotiationPermissionError(
                    "Administrator approval is required before viewing agreements."
                )
            filters.append(ProcurementAgreement.buyer_id == buyer.id)
        elif role != UserRole.ADMIN.value:
            raise NegotiationPermissionError("This account cannot view agreements.")
        status = AgreementService._validate_status(status)
        base_filters = list(filters)
        query = AgreementService._query(db).filter(*base_filters)
        if status:
            query = query.filter(ProcurementAgreement.status == status)
        total = query.count()
        items = (
            query.order_by(
                ProcurementAgreement.created_at.desc(), ProcurementAgreement.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items, AgreementService._status_counts(db, base_filters)

    @staticmethod
    def get(
        db: Session, actor: User, agreement_id: int
    ) -> ProcurementAgreement:
        return AgreementService._visible(db, actor, agreement_id)

    @staticmethod
    def history(
        db: Session, actor: User, agreement_id: int
    ) -> List[ProcurementAgreementEvent]:
        agreement = AgreementService._visible(db, actor, agreement_id)
        return (
            db.query(ProcurementAgreementEvent)
            .filter(ProcurementAgreementEvent.agreement_id == agreement.id)
            .order_by(
                ProcurementAgreementEvent.created_at.asc(),
                ProcurementAgreementEvent.id.asc(),
            )
            .all()
        )
