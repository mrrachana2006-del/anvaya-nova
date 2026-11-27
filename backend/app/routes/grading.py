"""
Grading Standards & Quality Classes Router
"""
from fastapi import APIRouter, HTTPException, status
from backend.app.schemas.grading import GradingResponse
from backend.app.services.grading_service import GradingService

router = APIRouter(prefix="/grading", tags=["Grading Standards"])

@router.get("/{crop_id}", response_model=GradingResponse, status_code=status.HTTP_200_OK)
def get_grading_standards(crop_id: str):
    """
    Returns available grading reference standards (Statutory AGMARK, Research Baselines, and Experimental Heuristics)
    with source attribution and verification status for the requested crop.
    """
    grading = GradingService.get_grading_for_crop(crop_id)
    if grading is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crop '{crop_id}' was not found in the agricultural reference database."
        )
    return grading

