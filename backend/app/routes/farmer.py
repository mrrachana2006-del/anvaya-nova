"""Farmer dashboard routes."""
from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.deps import FarmerUser, DbSession
from backend.app.services.farmer_dashboard_service import FarmerDashboardService

router = APIRouter(prefix="/farmers", tags=["Farmer Dashboard"])


@router.get("/me/dashboard")
def get_my_dashboard(db: DbSession, user: FarmerUser):
    return FarmerDashboardService.get_dashboard(db=db, user_id=user.id)