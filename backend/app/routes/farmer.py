"""Farmer dashboard routes."""
from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.deps import FarmerUser, DbSession
from backend.app.services.dashboard_service import DashboardService
from backend.app.services.farmer_dashboard_service import FarmerDashboardService

router = APIRouter(prefix="/farmers", tags=["Farmer Dashboard"])


@router.get("/me/dashboard")
def get_my_dashboard(db: DbSession, user: FarmerUser):
    payload = FarmerDashboardService.get_dashboard(db=db, user_id=user.id)
    # Stage 6.7 adds the cross-module summary without changing the existing
    # dashboard fields that earlier stages already consume.
    payload["summary"] = DashboardService.farmer_summary(db, user.id)
    return payload
