"""Farmer dashboard aggregation service."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing, QualityAnalysis
from backend.app.database.domain.commerce import ProcurementRequest
from backend.app.database.domain.identity import FarmerCrop, FarmerProfile
from backend.app.database.domain.platform import Notification


class FarmerDashboardService:
    @staticmethod
    def get_dashboard(db: Session, user_id: int) -> Dict[str, Any]:
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        if farmer is None:
            return {"profile": None, "crops": [], "quality_analyses_count": 0,
                    "latest_analysis": None, "listings": [], "procurement": [],
                    "notifications": [], "recent_activity": []}

        crops = db.query(FarmerCrop).filter(FarmerCrop.farmer_id == farmer.id).all()
        analyses = (
            db.query(QualityAnalysis)
            .filter(QualityAnalysis.farmer_id == farmer.id)
            .order_by(QualityAnalysis.created_at.desc())
            .all()
        )
        listings = db.query(ProduceListing).filter(ProduceListing.farmer_id == farmer.id).all()
        procs = db.query(ProcurementRequest).filter(ProcurementRequest.farmer_id == farmer.id).all()
        notifs = (
            db.query(Notification)
            .filter(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(20)
            .all()
        )

        latest = None
        if analyses:
            a = analyses[0]
            latest = {
                "id": a.id,
                "analysis_code": a.analysis_code,
                "crop_id": a.crop_id,
                "detected_count": a.detection_count,
                "grade_a_count": a.grade_a_count,
                "grade_b_count": a.grade_b_count,
                "grade_c_count": a.grade_c_count,
                "reject_count": a.reject_count,
                "status": a.status.value if hasattr(a.status, "value") else str(a.status),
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
                {"crop_id": c.crop_id, "season": c.season, "area_acres": c.area_acres,
                 # FarmerCrop has no expected-yield / farming-type columns; keep honest nulls.
                 "expected_yield_kg": None, "farming_type": None}
                for c in crops
            ],
            "quality_analyses_count": len(analyses),
            "latest_analysis": latest,
            "listings": [
                {"id": l.id, "listing_code": l.listing_code, "crop_id": l.crop_id,
                 "grade": l.grade.value if hasattr(l.grade, "value") else str(l.grade),
                 "quantity_kg": l.quantity_kg, "status": l.status.value if hasattr(l.status, "value") else str(l.status),
                 "created_at": l.created_at.isoformat() if l.created_at else None}
                for l in listings
            ],
            "procurement": [
                {"id": p.id, "request_code": p.request_code, "crop_id": p.crop_id,
                 "status": p.status.value if hasattr(p.status, "value") else str(p.status),
                 "created_at": p.created_at.isoformat() if p.created_at else None}
                for p in procs
            ],
            "notifications": [
                {"id": n.id, "title": n.title, "body": n.body, "severity": n.severity.value if hasattr(n.severity, "value") else str(n.severity),
                 "is_read": n.is_read, "created_at": n.created_at.isoformat() if n.created_at else None}
                for n in notifs
            ],
            "recent_activity": [
                {"type": "quality_analysis", "code": a.analysis_code, "crop_id": a.crop_id,
                 "created_at": a.created_at.isoformat() if a.created_at else None}
                for a in analyses[:10]
            ],
        }