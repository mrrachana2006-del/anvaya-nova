"""
Pydantic Schemas for Post-Harvest Handling, Cold Chain Storage, and Farmer Action Plans.
"""
from typing import List, Optional, Dict, Any, Literal
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field
from backend.app.schemas.common import ProvenanceType, VerificationStatus


class TemperatureRangeSpec(BaseModel):
    maturity_stage: str
    temperature_min_celsius: float
    temperature_max_celsius: float
    optimal_celsius: float
    intended_purpose: str
    scientific_rationale: Optional[str] = None


class RelativeHumiditySpec(BaseModel):
    min_percent: float = Field(..., ge=0, le=100)
    max_percent: float = Field(..., ge=0, le=100)
    optimal_percent: float = Field(..., ge=0, le=100)
    rationale: str


class HandlingPrecaution(BaseModel):
    precaution_category: str
    directive: str
    risk_mitigated: str


class ChillingInjuryWarning(BaseModel):
    critical_temperature_threshold_celsius: float
    risk_description: str
    observable_symptoms: List[str]
    physiological_mechanism: str
    irreversibility_warning: Optional[str] = None


class TraceableCitation(BaseModel):
    citation_type: str
    title: str
    issuing_body: str
    reference_code: str
    publication_year: Optional[int] = None
    url: Optional[str] = None
    verification_status: Optional[str] = None
    relevant_section: Optional[str] = None


class ComparativeShelfLifeBenchmark(BaseModel):
    environment_name: str
    temperature_range: str
    duration_days_min: int
    duration_days_max: int
    physiological_notes: str
    primary_risk_or_benefit: Optional[str] = None


class SupplyChainLossStage(BaseModel):
    stage_name: str
    baseline_loss_percentage_range: str
    primary_causes: str
    recommended_intervention: str


class ZeroEnergyCoolChamberBlueprint(BaseModel):
    model_name: str
    governing_institution: str
    construction_specs: List[str]
    temperature_drop_celsius: str
    relative_humidity_percent: str
    estimated_capital_cost_inr: str
    operational_lifespan: Optional[str] = None


class PostHarvestProtocolResponse(BaseModel):
    protocol_id: str
    crop_id: str
    variety_scope: List[str] = []
    recommended_temperature_ranges: List[TemperatureRangeSpec]
    relative_humidity: RelativeHumiditySpec
    handling_precautions: List[HandlingPrecaution]
    chilling_injury_warnings: ChillingInjuryWarning
    applicability_and_limitations: str
    source_name: str
    source_url: str
    collected_at: str
    published_at: Optional[str] = None
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    unit: Optional[str] = "deg_C"
    traceable_citations: List[TraceableCitation] = []
    comparative_shelf_life_benchmarks: List[ComparativeShelfLifeBenchmark] = []
    supply_chain_loss_stages: List[SupplyChainLossStage] = []
    zero_energy_cool_chamber_blueprint: Optional[ZeroEnergyCoolChamberBlueprint] = None


class ChillingInjuryDetailResponse(BaseModel):
    crop_id: str
    protocol_id: str
    critical_temperature_threshold_celsius: float
    risk_description: str
    observable_symptoms: List[str]
    physiological_mechanism: str
    irreversibility_warning: Optional[str] = None
    handling_precautions: List[HandlingPrecaution]
    source_name: str
    source_url: str
    provenance_type: ProvenanceType
    verification_status: VerificationStatus


class ChannelAllocation(BaseModel):
    channel: Literal["fresh_mandi", "cold_storage_holding", "value_addition", "composting_discard"]
    channel_display_name: str
    percentage: float
    quantity_kg: float
    recommended_timing: str
    rationale: str


class ValueAdditionEligibility(BaseModel):
    is_eligible_for_human_food: bool
    recommended_pathways: List[str] = []
    secondary_inspection_required: bool = False
    prohibited_reason: Optional[str] = None
    veterinary_safety_warning: Optional[str] = None
    disclaimer: str


class FarmerActionPlanRequest(BaseModel):
    crop_id: str = "crop_tomato"
    lot_id: Optional[str] = "LOT-402"
    quantity_kg: float = Field(..., gt=0)
    freshness_score: float = Field(..., ge=0, le=100)
    quality_grade: Literal["A", "B", "C", "Reject"]
    storage_type: Optional[Literal["ambient", "cold_storage", "zero_energy_cool_chamber"]] = "ambient"
    days_to_market: Optional[int] = Field(2, ge=0, le=30)


