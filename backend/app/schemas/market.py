"""Market schemas."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class MarketStatusResponse(BaseModel):
    status: str
    resource_id: str
    title: str
    contributing_agency: str
    api_endpoint: str
    license: str
    verification_status: str
    provenance_type: str
    total_local_records: int
    last_checked_at: str
    notice: str


class MarketPriceItem(BaseModel):
    state: str
    district: str
    market: str
    commodity: str
    variety: str
    arrival_date: str
    min_price: float
    max_price: float
    modal_price: float
    arrivals_qtl: float
    source_name: str
    source_url: str
    provenance_type: str
    verification_status: str


class MarketPricesResponse(BaseModel):
    total_records: int
    data: List[MarketPriceItem]
    message: str
    notice: str


class MarketAlertCreate(BaseModel):
    crop_id: str = Field(min_length=1, max_length=64)
    market: Optional[str] = Field(default=None, max_length=128)
    rule_type: str = Field(pattern="^(surge|drop)$")
    threshold_value: float = Field(gt=0)


class MarketAlertOut(BaseModel):
    id: int
    user_id: int
    crop_id: str
    market: Optional[str] = None
    rule_type: str
    threshold_value: float
    is_active: bool
    last_triggered_at: Optional[str] = None
    created_at: str
    updated_at: str


class MarketAlertListResponse(BaseModel):
    total: int
    page: int = 1
    page_size: int = 20
    items: List[MarketAlertOut]


class MarketTrendPoint(BaseModel):
    date: str
    min_price: float
    max_price: float
    modal_price: float
    arrivals_qtl: float
    record_count: int


class MarketTrendResponse(BaseModel):
    commodity: str
    state: Optional[str] = None
    district: Optional[str] = None
    points: List[MarketTrendPoint]
    notice: str


class MarketComparisonOut(BaseModel):
    commodity: str
    market_count: int
    highest_market: Optional[str] = None
    highest_modal_price: Optional[float] = None
    lowest_market: Optional[str] = None
    lowest_modal_price: Optional[float] = None
    difference: Optional[float] = None
    unit: str = "INR/quintal"
    observation_dates: List[str] = []
    notice: str


class MarketKpiPrimary(BaseModel):
    market: str
    district: Optional[str] = None
    state: Optional[str] = None
    min_price: Optional[float] = None
    modal_price: float
    max_price: Optional[float] = None
    source_name: Optional[str] = None


class MarketKpiHighest(BaseModel):
    market: str
    modal_price: float
    difference_vs_primary: float
    same_observation_date: bool


class MarketKpiSummary(BaseModel):
    crop_id: str
    crop_name: str
    commodity: str
    observation_date: str
    unit: str = "INR/quintal"
    primary: MarketKpiPrimary
    band_min_price: Optional[float] = None
    band_max_price: Optional[float] = None
    comparable_market_count: int
    highest: MarketKpiHighest
    disclaimer: str


class CropMarketPriceSummary(BaseModel):
    crop_id: str
    crop_name: str
    commodity: str
    market_count: int
    latest_modal_price: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    observation_date: Optional[str] = None
    unit: str = "INR/quintal"


class IngestionRunOut(BaseModel):
    id: int
    trigger: str
    started_at: str
    finished_at: Optional[str] = None
    status: str
    records_fetched: int
    records_inserted: int
    duplicate_records: int
    rejected_records: int
    failed_requests: int
    latest_observation_date: Optional[str] = None
    message: Optional[str] = None
    error_message: Optional[str] = None


class IngestionRequest(BaseModel):
    crop_id: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    commodity: Optional[str] = None
    page_size: int = Field(default=500, ge=1, le=2000)
    max_pages: int = Field(default=4, ge=1, le=20)
    dry_run: bool = False


class GradeWisePriceEstimate(BaseModel):
    commodity: str
    grade: str
    base_modal_price: float
    grade_adjustment_factor: float
    estimated_price: float
    source: str
    verification_status: str
    notice: str