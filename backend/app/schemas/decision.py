"""Decision-support schemas."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DecisionEvaluateRequest(BaseModel):
    crop: str = "Tomato"
    quantity_kg: float = Field(gt=0)
    grade: str = "A"
    current_market_price: float = Field(ge=0)
    storage_duration_days: int = 0
    storage_cost_per_day: float = 0.0
    transport_cost: float = 0.0
    processing_cost_per_kg: float = 0.0
    buyer_offer_price: Optional[float] = None
    processing_yield_factor: float = 0.6


class DecisionScenario(BaseModel):
    name: str
    assumption: str
    gross_revenue: float
    known_costs: float
    net_revenue: float
    unit_price: float


class DecisionOption(BaseModel):
    option: str
    label: str
    gross_revenue: Optional[float] = None
    total_expenses: Optional[float] = None
    net_return: Optional[float] = None
    data_status: str
    assumptions: List[str] = []
    missing_data: List[str] = []


class DecisionIntegratedRequest(BaseModel):
    crop: str = "Tomato"
    quantity_kg: float = Field(gt=0)
    grade: str = "A"
    state: Optional[str] = None
    district: Optional[str] = None
    current_market_price: Optional[float] = Field(default=None, ge=0)
    market_price_source: Optional[str] = None
    use_latest_market_price: bool = False
    storage_duration_days: int = 0
    storage_cost_per_day: float = 0.0
    transport_cost: float = 0.0
    handling_cost: float = 0.0
    processing_cost_per_kg: float = 0.0
    processing_conversion_ratio: Optional[float] = None
    processing_selling_price_per_kg: Optional[float] = None
    buyer_offer_price: Optional[float] = None
    b2c_price_per_kg: Optional[float] = None
    b2c_retail_price_reference_id: Optional[int] = None
    b2c_wastage_pct: float = 0.0
    b2c_packaging_cost_per_kg: float = 0.0
    b2c_transport_cost_total: float = 0.0
    b2c_marketing_cost_total: float = 0.0
    b2c_commission_pct: float = 0.0
    expected_future_price_per_kg: Optional[float] = None


class DecisionIntegratedResponse(BaseModel):
    crop: str
    grade: str
    quantity_kg: float
    options: List[DecisionOption]
    recommendation: str
    recommendation_reason: str
    missing_data: List[str]
    assumptions: List[str]
    disclaimer: str
    provenance: str = "ESTIMATE"


class DecisionEvaluateResponse(BaseModel):
    crop: str
    grade: str
    quantity_kg: float
    current_market_price: float
    scenarios: List[DecisionScenario]
    best_scenario: str
    notes: List[str]
