"""Stage 6.7 — centralised in-app notification service.

Notifications are created from persisted business events, never from fabricated
activity. Callers add a notification inside the same transaction as the business
state change. Each insert is isolated in a SAVEPOINT so a duplicate or failed
notification can never poison the procurement/negotiation transaction.

Idempotency keys are deterministic (business event + recipient), and a unique
``(user_id, idempotency_key)`` index is the final duplicate guard. Recipients are
resolved from the owning farmer/buyer profile, so an organisation can only be
notified about its own records.
"""
from __future__ import annotations

import functools
import logging
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.domain.base import utcnow
from backend.app.database.domain.enums import (
    AgreementStatus,
    UserRole,
    VerificationStatus,
)
from backend.app.database.domain.identity import (
    BuyerProfile,
    FarmerProfile,
    Industry,
    User,
)
from backend.app.database.domain.platform import Notification
from backend.app.database.domain.enums import NotificationSeverity

logger = logging.getLogger("anvaya_nova_notifications")

# --------------------------------------------------------------------------- #
# Event types (stored as plain strings on the notification row)
# --------------------------------------------------------------------------- #
ENQUIRY_RECEIVED = "enquiry_received"
ENQUIRY_INFORMATION_REQUESTED = "enquiry_information_requested"
ENQUIRY_INFORMATION_PROVIDED = "enquiry_information_provided"
ENQUIRY_RESPONDED = "enquiry_responded"
ENQUIRY_ACCEPTED = "enquiry_accepted"
ENQUIRY_REJECTED = "enquiry_rejected"

PROPOSAL_SUBMITTED = "proposal_submitted"
PROPOSAL_COUNTERED = "proposal_countered"
PROPOSAL_ACCEPTED = "proposal_accepted"
PROPOSAL_REJECTED = "proposal_rejected"

AGREEMENT_CONFIRMED = "agreement_confirmed"
AGREEMENT_STATUS_CHANGED = "agreement_status_changed"
AGREEMENT_DATE_APPROACHING = "agreement_date_approaching"

INDUSTRY_REVIEW_PENDING = "industry_review_pending"
INDUSTRY_VERIFICATION_DECISION = "industry_verification_decision"
INDUSTRY_VERIFICATION_DECISION_ADMIN = "industry_verification_decision_admin"

EVENT_TYPES = (
    ENQUIRY_RECEIVED,
    ENQUIRY_INFORMATION_REQUESTED,
    ENQUIRY_INFORMATION_PROVIDED,
    ENQUIRY_RESPONDED,
    ENQUIRY_ACCEPTED,
    ENQUIRY_REJECTED,
    PROPOSAL_SUBMITTED,
    PROPOSAL_COUNTERED,
    PROPOSAL_ACCEPTED,
    PROPOSAL_REJECTED,
    AGREEMENT_CONFIRMED,
    AGREEMENT_STATUS_CHANGED,
    AGREEMENT_DATE_APPROACHING,
    INDUSTRY_REVIEW_PENDING,
    INDUSTRY_VERIFICATION_DECISION,
    INDUSTRY_VERIFICATION_DECISION_ADMIN,
)

UPCOMING_DATE_WINDOW_DAYS = 7
NOTIFICATION_PAGE_DEFAULT = 20
NOTIFICATION_PAGE_MAX = 100

_EVENT_SEVERITY: dict[str, NotificationSeverity] = {
    ENQUIRY_RECEIVED: NotificationSeverity.INFO,
    ENQUIRY_INFORMATION_REQUESTED: NotificationSeverity.WARNING,
    ENQUIRY_INFORMATION_PROVIDED: NotificationSeverity.INFO,
    ENQUIRY_RESPONDED: NotificationSeverity.INFO,
    ENQUIRY_ACCEPTED: NotificationSeverity.SUCCESS,
    ENQUIRY_REJECTED: NotificationSeverity.WARNING,
    PROPOSAL_SUBMITTED: NotificationSeverity.INFO,
    PROPOSAL_COUNTERED: NotificationSeverity.INFO,
    PROPOSAL_ACCEPTED: NotificationSeverity.SUCCESS,
    PROPOSAL_REJECTED: NotificationSeverity.WARNING,
    AGREEMENT_CONFIRMED: NotificationSeverity.SUCCESS,
    AGREEMENT_STATUS_CHANGED: NotificationSeverity.INFO,
    AGREEMENT_DATE_APPROACHING: NotificationSeverity.WARNING,
    INDUSTRY_REVIEW_PENDING: NotificationSeverity.INFO,
    INDUSTRY_VERIFICATION_DECISION: NotificationSeverity.SUCCESS,
    INDUSTRY_VERIFICATION_DECISION_ADMIN: NotificationSeverity.INFO,
}


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _category(event_type: str) -> str:
    return (event_type.split("_", 1)[0] or "system")[:48]


