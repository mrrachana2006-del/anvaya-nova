"""
Automated Test Suite for ANVAYA NOVA Computer Vision AI Pipeline
Tests image decoding, optical property validation, lazy model loading,
detection, freshness classification, AGMARK commercial grading,
batch summary statistics, and endpoint error handling.
"""
import io
import sys
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # type: ignore
from fastapi import HTTPException, UploadFile  # type: ignore

from backend.app.database.domain.enums import UserRole  # type: ignore
from backend.app.services.vision_service import (
    VisionImageValidator,
    get_vision_pipeline,
    MAX_IMAGE_BYTES,
)
from backend.app.routes.vision import run_vision_inference
from backend.app.schemas.vision import VisionInferenceResponse

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SAMPLE_TOMATO_PATH = FIXTURES_DIR / "sample_tomato.jpg"
MULTI_TOMATO_PATH = FIXTURES_DIR / "multi_tomato.png"

# Direct invocation (outside FastAPI) still needs an authenticated farmer principal.
FARMER_USER = SimpleNamespace(role=UserRole.FARMER, is_active=True)


def create_synthetic_image(width: int = 300, height: int = 300, color: tuple = (240, 240, 240)) -> bytes:
    """Generates an in-memory JPEG image with the specified dimensions and fill color."""
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=color)
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


# ============================================================================
# UNIT TESTS: Optical & Image Validation
# ============================================================================

def test_validator_valid_image():
    """Confirms validator accepts valid 300x300 image and extracts optical properties."""
    img_bytes = create_synthetic_image(300, 300)
    pil_img, meta = VisionImageValidator.validate_and_decode(img_bytes)
    assert pil_img.size == (300, 300)
    assert pil_img.mode == "RGB"
    assert meta["original_width"] == 300
    assert meta["original_height"] == 300
    assert meta["format"] == "JPEG"
    assert meta["brightness_mean"] > 0
    assert meta["sharpness_score"] >= 0


def test_validator_rejects_empty():
    """Confirms validator rejects 0-byte payload."""
    with pytest.raises(ValueError, match="0 bytes"):
        VisionImageValidator.validate_and_decode(b"")


def test_validator_rejects_corrupted():
    """Confirms validator rejects malformed non-image bytes."""
    with pytest.raises(ValueError, match="not a valid or readable image"):
        VisionImageValidator.validate_and_decode(b"CORRUPTED_NON_IMAGE_HEADER_BYTES")


def test_validator_rejects_undersized():
    """Confirms validator enforces minimum resolution of 224x224."""
    tiny_bytes = create_synthetic_image(100, 100)
    with pytest.raises(ValueError, match="too low for optical inspection"):
        VisionImageValidator.validate_and_decode(tiny_bytes)


def test_validator_rejects_oversized():
    """Confirms validator rejects payloads exceeding the configured upload limit."""
    limit_mb = MAX_IMAGE_BYTES // (1024 * 1024)
    oversized_dummy = b"0" * (MAX_IMAGE_BYTES + 10)
    with pytest.raises(ValueError, match=rf"exceeds maximum allowed limit of {limit_mb} MB"):
        VisionImageValidator.validate_and_decode(oversized_dummy)


# ============================================================================
# UNIT TESTS: Pipeline Singleton & Model Checkpoints
# ============================================================================

def test_pipeline_singleton_identity():
    """Verifies thread-safe singleton reuses the same pipeline instance."""
    p1 = get_vision_pipeline()
    p2 = get_vision_pipeline()
    assert p1 is p2
    assert p1.detector is not None
    assert p1.quality_classifier is not None
    assert p1.grading_classifier is not None


def test_pipeline_model_hashes():
    """Verifies that model SHA-256 hashes are computed and non-empty."""
    pipeline = get_vision_pipeline()
    assert len(pipeline.hashes["detector_sha256"]) == 64
    assert len(pipeline.hashes["quality_sha256"]) == 64
    assert len(pipeline.hashes["grading_sha256"]) == 64


# ============================================================================
# ROUTE ENDPOINT TESTS: POST /api/v1/vision/inference
# ============================================================================

def test_inference_endpoint_empty_file():
    """Verifies that empty file upload raises 400 Bad Request."""
    empty_upload = UploadFile(file=io.BytesIO(b""), filename="empty.jpg")
    with pytest.raises(HTTPException) as exc_info:
        run_vision_inference(user=FARMER_USER, file=empty_upload)
    assert exc_info.value.status_code == 400
    assert "empty" in exc_info.value.detail.lower()


def test_inference_endpoint_corrupted_file():
    """Verifies that corrupted file upload raises 400 Bad Request."""
    corrupted_upload = UploadFile(file=io.BytesIO(b"MALFORMED_BYTES"), filename="corrupt.jpg")
    with pytest.raises(HTTPException) as exc_info:
        run_vision_inference(user=FARMER_USER, file=corrupted_upload)
    assert exc_info.value.status_code == 400
    assert "not a valid or readable image" in exc_info.value.detail.lower()


