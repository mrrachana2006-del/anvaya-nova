"""
Post-Harvest Handling & Cold Chain Storage Router
"""
from fastapi import APIRouter, HTTPException, status

from backend.app.core.deps import FarmerUser, DbSession, Pagination
from backend.app.schemas.post_harvest import (
    ChillingInjuryDetailResponse,
    CropStorageIndexResponse,
    FarmerActionPlanRequest,
    FarmerActionPlanResponse,
    PostHarvestProtocolResponse,
    StorageDecisionRequest,
    StorageDecisionResponse,
    StorageInspectionCreate,
    StorageInspectionOut,
    StorageRecordCreate,
    StorageRecordListResponse,
    StorageRecordOut,
)
from backend.app.services.post_harvest_service import PostHarvestService

router = APIRouter(prefix="/post-harvest", tags=["Post-Harvest & Storage"])


@router.get("/crops", response_model=list[str], status_code=status.HTTP_200_OK)
def list_post_harvest_crops():
    return PostHarvestService.list_supported_crops()


@router.get(
    "/storage-records",
    response_model=StorageRecordListResponse,
    status_code=status.HTTP_200_OK,
)
def list_storage_records(db: DbSession, user: FarmerUser, pagination: Pagination):
    total, items = PostHarvestService.list_storage_records(
        db, user.id, pagination.page, pagination.page_size
    )
    return StorageRecordListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=items,
    )


@router.post("/storage-records", response_model=StorageRecordOut, status_code=status.HTTP_201_CREATED)
def create_storage_record(payload: StorageRecordCreate, db: DbSession, user: FarmerUser):
    try:
        record = PostHarvestService.create_storage_record(db, user.id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return record


@router.get("/storage-records/{record_id}", response_model=StorageRecordOut, status_code=status.HTTP_200_OK)
def get_storage_record(record_id: int, db: DbSession, user: FarmerUser):
    record = PostHarvestService.get_storage_record(db, user.id, record_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage record not found.")
    return record


@router.post("/storage-records/{record_id}/inspections", response_model=StorageInspectionOut, status_code=status.HTTP_201_CREATED)
def add_inspection(record_id: int, payload: StorageInspectionCreate, db: DbSession, user: FarmerUser):
    try:
        insp = PostHarvestService.add_inspection(db, user.id, record_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return insp


@router.get("/{crop_id}/storage-index", response_model=CropStorageIndexResponse, status_code=status.HTTP_200_OK)
def get_crop_storage_index(crop_id: str):
    index = PostHarvestService.get_crop_storage_index(crop_id)
    if not index:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No post-harvest guidance for crop '{crop_id}'.")
    return index


@router.post("/storage-decision", response_model=StorageDecisionResponse, status_code=status.HTTP_200_OK)
def calculate_storage_decision(payload: StorageDecisionRequest, user: FarmerUser):
    try:
        return PostHarvestService.calculate_storage_decision(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/{crop_id}", response_model=PostHarvestProtocolResponse, status_code=status.HTTP_200_OK)
def get_post_harvest_protocol(crop_id: str):
    protocol = PostHarvestService.get_protocol_for_crop(crop_id)
    if not protocol:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Post-harvest storage protocol for crop '{crop_id}' is not yet codified in the verified "
                "scientific reference registry. Currently supported with verified ICAR-IIHR protocols: crop_tomato."
            ),
        )
    return protocol


@router.get("/{crop_id}/chilling-injury", response_model=ChillingInjuryDetailResponse, status_code=status.HTTP_200_OK)
def get_chilling_injury_details(crop_id: str):
    details = PostHarvestService.get_chilling_injury_details(crop_id)
    if not details:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chilling injury specifications not available for crop '{crop_id}'.",
        )
    return details


@router.post("/action-plan", response_model=FarmerActionPlanResponse, status_code=status.HTTP_200_OK)
def generate_farmer_action_plan(request: FarmerActionPlanRequest):
    return PostHarvestService.generate_farmer_action_plan(request)
