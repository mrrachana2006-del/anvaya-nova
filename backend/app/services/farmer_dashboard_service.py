"""Farmer dashboard aggregation service."""
from __future__ import annotations

from typing import Any, Dict

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing, QualityAnalysis
from backend.app.database.domain.commerce import ProcurementRequest
from backend.app.database.domain.enums import ListingStatus
from backend.app.database.domain.identity import FarmerCrop, FarmerProfile
from backend.app.database.domain.platform import Notification

# Dashboard cards only need a small recent slice; totals come from SQL aggregates so a
# farmer with thousands of rows never causes the whole table slice to be loaded.
RECENT_LISTING_LIMIT = 20
RECENT_PROCUREMENT_LIMIT = 20
RECENT_ACTIVITY_LIMIT = 10
NOTIFICATION_LIMIT = 20


def _text(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


class FarmerDashboardService:
    @staticmethod
    def get_dashboard(db: Session, user_id: int) -> Dict[str, Any]:
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        if farmer is None:
            return {
                "profile": None,
                "crops": [],
                "quality_analyses_count": 0,
                "latest_analysis": None,
                "listings": [],
                "listings_count": 0,
                "listing_status_counts": {},
                "available_stock_kg": 0.0,
                "procurement": [],
                "procurement_count": 0,
                "notifications": [],
                "recent_activity": [],
            }

        # Registered crops are a small, fixed-size set per farmer, so loading them is
        # intentional (category C in the PERF-02 inventory).
        crops = db.query(FarmerCrop).filter(FarmerCrop.farmer_id == farmer.id).all()

        analyses_query = db.query(QualityAnalysis).filter(
            QualityAnalysis.farmer_id == farmer.id
        )
        quality_analyses_count = int(analyses_query.count())
        latest_row = analyses_query.order_by(
            QualityAnalysis.created_at.desc(), QualityAnalysis.id.desc()
        ).first()
        recent_rows = (
            analyses_query.order_by(
                QualityAnalysis.created_at.desc(), QualityAnalysis.id.desc()
            )
            .limit(RECENT_ACTIVITY_LIMIT)
            .all()
        )

        listings_query = db.query(ProduceListing).filter(
            ProduceListing.farmer_id == farmer.id
        )
        listings_count = int(listings_query.count())
        status_rows = (
            db.query(ProduceListing.status, func.count(ProduceListing.id))
            .filter(ProduceListing.farmer_id == farmer.id)
            .group_by(ProduceListing.status)
            .all()
        )
        listing_status_counts = {
            _text(status): int(count) for status, count in status_rows
        }
        available_stock_kg = float(
            db.query(func.coalesce(func.sum(ProduceListing.quantity_kg), 0.0))
            .filter(
                ProduceListing.farmer_id == farmer.id,
                ProduceListing.status.in_(
                    [
                        ListingStatus.PUBLISHED,
                        ListingStatus.ACTIVE,
                        ListingStatus.PARTIALLY_AVAILABLE,
                    ]
                ),
            )
            .scalar()
            or 0.0
        )
        listings = (
            listings_query.order_by(
                ProduceListing.created_at.desc(), ProduceListing.id.desc()
            )
            .limit(RECENT_LISTING_LIMIT)
            .all()
        )

        procurement_query = db.query(ProcurementRequest).filter(
            ProcurementRequest.farmer_id == farmer.id
        )
        procurement_count = int(procurement_query.count())
        procs = (
            procurement_query.order_by(
                ProcurementRequest.created_at.desc(), ProcurementRequest.id.desc()
            )
            .limit(RECENT_PROCUREMENT_LIMIT)
            .all()
        )

        notifs = (
            db.query(Notification)
            .filter(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(NOTIFICATION_LIMIT)
            .all()
        )

        latest = None
        if latest_row is not None:
            a = latest_row
            latest = {
                "id": a.id,
                "analysis_code": a.analysis_code,
                "crop_id": a.crop_id,
                "detected_count": a.detection_count,
                "grade_a_count": a.grade_a_count,
                "grade_b_count": a.grade_b_count,
                "grade_c_count": a.grade_c_count,
                "reject_count": a.reject_count,
                "status": _text(a.status),
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }

        return {
            "profile": {
                "id": farmer.id,
                "farmer_code": farmer.farmer_code,
                "state": farmer.state,
                "district": farmer.district,
                "taluk": farmer.taluk,
                "village": farmer.village,
                "land_area_acres": farmer.land_area_acres,
                "farming_type": farmer.farming_type,
            },
            "crops": [
                {
                    "crop_id": c.crop_id,
                    "season": c.season,
                    "area_acres": c.area_acres,
                    # FarmerCrop has no expected-yield / farming-type columns; keep honest nulls.
                    "expected_yield_kg": None,
                    "farming_type": None,
                }
                for c in crops
            ],
            "quality_analyses_count": quality_analyses_count,
            "latest_analysis": latest,
            "listings": [
                {
                    "id": l.id,
                    "listing_code": l.listing_code,
                    "crop_id": l.crop_id,
                    "grade": _text(l.grade),
                    "quantity_kg": l.quantity_kg,
                    "status": _text(l.status),
                    "created_at": l.created_at.isoformat() if l.created_at else None,
                }
                for l in listings
            ],
            "listings_count": listings_count,
            "listing_status_counts": listing_status_counts,
            "available_stock_kg": available_stock_kg,
            "procurement": [
                {
                    "id": p.id,
                    "request_code": p.request_code,
                    "crop_id": p.crop_id,
                    "status": _text(p.status),
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                }
                for p in procs
            ],
            "procurement_count": procurement_count,
            "notifications": [
                {
                    "id": n.id,
                    "title": n.title,
                    "body": n.message,
                    "severity": _text(n.severity),
                    "is_read": n.is_read,
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                }
                for n in notifs
            ],
            "recent_activity": [
                {
                    "type": "quality_analysis",
                    "code": a.analysis_code,
                    "crop_id": a.crop_id,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
                for a in recent_rows
            ],
        }