def test_inference_endpoint_undersized_file():
    """Verifies that undersized image (<224x224) raises 400 Bad Request."""
    tiny_bytes = create_synthetic_image(120, 120)
    tiny_upload = UploadFile(file=io.BytesIO(tiny_bytes), filename="tiny.jpg")
    with pytest.raises(HTTPException) as exc_info:
        run_vision_inference(user=FARMER_USER, file=tiny_upload)
    assert exc_info.value.status_code == 400
    assert "too low" in exc_info.value.detail.lower()


def test_inference_endpoint_no_detections():
    """
    Verifies that an image without tomatoes returns 200 OK with total_detected=0,
    empty specimen list, 0.0 marketable recovery, and non-claim disclaimers.
    """
    blank_bytes = create_synthetic_image(400, 400, color=(128, 128, 128))
    blank_upload = UploadFile(file=io.BytesIO(blank_bytes), filename="blank.jpg")
    
    result = run_vision_inference(
        user=FARMER_USER,
        file=blank_upload,
        confidence_threshold=0.50,
    )
    assert result["status"] == "success"
    assert result["batch_summary"]["total_detected"] == 0
    assert result["batch_summary"]["marketable_recovery_percentage"] == 0.0
    assert len(result["specimens"]) == 0

    # Validate against Pydantic schema
    validated = VisionInferenceResponse(**result)
    assert validated.batch_summary.total_detected == 0
    assert len(validated.specimens) == 0
    assert validated.provenance.provenance_type == "AI_PREDICTION"


def test_inference_endpoint_real_tomato():
    """
    Verifies full end-to-end inference on a genuine tomato photograph.
    Validates YOLO11n detections, individual crops, EfficientNet-B0 freshness,
    AGMARK commercial grading, and batch synthesis.
    """
    if not SAMPLE_TOMATO_PATH.exists():
        pytest.skip(f"Test fixture not found: {SAMPLE_TOMATO_PATH}")

    with open(SAMPLE_TOMATO_PATH, "rb") as f:
        img_bytes = f.read()

    sample_upload = UploadFile(file=io.BytesIO(img_bytes), filename="sample_tomato.jpg")
    result = run_vision_inference(
        user=FARMER_USER,
        file=sample_upload,
        crop_id="crop_tomato",
        grading_standard_id="agmark_tomato_2008",
        confidence_threshold=0.40,
    )

    # Validate dictionary structure
    assert result["status"] == "success"
    assert result["provenance"]["detector_model"] == "YOLO11n-SingleClass"
    assert result["provenance"]["freshness_model"] == "EfficientNet-B0-Binary"
    assert result["provenance"]["grading_model"] == "EfficientNet-B0-AGMARK"

    # Validate Pydantic schema
    validated = VisionInferenceResponse(**result)
    assert validated.batch_summary.total_detected >= 1
    assert len(validated.specimens) == validated.batch_summary.total_detected
    assert validated.image_metadata.original_width > 0
    assert validated.image_metadata.original_height > 0

    # Inspect specimen predictions
    first_specimen = validated.specimens[0]
    assert first_specimen.specimen_id == 1
    assert len(first_specimen.bbox) == 4
    assert first_specimen.detection_confidence >= 0.40
    assert first_specimen.freshness in ["fresh", "rotten"]
    assert first_specimen.freshness_confidence > 0.0
    assert first_specimen.grade in ["A", "B", "C", "Reject"]
    assert first_specimen.grade_confidence > 0.0
    assert "A" in first_specimen.grade_distribution
    assert "B" in first_specimen.grade_distribution
    assert "C" in first_specimen.grade_distribution

    # Verify truth-in-agriculture physical limitation disclaimers
    assert "Brix" in validated.disclaimers["physical_limitations"]
    assert "firmness" in validated.disclaimers["physical_limitations"]
    assert "uncalibrated" in validated.disclaimers["confidence_notice"]
    assert "statutory_notice" in validated.disclaimers
    assert "experimental classification" in validated.disclaimers["statutory_notice"].lower()


def test_inference_endpoint_multi_tomato():
    """
    Verifies inference on a test image containing multiple adjacent tomatoes.
    Confirms multiple distinct specimens are detected without over-suppression.
    """
    if not MULTI_TOMATO_PATH.exists():
        pytest.skip(f"Multi-tomato fixture not found: {MULTI_TOMATO_PATH}")

    with open(MULTI_TOMATO_PATH, "rb") as f:
        img_bytes = f.read()

    multi_upload = UploadFile(file=io.BytesIO(img_bytes), filename="multi_tomato.png")
    result = run_vision_inference(
        user=FARMER_USER,
        file=multi_upload,
        confidence_threshold=0.25,
    )

    validated = VisionInferenceResponse(**result)
    # The fixture has multiple tomatoes; crops with edge >= 20px are classified
    assert validated.batch_summary.total_detected >= 2
    assert len(validated.specimens) == validated.batch_summary.total_detected

    # Ensure specimens have unique IDs
    specimen_ids = [s.specimen_id for s in validated.specimens]
    assert len(specimen_ids) == len(set(specimen_ids))

