"""Phase 1 provenance schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.database.domain.enums import ProvenanceStatus

STATUS_VALUES = {s.value for s in ProvenanceStatus}


class ProvenanceMetadataIn(BaseModel):
    entity_type: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=64)
    source_name: Optional[str] = Field(default=None, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=512)
    source_reference: Optional[str] = Field(default=None, max_length=255)
    observed_at: Optional[datetime] = None
    retrieved_at: Optional[datetime] = None
    last_verified_at: Optional[datetime] = None
    verification_status: str
    data_origin: Optional[str] = Field(default=None, max_length=48)
    notes: Optional[str] = None

    @field_validator("verification_status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        if v not in STATUS_VALUES:
            raise ValueError(f"Unknown verification_status '{v}'.")
        return v

    @field_validator("source_url")
    @classmethod
    def url_scheme(cls, v: Optional[str]) -> Optional[str]:
        if v and not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("source_url must be an http(s) URL.")
        return v

    @field_validator("entity_type", "entity_id")
    @classmethod
    def non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank.")
        return v


class ProvenanceMetadataOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: str
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    source_reference: Optional[str] = None
    observed_at: Optional[datetime] = None
    retrieved_at: Optional[datetime] = None
    last_verified_at: Optional[datetime] = None
    verification_status: str
    data_origin: Optional[str] = None
    notes: Optional[str] = None
    created_by_user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class ProvenanceStatusOut(BaseModel):
    value: str
    label: str
    description: str
    requires_evidence: bool


class ProvenanceStatusListOut(BaseModel):
    statuses: list[ProvenanceStatusOut]
    note: str
