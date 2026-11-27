"""
Computer Vision Agricultural Quality & Grading Inference Router
"""
import logging
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from backend.app.schemas.vision import VisionInferenceResponse
from backend.app.services.vision_service import get_vision_pipeline

logger = logging.getLogger("anvaya_nova_vision")

router = APIRouter(prefix="/vision", tags=["Computer Vision AI"])


@router.post(
    "/inference",
    response_model=VisionInferenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Run Computer Vision Quality and Grading Inference",
    description=(
        "Executes YOLO11n object detection, individual tomato cropping, "
        "EfficientNet-B0 freshness verification, and AGMARK commercial grading."
    ),
)
def run_vision_inference(
    file: UploadFile = File(..., description="Uploaded tomato image (JPEG, PNG, or WebP)"),
    crop_id: str = Form(default="crop_tomato", description="Registered crop identifier"),
    grading_standard_id: str = Form(
        default="agmark_tomato_2008", description="Governing statutory grading standard"
    ),
    confidence_threshold: float = Form(
        default=0.40, ge=0.05, le=0.95, description="Minimum detection confidence threshold"
    ),
):
    """
    Analyzes an uploaded harvest basket image and returns individual specimen
    bounding boxes, freshness classifications, commercial grades, and batch statistics.
    """
    # Verify file presence
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No image file was uploaded with the request.",
        )

    try:
        content = file.file.read()
    except Exception as err:
        logger.error(f"Failed to read uploaded file stream: {err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read uploaded file content: {err}",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes). Please upload a valid JPEG, PNG, or WebP image.",
        )

    # Resolve Form default values if route is invoked directly in test suites
    actual_crop_id = str(getattr(crop_id, "default", crop_id))
    actual_grading_id = str(getattr(grading_standard_id, "default", grading_standard_id))
    try:
        actual_conf = float(getattr(confidence_threshold, "default", confidence_threshold))
    except (TypeError, ValueError):
        actual_conf = 0.40

    # Execute inference pipeline
    try:
        pipeline = get_vision_pipeline()
        result = pipeline.analyze_image(
            image_bytes=content,
            crop_id=actual_crop_id,
            grading_standard_id=actual_grading_id,
            confidence_threshold=actual_conf,
        )
        return result
    except FileNotFoundError as fnf_err:
        logger.error(f"Model weight file missing: {fnf_err}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Vision model weights are not initialized or missing on the server: {fnf_err}",
        )
    except ValueError as val_err:
        logger.warning(f"Image validation rejected: {val_err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error(f"Inference pipeline execution error: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Computer vision inference error: {exc}",
        )
