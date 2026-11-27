"""
Pydantic Schemas for Grading Standards
"""
from typing import Optional, Any
from pydantic import BaseModel
from backend.app.schemas.common import ProvenanceType, VerificationStatus

class GradingStandardSummary(BaseModel):
    standard_id: str
    crop_id: str
    standard_type: str
    governing_body: str
    standard_name: str
    gazette_or_protocol_reference: Optional[str] = None
    legal_applicability: Optional[str] = None
    quality_classes: list[dict[str, Any]]
    size_grading: Optional[list[dict[str, Any]]] = None
    disclaimer: Optional[str] = None
    source_name: str
    source_url: str
    provenance_type: ProvenanceType
    verification_status: VerificationStatus

class GradingResponse(BaseModel):
    crop_id: str
    total_standards: int
    standards: list[GradingStandardSummary]

