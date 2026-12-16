"""Stage 6.7 — industry (buyer organisation) dashboard."""
from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.deps import BuyerUser, DbSession
from backend.app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/buyers", tags=["Industry Dashboard"])


@router.get("/me/dashboard")
def get_my_dashboard(db: DbSession, user: BuyerUser):
    return DashboardService.industry_summary(db, user.id)
