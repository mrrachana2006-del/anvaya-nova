"""Stage 6.7 — role dashboards built only from persisted platform records.

Every number here is an aggregate over rows that already exist in the database.
Nothing is simulated, sampled or inferred. Demonstration industries are counted
separately and never enter real commercial totals, because Stage 6.4–6.6 already
refuse to transact with them.

The dashboards are read-only. "Approaching date" reminders are generated lazily
by :class:`NotificationService` on notification/dashboard reads; no background
worker is required.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from backend.app.database.domain.base import utcnow
from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.enquiries import IndustryEnquiry
from backend.app.database.domain.enums import (
    AgreementStatus,
    DataOrigin,
    EnquiryStatus,
    ListingStatus,
    NegotiationStatus,
    RequirementStatus,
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
    ProcurementAgreement,
)
from backend.app.database.domain.platform import Notification
from backend.app.services.notifications_service import (
    NotificationService,
    UPCOMING_DATE_WINDOW_DAYS,
    notification_to_out,
)

RECENT_LIMIT = 5
UPCOMING_LIMIT = 5
ADMIN_RECENT_ACTIVITY_LIMIT = 10

_ACTIVE_NEGOTIATION_STATUSES = (
    NegotiationStatus.INITIATED.value,
    NegotiationStatus.NEGOTIATING.value,
    NegotiationStatus.PROPOSAL_SUBMITTED.value,
    NegotiationStatus.COUNTER_PROPOSED.value,
)
_LIVE_AGREEMENT_STATUSES = (
    AgreementStatus.CONFIRMED.value,
    AgreementStatus.IN_PROGRESS.value,
)
_OPEN_LISTING_STATUSES = (
    ListingStatus.PUBLISHED.value,
    ListingStatus.ACTIVE.value,
    ListingStatus.PARTIALLY_AVAILABLE.value,
)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(getattr(value, "value", value))


def _iso(value: Any) -> Optional[str]:
    return value.isoformat() if value else None


def _status_counts(db: Session, model, *conditions) -> Dict[str, int]:
    rows = (
        db.query(model.status, func.count(model.id))
        .filter(*conditions)
        .group_by(model.status)
        .all()
    )
    return {_text(status): int(count) for status, count in rows}


def _recent(query, limit: int = RECENT_LIMIT):
    return (
        query.order_by(
            # All commercial tables inherit TimestampMixin.created_at.
            getattr(query.column_descriptions[0]["entity"], "created_at").desc(),
            getattr(query.column_descriptions[0]["entity"], "id").desc(),
        )
        .limit(limit)
        .all()
    )


def _enquiry_brief(enquiry: IndustryEnquiry) -> Dict[str, Any]:
    industry = getattr(enquiry, "industry", None)
    farmer = getattr(enquiry, "farmer", None)
    farmer_user = getattr(farmer, "user", None)
    return {
        "id": enquiry.id,
        "enquiry_code": enquiry.enquiry_code,
        "listing_code": enquiry.listing_code,
        "crop_id": enquiry.crop_id,
        "status": _text(enquiry.status),
        "industry_name": getattr(industry, "industry_name", None),
        "farmer_name": getattr(farmer_user, "full_name", None),
        "created_at": _iso(enquiry.created_at),
        "link": "/industry-connect?tab=enquiries",
    }


def _negotiation_brief(negotiation: EnquiryNegotiation) -> Dict[str, Any]:
    return {
        "id": negotiation.id,
        "negotiation_code": negotiation.negotiation_code,
        "enquiry_id": negotiation.enquiry_id,
        "listing_code": negotiation.listing_code,
        "crop_id": negotiation.crop_id,
        "status": _text(negotiation.status),
        "created_at": _iso(negotiation.created_at),
        "updated_at": _iso(negotiation.updated_at),
        "link": "/negotiations",
    }


def _agreement_brief(agreement: ProcurementAgreement) -> Dict[str, Any]:
    return {
        "id": agreement.id,
        "agreement_code": agreement.agreement_code,
        "enquiry_id": agreement.enquiry_id,
        "negotiation_id": agreement.negotiation_id,
        "listing_code": agreement.listing_code,
        "crop_id": agreement.crop_id,
        "status": _text(agreement.status),
        "quantity_kg": agreement.quantity_kg,
        "unit": agreement.unit,
        "total_value": agreement.total_value,
        "currency": agreement.currency,
        "collection_or_delivery_date": _iso(agreement.collection_or_delivery_date),
        "farmer_name": agreement.farmer_name,
        "industry_name": agreement.industry_name,
        "buyer_organization": agreement.buyer_organization,
        "created_at": _iso(agreement.created_at),
        "link": "/negotiations?tab=agreements",
    }


def _notification_items(db: Session, user_id: int) -> List[Dict[str, Any]]:
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(RECENT_LIMIT)
        .all()
    )
    return [notification_to_out(row) for row in rows]


def _upcoming_agreement_query(db: Session, *conditions):
    today = date.today()
    horizon = today + timedelta(days=UPCOMING_DATE_WINDOW_DAYS)
    return (
        db.query(ProcurementAgreement)
        .filter(
            *conditions,
            ProcurementAgreement.status.in_(_LIVE_AGREEMENT_STATUSES),
            ProcurementAgreement.collection_or_delivery_date.isnot(None),
            ProcurementAgreement.collection_or_delivery_date >= today,
            ProcurementAgreement.collection_or_delivery_date <= horizon,
        )
        .order_by(
            ProcurementAgreement.collection_or_delivery_date.asc(),
            ProcurementAgreement.id.asc(),
        )
    )


def _empty_farmer() -> Dict[str, Any]:
    return {
        "role": UserRole.FARMER.value,
        "profile_id": None,
        "has_profile": False,
        "generated_at": _iso(utcnow()),
        "counts": {
            "listings": 0,
            "available_stock_kg": 0.0,
            "enquiries": 0,
            "enquiries_by_status": {},
            "enquiries_awaiting_information": 0,
            "negotiations": 0,
            "negotiations_by_status": {},
            "active_negotiations": 0,
            "agreements": 0,
            "agreements_by_status": {},
            "active_agreements": 0,
            "upcoming_dates": 0,
            "unread_notifications": 0,
        },
        "recent_enquiries": [],
        "recent_negotiations": [],
        "recent_agreements": [],
        "upcoming_agreements": [],
        "recent_notifications": [],
    }


class DashboardService:
    # ------------------------------------------------------------------ #
    # Farmer
    # ------------------------------------------------------------------ #
    @staticmethod
    def farmer_summary(db: Session, user_id: int) -> Dict[str, Any]:
        farmer = (
            db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        )
        if farmer is None:
            return _empty_farmer()

        listings_query = db.query(ProduceListing).filter(
            ProduceListing.farmer_id == farmer.id
        )
        listings_count = int(listings_query.count())
        available_stock_kg = float(
            db.query(func.coalesce(func.sum(ProduceListing.quantity_kg), 0.0))
            .filter(
                ProduceListing.farmer_id == farmer.id,
                ProduceListing.status.in_(_OPEN_LISTING_STATUSES),
            )
            .scalar()
            or 0.0
        )

        enquiry_conditions = (IndustryEnquiry.farmer_id == farmer.id,)
        enquiries_count = int(
            db.query(func.count(IndustryEnquiry.id))
            .filter(*enquiry_conditions)
            .scalar()
            or 0
        )
        enquiries_by_status = _status_counts(
            db, IndustryEnquiry, *enquiry_conditions
        )
        enquiries_awaiting_information = int(
            db.query(func.count(IndustryEnquiry.id))
            .filter(
                *enquiry_conditions,
                IndustryEnquiry.status == EnquiryStatus.INFORMATION_REQUESTED,
            )
            .scalar()
            or 0
        )

        negotiation_conditions = (EnquiryNegotiation.farmer_id == farmer.id,)
        negotiations_count = int(
            db.query(func.count(EnquiryNegotiation.id))
            .filter(*negotiation_conditions)
            .scalar()
            or 0
        )
        negotiations_by_status = _status_counts(
            db, EnquiryNegotiation, *negotiation_conditions
        )
        active_negotiations = sum(
            negotiations_by_status.get(status, 0)
            for status in _ACTIVE_NEGOTIATION_STATUSES
        )

        agreement_conditions = (ProcurementAgreement.farmer_id == farmer.id,)
        agreements_count = int(
            db.query(func.count(ProcurementAgreement.id))
            .filter(*agreement_conditions)
            .scalar()
            or 0
        )
        agreements_by_status = _status_counts(
            db, ProcurementAgreement, *agreement_conditions
        )
        active_agreements = sum(
            agreements_by_status.get(status, 0)
            for status in _LIVE_AGREEMENT_STATUSES
        )
        upcoming = (
            _upcoming_agreement_query(db, *agreement_conditions)
            .limit(UPCOMING_LIMIT)
            .all()
        )

        # Read-triggered reminders; never allowed to break the dashboard.
        try:
            NotificationService.ensure_due_date_notifications(db, farmer.user)
        except Exception:  # pragma: no cover - defensive read path
            db.rollback()

        recent_enquiries = _recent(
            db.query(IndustryEnquiry)
            .options(joinedload(IndustryEnquiry.industry))
            .filter(*enquiry_conditions)
        )
        recent_negotiations = _recent(
            db.query(EnquiryNegotiation).filter(*negotiation_conditions)
        )
        recent_agreements = _recent(
            db.query(ProcurementAgreement).filter(*agreement_conditions)
        )

        return {
            "role": UserRole.FARMER.value,
            "profile_id": farmer.id,
            "has_profile": True,
            "generated_at": _iso(utcnow()),
            "counts": {
                "listings": listings_count,
                "available_stock_kg": available_stock_kg,
                "enquiries": enquiries_count,
                "enquiries_by_status": enquiries_by_status,
                "enquiries_awaiting_information": enquiries_awaiting_information,
                "negotiations": negotiations_count,
                "negotiations_by_status": negotiations_by_status,
                "active_negotiations": active_negotiations,
                "agreements": agreements_count,
                "agreements_by_status": agreements_by_status,
                "active_agreements": active_agreements,
                "upcoming_dates": len(upcoming),
                "unread_notifications": NotificationService.unread_count(db, user_id),
            },
            "recent_enquiries": [_enquiry_brief(row) for row in recent_enquiries],
            "recent_negotiations": [
                _negotiation_brief(row) for row in recent_negotiations
            ],
            "recent_agreements": [_agreement_brief(row) for row in recent_agreements],
            "upcoming_agreements": [_agreement_brief(row) for row in upcoming],
            "recent_notifications": _notification_items(db, user_id),
        }

    # ------------------------------------------------------------------ #
    # Industry / buyer organisation
    # ------------------------------------------------------------------ #
    @staticmethod
    def _empty_industry() -> Dict[str, Any]:
        return {
            "role": UserRole.BUYER.value,
            "buyer_profile_id": None,
            "has_profile": False,
            "generated_at": _iso(utcnow()),
            "counts": {
                "industries": 0,
                "verified_industries": 0,
                "pending_industries": 0,
                "requirements": 0,
                "published_requirements": 0,
                "enquiries_received": 0,
                "enquiries_by_status": {},
                "enquiries_awaiting_response": 0,
                "negotiations": 0,
                "negotiations_by_status": {},
                "active_negotiations": 0,
                "agreements": 0,
                "agreements_by_status": {},
                "active_agreements": 0,
                "active_agreement_value_inr": 0.0,
                "upcoming_dates": 0,
                "unread_notifications": 0,
            },
            "recent_enquiries": [],
            "recent_negotiations": [],
            "recent_agreements": [],
            "upcoming_agreements": [],
            "recent_notifications": [],
        }

    @staticmethod
    def industry_summary(db: Session, user_id: int) -> Dict[str, Any]:
        buyer = db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()
        if buyer is None:
            return _empty_industry()

        industries = (
            db.query(Industry).filter(Industry.buyer_id == buyer.id).all()
        )
        industry_ids = [row.id for row in industries]
        demonstrated = [
            row for row in industries if row.data_origin == DataOrigin.DEMONSTRATION
        ]

        requirement_query = db.query(IndustryRequirement)
        if industry_ids:
            requirement_query = requirement_query.filter(
                IndustryRequirement.industry_id.in_(industry_ids)
            )
        else:
            requirement_query = requirement_query.filter(
                IndustryRequirement.industry_id.is_(None)
            )
        requirements_count = int(requirement_query.count())
        published_requirements = int(
            requirement_query.filter(
                IndustryRequirement.status == RequirementStatus.PUBLISHED
            ).count()
        )

        enquiry_conditions = (IndustryEnquiry.buyer_id == buyer.id,)
        enquiries_count = int(
            db.query(func.count(IndustryEnquiry.id))
            .filter(*enquiry_conditions)
            .scalar()
            or 0
        )
        enquiries_by_status = _status_counts(db, IndustryEnquiry, *enquiry_conditions)
        enquiries_awaiting_response = sum(
            enquiries_by_status.get(status, 0)
            for status in (
                EnquiryStatus.SUBMITTED.value,
                EnquiryStatus.UNDER_REVIEW.value,
            )
        )

        negotiation_conditions = (EnquiryNegotiation.buyer_id == buyer.id,)
        negotiations_count = int(
            db.query(func.count(EnquiryNegotiation.id))
            .filter(*negotiation_conditions)
            .scalar()
            or 0
        )
        negotiations_by_status = _status_counts(
            db, EnquiryNegotiation, *negotiation_conditions
        )
        active_negotiations = sum(
            negotiations_by_status.get(status, 0)
            for status in _ACTIVE_NEGOTIATION_STATUSES
        )

        agreement_conditions = (ProcurementAgreement.buyer_id == buyer.id,)
        agreements_count = int(
            db.query(func.count(ProcurementAgreement.id))
            .filter(*agreement_conditions)
            .scalar()
            or 0
        )
        agreements_by_status = _status_counts(
            db, ProcurementAgreement, *agreement_conditions
        )
        active_agreements = sum(
            agreements_by_status.get(status, 0)
            for status in _LIVE_AGREEMENT_STATUSES
        )
        active_value = float(
            db.query(func.coalesce(func.sum(ProcurementAgreement.total_value), 0.0))
            .filter(
                *agreement_conditions,
                ProcurementAgreement.status.in_(_LIVE_AGREEMENT_STATUSES),
            )
            .scalar()
            or 0.0
        )
        upcoming = (
            _upcoming_agreement_query(db, *agreement_conditions)
            .limit(UPCOMING_LIMIT)
            .all()
        )

        try:
            NotificationService.ensure_due_date_notifications(db, buyer.user)
        except Exception:  # pragma: no cover - defensive read path
            db.rollback()

        recent_enquiries = _recent(
            db.query(IndustryEnquiry)
            .options(joinedload(IndustryEnquiry.industry))
            .filter(*enquiry_conditions)
        )
        recent_negotiations = _recent(
            db.query(EnquiryNegotiation).filter(*negotiation_conditions)
        )
        recent_agreements = _recent(
            db.query(ProcurementAgreement).filter(*agreement_conditions)
        )

        return {
            "role": UserRole.BUYER.value,
            "buyer_profile_id": buyer.id,
            "has_profile": True,
            "generated_at": _iso(utcnow()),
            "counts": {
                "industries": len(industries),
                "verified_industries": sum(
                    1
                    for row in industries
                    if row.verification == VerificationStatus.VERIFIED
                ),
                "pending_industries": sum(
                    1
                    for row in industries
                    if row.verification == VerificationStatus.PENDING
                ),
                "demonstration_industries": len(demonstrated),
                "requirements": requirements_count,
                "published_requirements": published_requirements,
                "enquiries_received": enquiries_count,
                "enquiries_by_status": enquiries_by_status,
                "enquiries_awaiting_response": enquiries_awaiting_response,
                "negotiations": negotiations_count,
                "negotiations_by_status": negotiations_by_status,
                "active_negotiations": active_negotiations,
                "agreements": agreements_count,
                "agreements_by_status": agreements_by_status,
                "active_agreements": active_agreements,
                "active_agreement_value_inr": active_value,
                "upcoming_dates": len(upcoming),
                "unread_notifications": NotificationService.unread_count(db, user_id),
            },
            "recent_enquiries": [_enquiry_brief(row) for row in recent_enquiries],
            "recent_negotiations": [
                _negotiation_brief(row) for row in recent_negotiations
            ],
            "recent_agreements": [_agreement_brief(row) for row in recent_agreements],
            "upcoming_agreements": [_agreement_brief(row) for row in upcoming],
            "recent_notifications": _notification_items(db, user_id),
        }

    # ------------------------------------------------------------------ #
    # Administrator
    # ------------------------------------------------------------------ #
    @staticmethod
    def admin_summary(db: Session, user_id: int) -> Dict[str, Any]:
        user_counts = {
            _text(role): int(count)
            for role, count in db.query(User.role, func.count(User.id))
            .group_by(User.role)
            .all()
        }

        industry_rows = (
            db.query(
                Industry.id,
                Industry.industry_name,
                Industry.verification,
                Industry.data_origin,
                Industry.review_started_at,
                Industry.created_at,
            )
            .all()
        )
        demonstrated = [
            row
            for row in industry_rows
            if row.data_origin == DataOrigin.DEMONSTRATION
        ]
        real_industries = [
            row
            for row in industry_rows
            if row.data_origin != DataOrigin.DEMONSTRATION
        ]
        pending_rows = sorted(
            [
                row
                for row in real_industries
                if row.verification == VerificationStatus.PENDING
            ],
            key=lambda row: row.review_started_at or row.created_at or datetime.min,
            reverse=True,
        )

        agreements_by_status = _status_counts(db, ProcurementAgreement)
        confirmed_value = float(
            db.query(func.coalesce(func.sum(ProcurementAgreement.total_value), 0.0))
            .filter(ProcurementAgreement.status.in_(_LIVE_AGREEMENT_STATUSES))
            .scalar()
            or 0.0
        )

        recent_enquiries = _recent(
            db.query(IndustryEnquiry).options(joinedload(IndustryEnquiry.industry))
        )
        recent_negotiations = _recent(db.query(EnquiryNegotiation))
        recent_agreements = _recent(db.query(ProcurementAgreement))

        activity: List[Dict[str, Any]] = []
        for enquiry_row in recent_enquiries:
            activity.append(
                {
                    "type": "enquiry",
                    "code": enquiry_row.enquiry_code,
                    "summary": (
                        f"Enquiry {enquiry_row.enquiry_code} for "
                        f"{enquiry_row.crop_id}"
                    ),
                    "status": _text(enquiry_row.status),
                    "created_at": _iso(enquiry_row.created_at),
                    "link": "/industry-connect?tab=enquiries",
                }
            )
        for negotiation_row in recent_negotiations:
            activity.append(
                {
                    "type": "negotiation",
                    "code": negotiation_row.negotiation_code,
                    "summary": (
                        f"Negotiation {negotiation_row.negotiation_code} for "
                        f"{negotiation_row.crop_id}"
                    ),
                    "status": _text(negotiation_row.status),
                    "created_at": _iso(negotiation_row.created_at),
                    "link": "/negotiations",
                }
            )
        for agreement_row in recent_agreements:
            activity.append(
                {
                    "type": "agreement",
                    "code": agreement_row.agreement_code,
                    "summary": (
                        f"Agreement {agreement_row.agreement_code} for "
                        f"{agreement_row.crop_id}"
                    ),
                    "status": _text(agreement_row.status),
                    "created_at": _iso(agreement_row.created_at),
                    "link": "/negotiations?tab=agreements",
                }
            )
        activity.sort(key=lambda item: item["created_at"] or "", reverse=True)

        return {
            "role": UserRole.ADMIN.value,
            "generated_at": _iso(utcnow()),
            "counts": {
                "users": sum(user_counts.values()),
                "farmers": user_counts.get(UserRole.FARMER.value, 0),
                "buyers": user_counts.get(UserRole.BUYER.value, 0),
                "admins": user_counts.get(UserRole.ADMIN.value, 0),
                "pending_buyer_approvals": int(
                    db.query(func.count(BuyerProfile.id))
                    .filter(BuyerProfile.is_approved.is_(False))
                    .scalar()
                    or 0
                ),
                "industries": len(real_industries),
                "demonstration_industries": len(demonstrated),
                "industries_pending_review": len(pending_rows),
                "industries_verified": sum(
                    1
                    for row in real_industries
                    if row.verification == VerificationStatus.VERIFIED
                ),
                "industries_rejected": sum(
                    1
                    for row in real_industries
                    if row.verification == VerificationStatus.REJECTED
                ),
                "industries_suspended": sum(
                    1
                    for row in real_industries
                    if row.verification == VerificationStatus.SUSPENDED
                ),
                "requirements": int(
                    db.query(func.count(IndustryRequirement.id)).scalar() or 0
                ),
                "enquiries": int(
                    db.query(func.count(IndustryEnquiry.id)).scalar() or 0
                ),
                "negotiations": int(
                    db.query(func.count(EnquiryNegotiation.id)).scalar() or 0
                ),
                "agreements": int(
                    db.query(func.count(ProcurementAgreement.id)).scalar() or 0
                ),
                "agreements_by_status": agreements_by_status,
                "active_agreement_value_inr": confirmed_value,
                "unread_notifications": NotificationService.unread_count(db, user_id),
            },
            "pending_industries": [
                {
                    "id": row.id,
                    "industry_name": row.industry_name,
                    "verification": _text(row.verification),
                    "review_started_at": _iso(row.review_started_at),
                    "created_at": _iso(row.created_at),
                    "link": "/admin/buyers",
                    "data_origin": "user_registered",
                }
                for row in pending_rows[:RECENT_LIMIT]
            ],
            "recent_enquiries": [_enquiry_brief(row) for row in recent_enquiries],
            "recent_negotiations": [
                _negotiation_brief(row) for row in recent_negotiations
            ],
            "recent_agreements": [_agreement_brief(row) for row in recent_agreements],
            "recent_activity": activity[:ADMIN_RECENT_ACTIVITY_LIMIT],
            "recent_notifications": _notification_items(db, user_id),
            "demonstration_notice": (
                "Demonstration industries are labelled and excluded from real "
                "industry totals. They cannot be verified or transact."
                if demonstrated
                else None
            ),
        }
