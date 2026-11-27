"""Phase 3 crop knowledge schemas."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from backend.app.database.domain.enums import ProvenanceStatus

VALID = {s.value for s in ProvenanceStatus}


class KnowledgeSection(BaseModel):
    verification_status: str
    sources: list[dict[str, Any]] = []
    model_config = {"extra": "allow"}

    @field_validator("verification_status")
    @classmethod
    def check_status(cls, v: str) -> str:
        if v not in VALID:
            raise ValueError(f"Unknown verification_status '{v}'.")
        return v


class CropKnowledgeOut(BaseModel):
    crop_id: str
    common_name: str
    scientific_name: str
    knowledge_version: str
    reviewed_at: Optional[str] = None
    crop_information: KnowledgeSection
    harvesting: KnowledgeSection
    quality_assessment: KnowledgeSection
    sorting_grading: KnowledgeSection
    post_harvest_handling: KnowledgeSection
    storage: KnowledgeSection
    common_problems: list[dict[str, Any]] = []
    value_addition: KnowledgeSection
    sources: list[dict[str, Any]] = []
    overall_verification_status: str

    @field_validator("overall_verification_status")
    @classmethod
    def check_overall(cls, v: str) -> str:
        if v not in VALID:
            raise ValueError(f"Unknown verification_status '{v}'.")
        return v


class CropKnowledgeCoverageOut(BaseModel):
    crop_id: str
    common_name: str
    sections: dict[str, str]
    overall_verification_status: str
