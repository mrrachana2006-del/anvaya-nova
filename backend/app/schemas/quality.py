"""Pydantic schemas for persisted quality analyses."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AiPredictionIn(BaseModel):
    item_index: int
    bbox: List[float]
    detection_confidence: float
    freshness: str
    freshness_confidence: float
    grade: str
    grade_confidence: float
    grade_distribution: Dict[str, float] = Field(default_factory=dict)
    defect_type: str = "none"


class QualityAnalysisCreate(BaseModel):
    crop_id: str
    grading_standard_id: str
    vision_result: Dict[str, Any]  # full VisionInferenceResponse payload


class QualityAnalysisSummary(BaseModel):
    id: int
    analysis_code: str
    farmer_id: int
    crop_id: str
    status: str
    source: str
    detected_count: int
    fresh_count: int
    rotten_count: int
    grade_a_count: int
    grade_b_count: int
    grade_c_count: int
    reject_count: int
    marketable_recovery_percentage: float
    model_id: Optional[str] = None
    model_version: Optional[str] = None
    created_at: datetime
    image_url: Optional[str] = None


class QualityAnalysisDetail(QualityAnalysisSummary):
    grading_standard_id: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    provenance: Dict[str, Any] = Field(default_factory=dict)
    specimens: List[AiPredictionIn] = Field(default_factory=list)
    disclaimers: Dict[str, str] = Field(default_factory=dict)
    image_metadata: Dict[str, Any] = Field(default_factory=dict)
    inference_duration_ms: Optional[int] = None


class QualityAnalysisListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[QualityAnalysisSummary]