"""
Pydantic Schemas for Crop Resources
"""
from typing import Optional, Any
from pydantic import BaseModel
from backend.app.schemas.common import ProvenanceType, VerificationStatus

class CropCategory(BaseModel):
    botanical_classification: str
    commercial_classification: str
    agronomic_group: str
    family: Optional[str] = None

class CropSummary(BaseModel):
    crop_id: str
    common_name: str
    scientific_name: str
    category: CropCategory
    provenance_type: ProvenanceType
    verification_status: VerificationStatus

class CropListResponse(BaseModel):
    total_crops: int
    crops: list[CropSummary]

class CropDetailResponse(BaseModel):
    crop_id: str
    common_name: str
    scientific_name: str
    crop_category: CropCategory
    available_quality_attributes: dict[str, Any]
    supported_assessment_methods: list[dict[str, Any]]
    source_name: str
    source_url: str
    collected_at: str
    published_at: Optional[str] = None
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    unit: Optional[str] = None