class CropStorageIndexResponse(BaseModel):
    index_name: str
    crop_id: str
    crop_name: str
    harvest_maturity_indicators: str
    harvesting_method: str
    sorting_and_grading: str
    cleaning: str
    drying_or_curing: str
    pre_cooling: str
    recommended_packaging: str
    storage_temperature: str
    relative_humidity: str
    ventilation: str
    storage_duration: str
    handling_precautions: List[str] = []
    transportation: str
    common_defects: List[str] = []
    loss_prevention: List[str] = []
    storage_facilities: List[str] = []
    lower_grade_processing: str
    source_name: str
    source_url: Optional[str] = None
    collected_at: str
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    disclaimer: str
    verified_protocol_available: bool = False
    verified_protocol_endpoint: Optional[str] = None


class StorageDecisionRequest(BaseModel):
    quantity_kg: float = Field(..., gt=0)
    current_price_per_kg: float = Field(..., gt=0)
    storage_duration_days: int = Field(0, ge=0, le=365)
    storage_cost_per_day: float = Field(0, ge=0)
    wastage_pct: float = Field(0, ge=0, lt=100)
    expected_future_price_per_kg: Optional[float] = Field(None, gt=0)
    transport_cost: float = Field(0, ge=0)
    handling_cost: float = Field(0, ge=0)


class StorageDecisionResponse(BaseModel):
    quantity_kg: float
    current_gross_revenue: float
    storage_expenses: float
    saleable_quantity_kg: float
    expected_future_gross_revenue: Optional[float] = None
    estimated_net_return: Optional[float] = None
    break_even_future_price_per_kg: Optional[float] = None
    difference_vs_sell_now: Optional[float] = None
    scenario_note: str
    assumptions: List[str]
    provenance: str = "ESTIMATE"
    disclaimer: str
class StorageRecordCreate(BaseModel):
    crop_id: str = Field(min_length=1, max_length=64)
    listing_id: Optional[int] = Field(default=None, gt=0)
    variety: Optional[str] = Field(default=None, max_length=120)
    quantity_kg: float = Field(gt=0, le=1_000_000)
    harvest_date: Optional[date] = None
    storage_start_date: date
    storage_facility: Optional[str] = Field(default=None, max_length=120)
    storage_type: Optional[Literal["ambient", "cold_storage", "zero_energy_cool_chamber"]] = None
    observed_temperature_c: Optional[float] = None
    observed_rh_pct: Optional[float] = Field(default=None, ge=0, le=100)
    notes: Optional[str] = None


class StorageRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    record_code: str
    farmer_id: int
    listing_id: Optional[int] = None
    crop_id: str
    variety: Optional[str] = None
    quantity_kg: float
    harvest_date: Optional[date] = None
    storage_start_date: date
    storage_facility: Optional[str] = None
    storage_type: Optional[str] = None
    observed_temperature_c: Optional[float] = None
    observed_rh_pct: Optional[float] = None
    notes: Optional[str] = None
    remaining_quantity_kg: Optional[float] = None
    damaged_quantity_kg: Optional[float] = None
    status: str
    created_at: datetime
    updated_at: datetime


class StorageRecordListResponse(BaseModel):
    total: int
    page: int = 1
    page_size: int = 20
    items: List[StorageRecordOut]


class StorageInspectionCreate(BaseModel):
    inspection_date: date
    observed_quality: Optional[str] = Field(default=None, max_length=255)
    damaged_quantity_kg: Optional[float] = Field(default=None, ge=0)
    remaining_quantity_kg: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = None


class StorageInspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    record_id: int
    inspection_date: date
    observed_quality: Optional[str] = None
    damaged_quantity_kg: Optional[float] = None
    remaining_quantity_kg: Optional[float] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FarmerActionPlanResponse(BaseModel):
    crop_id: str
    lot_id: Optional[str]
    input_summary: Dict[str, Any]
    primary_recommendation: str
    channel_allocations: List[ChannelAllocation]
    storage_directives: List[str]
    value_addition_eligibility: ValueAdditionEligibility
    loss_reduction_checkpoints: List[str]
    food_safety_notice: str
    scientific_disclaimer: str
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