def _iso_date(value: Optional[date]) -> str:
    return value.isoformat() if value else ""


def _status_label(value: Any) -> str:
    raw = getattr(value, "value", value) or ""
    return str(raw).replace("_", " ").strip().capitalize()


def _role_value(user: Optional[User]) -> str:
    if user is None:
        return "system"
    return getattr(user.role, "value", str(user.role))


def _farmer_user_id(db: Session, farmer_id: Optional[int]) -> Optional[int]:
    if farmer_id is None:
        return None
    return (
        db.query(FarmerProfile.user_id)
        .filter(FarmerProfile.id == farmer_id)
        .scalar()
    )


def _buyer_user_id(db: Session, buyer_id: Optional[int]) -> Optional[int]:
    if buyer_id is None:
        return None
    return (
        db.query(BuyerProfile.user_id)
        .filter(BuyerProfile.id == buyer_id)
        .scalar()
    )


def _industry_user_id(db: Session, industry_id: Optional[int]) -> Optional[int]:
    if industry_id is None:
        return None
    buyer_id = (
        db.query(Industry.buyer_id).filter(Industry.id == industry_id).scalar()
    )
    return _buyer_user_id(db, buyer_id)


def _admin_user_ids(db: Session, *, exclude_user_id: Optional[int] = None) -> list[int]:
    query = db.query(User.id).filter(
        User.role == UserRole.ADMIN,
        User.is_active.is_(True),
    )
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    return [row[0] for row in query.all()]


def _link_for_enquiry() -> str:
    # Stage 6.5 enquiry inbox lives in the shared industry-connect page.
    return "/industry-connect?tab=enquiries"


def _link_for_negotiation() -> str:
    return "/negotiations"


def _link_for_agreement() -> str:
    return "/negotiations?tab=agreements"


def _best_effort(func):
    """Never let notification generation break the business transaction.

    ``NotificationService.create`` already isolates its own insert in a
    savepoint. This decorator additionally protects the surrounding helper code
    (relationship lookups, formatting) so an unexpected notification bug cannot
    turn a successful procurement action into a failed request.
    """

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception:  # pragma: no cover - defensive isolation
            logger.exception(
                "Notification helper %s failed; business transaction preserved",
                getattr(func, "__name__", "unknown"),
            )
            return None

    return wrapper


