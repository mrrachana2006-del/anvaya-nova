"""
Agricultural Value Addition & Food Processing Pathways Router
"""
from typing import List

from fastapi import APIRouter, HTTPException, status

from backend.app.core.deps import FarmerUser, DbSession
from backend.app.schemas.product_industry_mapping import (
    CropProductIndustryMappingResponse,
    ProductIndustryMapping,
    ProductIndustryMappingIndexResponse,
)
from backend.app.schemas.value_addition import (
    ProcessingCalculationRequest,
    ProcessingCalculationResponse,
    ValueAdditionCropIndexResponse,
    ValueAdditionIndexResponse,
    ValueAdditionPathwayDetailResponse,
)
from backend.app.services.product_industry_mapping_service import ProductIndustryMappingService
from backend.app.services.value_addition_service import ValueAdditionService

router = APIRouter(prefix="/value-addition", tags=["Value Addition & Processing"])


@router.get("/crops", response_model=List[str], status_code=status.HTTP_200_OK)
def list_value_addition_crops():
    """Lists every crop that has a value-addition catalogue entry."""
    return ValueAdditionService.list_supported_crops()


@router.get(
    "/industry-mappings",
    response_model=ProductIndustryMappingIndexResponse,
    status_code=status.HTTP_200_OK,
)
def list_product_industry_mappings():
    """Returns all 49 crop-specific product-to-industry mappings (qualitative, pending verification)."""
    return ProductIndustryMappingService.get_index()


@router.get(
    "/industry-mappings/{product_id}",
    response_model=ProductIndustryMapping,
    status_code=status.HTTP_200_OK,
)
def get_product_industry_mapping(product_id: str):
    """Returns the industry-category mapping for one value-added product."""
    mapping = ProductIndustryMappingService.get_mapping_for_product(product_id)
    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No product-to-industry mapping available for product '{product_id}'.",
        )
    return mapping


@router.get(
    "/{crop_id}/industry-mappings",
    response_model=CropProductIndustryMappingResponse,
    status_code=status.HTTP_200_OK,
)
def get_crop_product_industry_mappings(crop_id: str):
    """Returns product-to-industry mappings for one crop."""
    mappings = ProductIndustryMappingService.get_crop_index(crop_id)
    if not mappings:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No product-to-industry mappings available for crop '{crop_id}'.",
        )
    return mappings


@router.get("/{crop_id}/index", response_model=ValueAdditionCropIndexResponse, status_code=status.HTTP_200_OK)
def get_value_addition_crop_index(crop_id: str):
    """Returns the crop-wise value-addition product catalogue (all 11 crops)."""
    index = ValueAdditionService.get_crop_index(crop_id)
    if not index:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No value-addition catalogue available for crop '{crop_id}'.",
        )
    return index


@router.get("/{crop_id}", response_model=ValueAdditionIndexResponse, status_code=status.HTTP_200_OK)
def get_value_addition_index(crop_id: str):
    """
    Returns the master index of supported value-addition pathways for a crop,
    including governing frameworks (FSSAI, CSIR-CFTRI) and statutory minimum TSS standards.
    (Tomato only; retained for backward compatibility.)
    """
    index = ValueAdditionService.get_index_for_crop(crop_id)
    if not index:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Value-addition pathways for crop '{crop_id}' are not yet codified in the reference registry. "
                "Currently supported with verified FSSAI standards: crop_tomato."
            ),
        )
    return index


@router.get("/{crop_id}/all", response_model=List[ValueAdditionPathwayDetailResponse], status_code=status.HTTP_200_OK)
def get_all_value_addition_pathways(crop_id: str):
    """
    Returns full technical processing parameters, break methods, thermal treatments,
    and suitability criteria for all supported pathways of a crop.
    """
    pathways = ValueAdditionService.get_all_pathway_details(crop_id)
    if not pathways:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No value-addition pathways available for crop '{crop_id}'.",
        )
    return pathways


@router.get("/{crop_id}/{pathway_id}", response_model=ValueAdditionPathwayDetailResponse, status_code=status.HTTP_200_OK)
def get_pathway_detail(crop_id: str, pathway_id: str):
    """
    Returns comprehensive technical specifications for a single processing pathway
    (e.g., Puree, Paste, Ketchup, Dried Products).
    """
    detail = ValueAdditionService.get_pathway_detail(crop_id, pathway_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Pathway '{pathway_id}' not found for crop '{crop_id}'. Supported pathways for tomato: "
                "va_tomato_puree_01 (puree), va_tomato_paste_02 (paste), va_tomato_ketchup_03 (ketchup), va_tomato_dried_04 (dried)."
            ),
        )
    return detail


@router.post("/calculate", response_model=ProcessingCalculationResponse, status_code=status.HTTP_200_OK)
def calculate_processing(payload: ProcessingCalculationRequest, user: FarmerUser):
    """Interactive processing calculator. All results are ESTIMATE."""
    try:
        return ValueAdditionService.calculate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
