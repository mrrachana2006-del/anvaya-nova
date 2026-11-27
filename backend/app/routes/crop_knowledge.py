"""Phase 3 crop knowledge routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from backend.app.schemas.crop_knowledge import CropKnowledgeOut, CropKnowledgeCoverageOut
from backend.app.services.crop_knowledge_service import CropKnowledgeService

router = APIRouter(prefix="/crops", tags=["Crop Knowledge"])


@router.get("/knowledge/coverage", response_model=list[CropKnowledgeCoverageOut], status_code=status.HTTP_200_OK)
def knowledge_coverage():
    return CropKnowledgeService.coverage()


@router.get("/knowledge/{crop_id}", response_model=CropKnowledgeOut, status_code=status.HTTP_200_OK)
def crop_knowledge(crop_id: str):
    data = CropKnowledgeService.load(crop_id)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No knowledge record for crop '{crop_id}'.")
    return data