class NotificationService:
    """Create, read and mark notifications for the current recipient only."""

    # ------------------------------------------------------------------ #
    # Creation
    # ------------------------------------------------------------------ #
    @staticmethod
    def create(
        db: Session,
        *,
        user_id: Optional[int],
        event_type: str,
        title: str,
        message: Optional[str] = None,
        severity: Optional[NotificationSeverity] = None,
        entity_type: Optional[str] = None,
        entity_id: Any = None,
        link: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        actor_user_id: Optional[int] = None,
    ) -> Optional[Notification]:
        """Add one notification inside the caller's transaction.

        A notification is never created for the actor's own action. The insert is
        isolated with a savepoint; duplicate keys and notification failures are
        logged and ignored so the business transaction can still commit.
        """
        if user_id is None:
            return None
        if actor_user_id is not None and int(user_id) == int(actor_user_id):
            return None

        # Flush the caller's business state first. If that state is invalid the
        # real business error must surface rather than being swallowed here.
        db.flush()

        if idempotency_key:
            existing = (
                db.query(Notification.id)
                .filter(
                    Notification.user_id == user_id,
                    Notification.idempotency_key == idempotency_key,
                )
                .first()
            )
            if existing is not None:
                return None

        notification = Notification(
            user_id=user_id,
            type=_category(event_type),
            severity=severity or _EVENT_SEVERITY.get(event_type, NotificationSeverity.INFO),
            title=title[:200],
            message=message,
            link=(link or "")[:255] or None,
            is_read=False,
            event_type=event_type[:64],
            entity_type=(entity_type or "")[:32] or None,
            entity_id=_text(entity_id)[:64] or None,
            idempotency_key=(idempotency_key or "")[:160] or None,
        )
        try:
            with db.begin_nested():
                db.add(notification)
                db.flush()
        except IntegrityError:
            # A concurrent request already created this exact recipient/event.
            logger.info(
                "Duplicate notification skipped for user %s event %s",
                user_id,
                event_type,
            )
            return None
        except Exception:  # pragma: no cover - defensive isolation
            logger.exception(
                "Notification creation failed for user %s event %s; business "
                "transaction is preserved",
                user_id,
                event_type,
            )
            return None
        return notification

    # ------------------------------------------------------------------ #
    # Enquiry events
    # ------------------------------------------------------------------ #
    @staticmethod
    @_best_effort
    def notify_enquiry_event(
        db: Session,
        enquiry,
        *,
        action: str,
        actor: Optional[User],
        event=None,
        reason: Optional[str] = None,
        message: Optional[str] = None,
    ) -> None:
        actor_id = getattr(actor, "id", None)
        industry_user = _buyer_user_id(db, getattr(enquiry, "buyer_id", None))
        farmer_user = _farmer_user_id(db, getattr(enquiry, "farmer_id", None))
        code = _text(getattr(enquiry, "enquiry_code", None))
        listing_code = _text(getattr(enquiry, "listing_code", None))
        requirement = getattr(enquiry, "requirement", None)
        requirement_title = _text(getattr(requirement, "title", None)) or _text(
            getattr(enquiry, "crop_id", None)
        )
        farmer = getattr(enquiry, "farmer", None)
        farmer_user_row = getattr(farmer, "user", None)
        farmer_name = _text(getattr(farmer_user_row, "full_name", None)) or "A farmer"
        industry = getattr(enquiry, "industry", None)
        industry_name = _text(getattr(industry, "industry_name", None)) or "The industry"
        event_id = getattr(event, "id", None)

        if action == "submitted":
            recipient = industry_user
            event_type = ENQUIRY_RECEIVED
            title = f"New enquiry from {farmer_name}"
            body = (
                f"Enquiry {code} for {requirement_title} on listing {listing_code}."
            )
            key = f"enquiry:{enquiry.id}:submitted:user:{recipient}"
        elif action == "information_requested":
            recipient = farmer_user
            event_type = ENQUIRY_INFORMATION_REQUESTED
            title = "Additional information requested"
            body = (
                f"{industry_name} requested more information on enquiry {code}: "
                f"{_text(reason)}"
            )
            key = f"enquiry:{enquiry.id}:information_requested:user:{recipient}"
        elif action == "information_provided":
            recipient = industry_user
            event_type = ENQUIRY_INFORMATION_PROVIDED
            title = "Farmer supplied the requested information"
            body = f"Enquiry {code} was updated by {farmer_name}."
            key = f"enquiry:{enquiry.id}:information_provided:event:{event_id}:user:{recipient}"
        elif action == "responded":
            recipient = farmer_user
            event_type = ENQUIRY_RESPONDED
            title = f"New response from {industry_name}"
            body = f"Enquiry {code}: {_text(message)}"
            key = f"enquiry:{enquiry.id}:responded:event:{event_id}:user:{recipient}"
        elif action == "accepted":
            recipient = farmer_user
            event_type = ENQUIRY_ACCEPTED
            title = "Enquiry accepted"
            body = (
                f"{industry_name} accepted enquiry {code}. This records interest "
                "only; it is not a purchase or procurement agreement."
            )
            key = f"enquiry:{enquiry.id}:accepted:user:{recipient}"
        elif action == "rejected":
            recipient = farmer_user
            event_type = ENQUIRY_REJECTED
            title = "Enquiry rejected"
            body = f"{industry_name} rejected enquiry {code}. Reason: {_text(reason)}"
            key = f"enquiry:{enquiry.id}:rejected:user:{recipient}"
        else:
            return

        NotificationService.create(
            db,
            user_id=recipient,
            event_type=event_type,
            title=title,
            message=body,
            entity_type="industry_enquiry",
            entity_id=enquiry.id,
            link=_link_for_enquiry(),
            idempotency_key=key,
            actor_user_id=actor_id,
        )

    # ------------------------------------------------------------------ #
    # Proposal events
    # ------------------------------------------------------------------ #
    @staticmethod
    def _counterparty_user_id(db: Session, negotiation, actor_role: str) -> Optional[int]:
        if actor_role == UserRole.FARMER.value:
            return _buyer_user_id(db, getattr(negotiation, "buyer_id", None))
        return _farmer_user_id(db, getattr(negotiation, "farmer_id", None))

    @staticmethod
    @_best_effort
    def notify_proposal_event(
        db: Session,
        negotiation,
        proposal,
        *,
        action: str,
        actor: Optional[User],
    ) -> None:
        actor_role = _role_value(actor)
        recipient = NotificationService._counterparty_user_id(
            db, negotiation, actor_role
        )
        code = _text(getattr(proposal, "proposal_code", None))
        quantity = _text(getattr(proposal, "quantity_value", None))
        unit = _text(getattr(proposal, "unit", None)) or "kg"
        price = _text(getattr(proposal, "price_per_unit", None))
        total = _text(getattr(proposal, "total_value", None))
        source = "farmer" if actor_role == UserRole.FARMER.value else "industry"
        key = (
            f"proposal:{proposal.id}:{action}:user:{recipient}"
        )
        if action == "submitted":
            event_type = PROPOSAL_SUBMITTED
            title = f"New proposal from the {source}"
        elif action == "countered":
            event_type = PROPOSAL_COUNTERED
            title = f"Counterproposal from the {source}"
        else:
            return
        body = (
            f"Proposal {code}: {quantity} {unit} at INR {price} per {unit} "
            f"(recorded total INR {total})."
        )
        NotificationService.create(
            db,
            user_id=recipient,
            event_type=event_type,
            title=title,
            message=body,
            entity_type="enquiry_proposal",
            entity_id=proposal.id,
            link=_link_for_negotiation(),
            idempotency_key=key,
            actor_user_id=getattr(actor, "id", None),
        )

    @staticmethod
    @_best_effort
    def notify_proposal_response(
        db: Session,
        negotiation,
        proposal,
        *,
        action: str,
        actor: Optional[User],
        reason: Optional[str] = None,
    ) -> None:
        proposer_role = _text(getattr(proposal, "actor_role", None))
        if proposer_role == UserRole.FARMER.value:
            recipient = _farmer_user_id(db, getattr(negotiation, "farmer_id", None))
        else:
            recipient = _buyer_user_id(db, getattr(negotiation, "buyer_id", None))
        if recipient is None:
            recipient = getattr(proposal, "actor_user_id", None)
        code = _text(getattr(proposal, "proposal_code", None))
        actor_role = _role_value(actor)
        source = "farmer" if actor_role == UserRole.FARMER.value else "industry"
        if action == "accepted":
            event_type = PROPOSAL_ACCEPTED
            title = "Proposal accepted"
            body = (
                f"The {source} accepted proposal {code}. Create the procurement "
                "agreement explicitly if both parties proceed."
            )
            key = f"proposal:{proposal.id}:accepted:user:{recipient}"
        elif action == "rejected":
            event_type = PROPOSAL_REJECTED
            title = "Proposal rejected"
            body = f"The {source} rejected proposal {code}. Reason: {_text(reason)}"
            key = f"proposal:{proposal.id}:rejected:user:{recipient}"
        else:
            return
        NotificationService.create(
            db,
            user_id=recipient,
            event_type=event_type,
            title=title,
            message=body,
            entity_type="enquiry_proposal",
            entity_id=proposal.id,
            link=_link_for_negotiation(),
            idempotency_key=key,
            actor_user_id=getattr(actor, "id", None),
        )

    # ------------------------------------------------------------------ #
    # Agreement events
    # ------------------------------------------------------------------ #
    @staticmethod
    @_best_effort
    def notify_agreement_event(
        db: Session,
        agreement,
        *,
        action: str,
        from_status: Optional[str],
        to_status: str,
        actor: Optional[User],
    ) -> None:
        actor_role = _role_value(actor)
        if actor_role == UserRole.FARMER.value:
            recipient = _buyer_user_id(db, getattr(agreement, "buyer_id", None))
        else:
            recipient = _farmer_user_id(db, getattr(agreement, "farmer_id", None))
        code = _text(getattr(agreement, "agreement_code", None))
        if action == "confirmed":
            event_type = AGREEMENT_CONFIRMED
            title = "Procurement agreement confirmed"
            body = (
                f"Agreement {code} was confirmed. It records the agreed "
                "arrangement; payment and physical delivery are not confirmed."
            )
            key = f"agreement:{agreement.id}:confirmed:user:{recipient}"
        else:
            event_type = AGREEMENT_STATUS_CHANGED
            title = f"Agreement status changed to {_status_label(to_status)}"
            body = (
                f"Agreement {code} moved from {_status_label(from_status)} to "
                f"{_status_label(to_status)}."
            )
            key = f"agreement:{agreement.id}:status:{to_status}:user:{recipient}"
        NotificationService.create(
            db,
            user_id=recipient,
            event_type=event_type,
            title=title,
            message=body,
            severity=(
                NotificationSeverity.WARNING
                if to_status
                in (AgreementStatus.DISPUTED.value, AgreementStatus.CANCELLED.value)
                else _EVENT_SEVERITY.get(event_type, NotificationSeverity.INFO)
            ),
            entity_type="procurement_agreement",
            entity_id=agreement.id,
            link=_link_for_agreement(),
            idempotency_key=key,
            actor_user_id=getattr(actor, "id", None),
        )

    # ------------------------------------------------------------------ #
    # Industry verification events
    # ------------------------------------------------------------------ #
    @staticmethod
    @_best_effort
    def notify_industry_review_pending(
        db: Session,
        industry,
        *,
        actor: Optional[User] = None,
        source: str = "submitted",
    ) -> None:
        name = _text(getattr(industry, "industry_name", None)) or "An industry"
        buyer = getattr(industry, "buyer", None)
        organization = _text(getattr(buyer, "organization_name", None))
        district = _text(getattr(industry, "district", None))
        detail = ", ".join(part for part in (organization, district) if part)
        for admin_id in _admin_user_ids(
            db, exclude_user_id=getattr(actor, "id", None)
        ):
            NotificationService.create(
                db,
                user_id=admin_id,
                event_type=INDUSTRY_REVIEW_PENDING,
                title=(
                    "New industry registration awaiting review"
                    if source == "registration"
                    else "Industry submitted for verification review"
                ),
                message=(
                    f"{name}{f' ({detail})' if detail else ''} is awaiting a "
                    "verification decision."
                ),
                entity_type="industry",
                entity_id=industry.id,
                link="/admin/buyers",
                idempotency_key=(
                    f"industry:{industry.id}:review_pending:{source}:admin:{admin_id}"
                ),
                actor_user_id=getattr(actor, "id", None),
            )

    @staticmethod
    @_best_effort
    def notify_industry_decision(
        db: Session,
        industry,
        *,
        actor: Optional[User],
        decision: str,
        reason: Optional[str] = None,
    ) -> None:
        buyer = getattr(industry, "buyer", None)
        owner_user_id = getattr(buyer, "user_id", None)
        name = _text(getattr(industry, "industry_name", None)) or "Your industry"
        decision_text = _status_label(decision)
        reason_text = f" Reason: {_text(reason)}" if reason else ""
        NotificationService.create(
            db,
            user_id=owner_user_id,
            event_type=INDUSTRY_VERIFICATION_DECISION,
            title=f"Industry verification {decision_text.lower()}",
            message=(
                f"{name} is now {decision_text.lower()}.{reason_text} This is a "
                "verification decision only; it does not create a procurement "
                "agreement."
            ),
            severity=(
                NotificationSeverity.SUCCESS
                if decision == VerificationStatus.VERIFIED.value
                else NotificationSeverity.WARNING
            ),
            entity_type="industry",
            entity_id=industry.id,
            link="/buyer/profile",
            idempotency_key=(
                f"industry:{industry.id}:verification:{decision}:user:{owner_user_id}"
            ),
            actor_user_id=getattr(actor, "id", None),
        )

        # Peer administrators receive a factual decision record. The acting
        # administrator is excluded because nobody is notified about their own
        # action.
        for admin_id in _admin_user_ids(
            db, exclude_user_id=getattr(actor, "id", None)
        ):
            NotificationService.create(
                db,
                user_id=admin_id,
                event_type=INDUSTRY_VERIFICATION_DECISION_ADMIN,
                title="Industry verification decision recorded",
                message=f"{name} was marked {decision_text.lower()}.",
                entity_type="industry",
                entity_id=industry.id,
                link="/admin/buyers",
                idempotency_key=(
                    f"industry:{industry.id}:decision:{decision}:admin:{admin_id}"
                ),
                actor_user_id=getattr(actor, "id", None),
            )

    # ------------------------------------------------------------------ #
    # Derived upcoming collection/delivery dates
    # ------------------------------------------------------------------ #
    @staticmethod
    def ensure_due_date_notifications(db: Session, user: User) -> int:
        """Create idempotent reminders for a recipient's approaching dates.

        There is no background worker. The notification endpoints and dashboards
        call this read-triggered pass against persisted, already-committed
        agreements. Each recipient only sees their own agreements.
        """
        from backend.app.database.domain.negotiations import ProcurementAgreement

        role = _role_value(user)
        if role == UserRole.FARMER.value:
            farmer = (
                db.query(FarmerProfile)
                .filter(FarmerProfile.user_id == user.id)
                .first()
            )
            if farmer is None:
                return 0
            scope = ProcurementAgreement.farmer_id == farmer.id
        elif role == UserRole.BUYER.value:
            buyer = (
                db.query(BuyerProfile)
                .filter(BuyerProfile.user_id == user.id)
                .first()
            )
            if buyer is None:
                return 0
            scope = ProcurementAgreement.buyer_id == buyer.id
        else:
            return 0

        today = date.today()
        horizon = today + timedelta(days=UPCOMING_DATE_WINDOW_DAYS)
        rows = (
            db.query(ProcurementAgreement)
            .filter(
                scope,
                ProcurementAgreement.status.in_(
                    [
                        AgreementStatus.CONFIRMED.value,
                        AgreementStatus.IN_PROGRESS.value,
                    ]
                ),
                ProcurementAgreement.collection_or_delivery_date.isnot(None),
                ProcurementAgreement.collection_or_delivery_date >= today,
                ProcurementAgreement.collection_or_delivery_date <= horizon,
            )
            .order_by(ProcurementAgreement.collection_or_delivery_date.asc())
            .all()
        )
        created = 0
        for agreement in rows:
            other = (
                _buyer_user_id(db, agreement.buyer_id)
                if role == UserRole.FARMER.value
                else _farmer_user_id(db, agreement.farmer_id)
            )
            notification = NotificationService.create(
                db,
                user_id=user.id,
                event_type=AGREEMENT_DATE_APPROACHING,
                title="Collection/delivery date approaching",
                message=(
                    f"Agreement {agreement.agreement_code} has a recorded "
                    f"collection or delivery date on "
                    f"{_iso_date(agreement.collection_or_delivery_date)}."
                ),
                severity=NotificationSeverity.WARNING,
                entity_type="procurement_agreement",
                entity_id=agreement.id,
                link=_link_for_agreement(),
                idempotency_key=(
                    f"agreement:{agreement.id}:date_approaching:"
                    f"{_iso_date(agreement.collection_or_delivery_date)}:user:{user.id}"
                ),
                actor_user_id=other,
            )
            if notification is not None:
                created += 1
        if created:
            try:
                db.commit()
            except Exception:  # pragma: no cover - defensive read path
                db.rollback()
                logger.exception(
                    "Approaching-date notifications could not be committed for user %s",
                    user.id,
                )
                return 0
        return created

    # ------------------------------------------------------------------ #
    # Reads and read state
    # ------------------------------------------------------------------ #
    @staticmethod
    def list_for_user(
        db: Session,
        user_id: int,
        *,
        page: int,
        page_size: int,
        unread_only: bool = False,
    ) -> tuple[int, list[Notification]]:
        query = db.query(Notification).filter(Notification.user_id == user_id)
        if unread_only:
            query = query.filter(Notification.is_read.is_(False))
        total = query.count()
        items = (
            query.order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def unread_count(db: Session, user_id: int) -> int:
        return int(
            db.query(Notification)
            .filter(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
            .count()
        )

    @staticmethod
    def mark_read(db: Session, user_id: int, notification_id: int) -> Optional[Notification]:
        notification = (
            db.query(Notification)
            .filter(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
            .first()
        )
        if notification is None:
            return None
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = utcnow()
            db.commit()
            db.refresh(notification)
        return notification

    @staticmethod
    def mark_all_read(db: Session, user_id: int) -> int:
        now = utcnow()
        updated = (
            db.query(Notification)
            .filter(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
            .update(
                {Notification.is_read: True, Notification.read_at: now},
                synchronize_session=False,
            )
        )
        db.commit()
        return int(updated or 0)


def notification_to_out(notification: Notification) -> dict[str, Any]:
    return {
        "id": notification.id,
        "event_type": notification.event_type or notification.type,
        "category": notification.type,
        "severity": _text(notification.severity),
        "title": notification.title,
        "message": notification.message,
        "link": notification.link,
        "entity_type": notification.entity_type,
        "entity_id": notification.entity_id,
        "is_read": bool(notification.is_read),
        "created_at": notification.created_at.isoformat() if notification.created_at else None,
        "read_at": notification.read_at.isoformat() if notification.read_at else None,
    }
