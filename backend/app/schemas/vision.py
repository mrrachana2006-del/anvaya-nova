"""
Pydantic Schemas for Real Computer Vision Inference
"""
from typing import List, Dict, Optional
from pydantic import BaseModel, Field


class SpecimenDetection(BaseModel):
    specimen_id: int
    bbox: List[float] = Field(description="Bounding box coordinates [x1, y1, x2, y2]")
    detection_confidence: float = Field(description="Object detection heuristic confidence [0-1]")
    freshness: str = Field(description="Freshness state: 'fresh' or 'rotten'")
    freshness_confidence: float = Field(description="Freshness classification confidence [0-1]")
    grade: str = Field(
        description="AI-predicted Grade A/B/C (experimental classification) or Reject"
    )
    grade_confidence: float = Field(description="Grading classification confidence [0-1]")
    grade_distribution: Dict[str, float] = Field(
        description="Softmax probability distribution across grade classes"
    )
    defect_type: str = Field(default="none", description="Identified defect or surface anomaly")


class BatchSummary(BaseModel):
    total_detected: int
    fresh_count: int
    rotten_count: int
    grade_a_count: int
    grade_b_count: int
    grade_c_count: int
    reject_count: int
    marketable_recovery_percentage: float = Field(
        description="Percentage of detected tomatoes suitable for fresh or processing markets"
    )
    cull_percentage: float = Field(
        description="Percentage of detected tomatoes classified as culls or rejects"
    )


class ImageValidationMetadata(BaseModel):
    original_width: int
    original_height: int
    format: str
    file_size_kb: int
    brightness_mean: float
    sharpness_score: float


class ModelProvenance(BaseModel):
    detector_model: str
    detector_weights_sha256: str
    freshness_model: str
    freshness_weights_sha256: str
    grading_model: str
    grading_weights_sha256: str
    crop_id: str
    grading_standard_id: str
    device_used: str
    timestamp: str
    provenance_type: str = "AI_PREDICTION"
    verification_status: str = "EXPERIMENTAL_PROTOTYPE"


class VisionInferenceResponse(BaseModel):
    status: str = "success"
    pipeline_version: str = "1.0.0"
    provenance: ModelProvenance
    image_metadata: ImageValidationMetadata
    batch_summary: BatchSummary
    specimens: List[SpecimenDetection]
    disclaimers: Dict[str, str]

