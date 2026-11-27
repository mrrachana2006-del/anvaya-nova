"""Phase 1 provenance API routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from backend.app.core.deps import AdminUser, DbSession, FarmerUser
from backend.app.schemas.provenance import (
    ProvenanceMetadataIn,
    ProvenanceMetadataOut,
    ProvenanceStatusListOut,
)
from backend.app.services.provenance_service import ProvenanceService

router = APIRouter(prefix="/provenance", tags=["Provenance"])


@router.get("/statuses", response_model=ProvenanceStatusListOut, status_code=status.HTTP_200_OK)
def list_statuses():
    return {
        "statuses": ProvenanceService.status_list(),
        "note": (
            "Statuses are not interchangeable. REAL_TIME requires genuine live retrieval; "
            "VERIFIED_OFFICIAL requires official evidence; STALE depends on source freshness policy."
        ),
    }


@router.post(
    "/metadata", response_model=ProvenanceMetadataOut, status_code=status.HTTP_200_OK
)
def upsert_metadata(payload: ProvenanceMetadataIn, db: DbSession, user: AdminUser):
    return ProvenanceService.upsert(db, user, payload)


@router.get(
    "/metadata/{entity_type}/{entity_id}",
    response_model=ProvenanceMetadataOut,
    status_code=status.HTTP_200_OK,
)
def get_metadata(entity_type: str, entity_id: str, db: DbSession, user: FarmerUser):
    record = ProvenanceService.get(db, entity_type, entity_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No provenance metadata for this record.",
        )
    return record
