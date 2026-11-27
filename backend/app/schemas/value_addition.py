"""
Pydantic Schemas for Agricultural Value Addition & Food Processing Pathways.
"""
from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from backend.app.schemas.common import ProvenanceType, VerificationStatus


class ValueAdditionProductSummary(BaseModel):
    pathway_id: Optional[str] = None
    target_product: Optional[str] = None
    minimum_tss_brix: Optional[float] = None
    maximum_moisture_percent: Optional[float] = None
    reference_file: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    product_category: Optional[str] = None
    verification_status: Optional[str] = None


class ValueAdditionIndexResponse(BaseModel):
    index_name: str
    crop_id: str
    governing_frameworks: List[str]
    supported_products: List[ValueAdditionProductSummary]
    disclaimer: str
    source_name: str
    source_url: str
    collected_at: str
    published_at: Optional[str] = None
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    unit: Optional[str] = None


class MandatoryFSSAIStandards(BaseModel):
    minimum_tss_brix: float
    minimum_acidity_percent: Optional[float] = None
    maximum_moisture_percent: Optional[float] = None
    permitted_additives: List[str] = []
    pathogen_limits: str


class TechnicalProcessingParameters(BaseModel):
    break_method: str
    thermal_treatment: str
    concentration_technology: str
    theoretical_input_output_basis: str
    derived_process_moisture: Optional[str] = None


class RawMaterialSuitabilityCriteria(BaseModel):
    recommended_maturity_stage: str
    color_requirement: str
    tolerated_defects: str
    prohibited_defects: List[str] = []


class ValueAdditionPathwayDetailResponse(BaseModel):
    pathway_id: str
    crop_id: str
    target_product: str
    regulatory_standard_reference: str
    mandatory_fssai_standards: MandatoryFSSAIStandards
    technical_processing_parameters: TechnicalProcessingParameters
    raw_material_suitability_criteria: RawMaterialSuitabilityCriteria
    operational_limitations_and_disclaimer: str
    source_name: str
    source_url: str
    collected_at: str
    published_at: Optional[str] = None
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    unit: Optional[str] = None


# --------------------------------------------------------------------------- #
# Phase D: crop-wise value-addition catalogue + processing calculator
# --------------------------------------------------------------------------- #
class ValueAdditionProductCard(BaseModel):
    product_id: str
    product_name: str
    product_category: str
    processing_method: str
    required_raw_material: str
    required_raw_material_grade: str
    equipment: List[str] = []
    processing_stages: List[str] = []
    by_products: List[str] = []
    packaging_options: List[str] = []
    storage_requirements: str
    b2b_buyer_categories: List[str] = []
    b2c_channels: List[str] = []
    conversion_ratio_status: str
    conversion_ratio_note: str
    verification_status: VerificationStatus
    provenance_type: ProvenanceType
    source_name: str
    source_url: Optional[str] = None
    collected_at: str
    disclaimer: str


class ValueAdditionCropIndexResponse(BaseModel):
    index_name: str
    crop_id: str
    crop_name: str
    governing_frameworks: List[str] = []
    supported_products: List[ValueAdditionProductSummary] = []
    products: List[ValueAdditionProductCard] = []
    disclaimer: str
    source_name: str
    source_url: Optional[str] = None
    collected_at: str
    published_at: Optional[str] = None
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    unit: Optional[str] = None
    equipment_note: str
    labour_energy_note: str


class ProcessingCalculationRequest(BaseModel):
    raw_material_quantity_kg: float = Field(gt=0, le=1_000_000)
    conversion_ratio: Optional[float] = Field(default=None, gt=0, le=10)
    raw_material_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    processing_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    labour_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    electricity_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    packaging_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    transport_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    other_cost_total: float = Field(default=0, ge=0, le=10_000_000)
    wastage_pct: float = Field(default=0, ge=0, lt=100)
    selling_price_per_kg: Optional[float] = Field(default=None, gt=0, le=100000)


class ProcessingCalculationResponse(BaseModel):
    raw_material_quantity_kg: float
    conversion_ratio_used: Optional[float] = None
    conversion_ratio_status: str
    finished_quantity_kg: Optional[float] = None
    raw_material_cost: float
    processing_expenses: float
    total_investment: float
    gross_revenue: Optional[float] = None
    net_return: Optional[float] = None
    net_return_per_kg: Optional[float] = None
    break_even_price_per_kg: Optional[float] = None
    estimated_wastage_quantity_kg: float
    assumptions: List[str]
    provenance: str = "ESTIMATE"
    disclaimer: str
