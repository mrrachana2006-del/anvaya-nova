"""
Agricultural Crops Information Router
"""
from fastapi import APIRouter, HTTPException, status
from backend.app.schemas.crops import CropListResponse, CropDetailResponse
from backend.app.services.crops_service import CropsService

router = APIRouter(prefix="/crops", tags=["Crops"])

@router.get("", response_model=CropListResponse, status_code=status.HTTP_200_OK)
def list_crops():
    """
    Returns registered multi-crop reference information across Cereals, Fruits, and Vegetables.
    """
    crops = CropsService.get_all_crops()
    return CropListResponse(
        total_crops=len(crops),
        crops=crops
    )

@router.get("/{crop_id}", response_model=CropDetailResponse, status_code=status.HTTP_200_OK)
def get_crop_details(crop_id: str):
    """
    Returns complete scientific, morphological, and sensory evaluation specifications for one crop.
    """
    crop = CropsService.get_crop_by_id(crop_id)
    if not crop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crop with identifier '{crop_id}' was not found in the agricultural reference registry. Supported crops: crop_tomato, crop_rice, crop_wheat, crop_maize, crop_apple, crop_banana, crop_mango, crop_potato, crop_onion."
        )
    return crop

