"""Phase 4 decision-support advisory schemas."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class StorageAdvisorOut(BaseModel):
    crop_id: str
    crop_name: str
    verification_status: str
    temperature_parameters: list[dict[str, Any]] = []
    relative_humidity_percent: Optional[float] = None
    storage_duration_days: Optional[Any] = None
    handling_precautions: list[str] = []
    risks: list[str] = []
    farmer_records: list[dict[str, Any]] = []
    pending_fields: list[str] = []
    sources: list[dict[str, Any]] = []
    disclaimer: str


class HarvestingAdvisorOut(BaseModel):
    crop_id: str
    crop_name: str
    verification_status: str
    maturity_indicators: list[str] = []
    methods: list[str] = []
    precautions: list[str] = []
    initial_handling: list[str] = []
    pending_fields: list[str] = []
    sources: list[dict[str, Any]] = []
    disclaimer: str


class QualityDecisionOut(BaseModel):
    analysis_id: Optional[int] = None
    analysis_code: Optional[str] = None
    crop_id: str
    source: Optional[str] = None
    grade_counts: dict[str, int] = {}
    grade_source_label: str
    external_quality_note: str
    internal_quality_note: str
    advice: list[str] = []
    provenance: str = "ESTIMATE"


class ValueAdditionAdvisorOut(BaseModel):
    crop_id: str
    crop_name: str
    verification_status: str
    products: list[dict[str, Any]] = []
    pending_fields: list[str] = []
    calculator_available: bool = True
    disclaimer: str


class IndustryAdvisorOut(BaseModel):
    crop_id: str
    verified_industry_count: int
    demonstration_industry_count: int
    active_requirements_count: int
    matches: list[dict[str, Any]] = []
    message: str
    disclaimer: str


class ProfitComparisonOut(BaseModel):
    crop_id: str
    quantity_kg: float
    observation_date: Optional[str] = None
    unit: str = "INR"
    price_basis: str = ""
    raw_sale: dict[str, Any]
    storage: dict[str, Any]
    value_addition: dict[str, Any]
    missing_information: list[str] = []
    disclaimer: str
