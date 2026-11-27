"""Phase 4 decision-support advisory routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.core.deps import DbSession, FarmerUser
from backend.app.database.domain.identity import FarmerProfile
from backend.app.schemas.decision_support import (
    StorageAdvisorOut, HarvestingAdvisorOut, QualityDecisionOut,
    ValueAdditionAdvisorOut, IndustryAdvisorOut, ProfitComparisonOut,
)
from backend.app.services.decision_support_service import DecisionSupportService

router = APIRouter(prefix="/decision-support", tags=["Decision Support Advisors"])


def _farmer_profile_id(db, user) -> Optional[int]:
    row = db.query(FarmerProfile).filter(FarmerProfile.user_id == user.id).first()
    return row.id if row else None


class ProfitComparisonRequest(BaseModel):
    quantity_kg: float = Field(gt=0, le=1_000_000)
    state: Optional[str] = None
    storage_cost_total: Optional[float] = Field(default=None, ge=0)
    handling_cost_total: float = Field(default=0, ge=0)
    packaging_cost_total: float = Field(default=0, ge=0)
    processing_cost_total: Optional[float] = Field(default=None, ge=0)
    transport_cost_total: Optional[float] = Field(default=None, ge=0)
    expected_future_price_per_kg: Optional[float] = Field(default=None, gt=0)
    conversion_ratio: Optional[float] = Field(default=None, gt=0, le=10)
    value_addition_selling_price_per_kg: Optional[float] = Field(default=None, gt=0)


@router.get("/storage/{crop_id}", response_model=StorageAdvisorOut, status_code=status.HTTP_200_OK)
def storage_advisor(crop_id: str, db: DbSession, user: FarmerUser):
    try:
        return DecisionSupportService.storage_advisor(db, crop_id, _farmer_profile_id(db, user))
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/harvesting/{crop_id}", response_model=HarvestingAdvisorOut, status_code=status.HTTP_200_OK)
def harvesting_advisor(crop_id: str, user: FarmerUser):
    try:
        return DecisionSupportService.harvesting_advisor(crop_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/quality/{crop_id}", response_model=QualityDecisionOut, status_code=status.HTTP_200_OK)
def quality_decision(crop_id: str, db: DbSession, user: FarmerUser, analysis_id: Optional[int] = None):
    try:
        return DecisionSupportService.quality_decision(db, _farmer_profile_id(db, user), analysis_id, crop_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/value-addition/{crop_id}", response_model=ValueAdditionAdvisorOut, status_code=status.HTTP_200_OK)
def value_addition_advisor(crop_id: str, user: FarmerUser):
    try:
        return DecisionSupportService.value_addition_advisor(crop_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/industries/{crop_id}", response_model=IndustryAdvisorOut, status_code=status.HTTP_200_OK)
def industry_advisor(crop_id: str, db: DbSession, user: FarmerUser):
    return DecisionSupportService.industry_advisor(db, crop_id, _farmer_profile_id(db, user))


@router.post("/profit-comparison/{crop_id}", response_model=ProfitComparisonOut, status_code=status.HTTP_200_OK)
def profit_comparison(crop_id: str, payload: ProfitComparisonRequest, db: DbSession, user: FarmerUser):
    try:
        return DecisionSupportService.profit_comparison(
            db, crop_id, payload.quantity_kg, payload.state,
            payload.storage_cost_total, payload.handling_cost_total,
            payload.packaging_cost_total, payload.processing_cost_total,
            payload.expected_future_price_per_kg, payload.conversion_ratio,
            payload.value_addition_selling_price_per_kg, payload.transport_cost_total,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
