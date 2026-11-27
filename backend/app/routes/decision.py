"""Decision-support routes."""
from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.deps import FarmerUser, DbSession
from backend.app.schemas.decision import DecisionEvaluateRequest, DecisionEvaluateResponse, DecisionIntegratedRequest, DecisionIntegratedResponse
from backend.app.services.decision_service import evaluate_integrated, evaluate_scenarios

router = APIRouter(prefix="/decision", tags=["Decision Support"])


@router.post("/evaluate", response_model=DecisionEvaluateResponse)
def evaluate(payload: DecisionEvaluateRequest, db: DbSession, user: FarmerUser):
    result = evaluate_scenarios(
        crop=payload.crop,
        quantity_kg=payload.quantity_kg,
        grade=payload.grade,
        current_market_price=payload.current_market_price,
        storage_duration_days=payload.storage_duration_days,
        storage_cost_per_day=payload.storage_cost_per_day,
        transport_cost=payload.transport_cost,
        processing_cost_per_kg=payload.processing_cost_per_kg,
        buyer_offer_price=payload.buyer_offer_price,
        processing_yield_factor=payload.processing_yield_factor,
    )
    return result


@router.post("/integrated", response_model=DecisionIntegratedResponse)
def evaluate_integrated_endpoint(payload: DecisionIntegratedRequest, db: DbSession, user: FarmerUser):
    return evaluate_integrated(payload, db=db)