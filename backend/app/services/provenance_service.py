"""Provenance metadata service and freshness classification (Phase 1)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.database.domain.enums import ProvenanceStatus
from backend.app.database.domain.platform import AuditLog
from backend.app.database.domain.provenance import ProvenanceMetadataRecord
from backend.app.schemas.provenance import ProvenanceMetadataIn

# Freshness thresholds (days) per entity family. Conservative and explicit.
FRESHNESS_DAYS = {
    "market": 7,
    "industry": 90,
    "retail_price": 30,
    "post_harvest": 365,
    "value_addition": 365,
}
DEFAULT_FRESHNESS_DAYS = 30

STATUS_DEFINITIONS = {
    ProvenanceStatus.VERIFIED_OFFICIAL.value: (
        "Verified official",
        "Supported by an official government source with identifiable evidence.",
        True,
    ),
    ProvenanceStatus.VERIFIED_RESEARCH.value: (
        "Verified research",
        "Supported by an identifiable research institution or publication.",
        True,
    ),
    ProvenanceStatus.REAL_TIME.value: (
        "Real-time",
        "Retrieved from a genuinely live source at request time.",
        True,
    ),
    ProvenanceStatus.LATEST_AVAILABLE.value: (
        "Latest available",
        "Most recent observation available from the source; not necessarily current.",
        False,
    ),
    ProvenanceStatus.FARMER_ENTERED.value: (
        "Farmer entered",
        "Supplied by a farmer about their own produce or observations.",
        False,
    ),
    ProvenanceStatus.USER_ENTERED.value: (
        "User entered",
        "Supplied by a user as an assumption or scenario input.",
        False,
    ),
    ProvenanceStatus.EXPERT_VERIFIED.value: (
        "Expert verified",
        "Reviewed by an identified authorised expert.",
        True,
    ),
    ProvenanceStatus.ESTIMATE.value: (
        "Estimate",
        "Calculated from stated inputs and assumptions.",
        False,
    ),
    ProvenanceStatus.DEMONSTRATION.value: (
        "Demonstration",
        "Sample data for demonstration; never genuine commercial activity.",
        False,
    ),
    ProvenanceStatus.PENDING_VERIFICATION.value: (
        "Pending verification",
        "Evidence is insufficient to establish authenticity.",
        False,
    ),
    ProvenanceStatus.STALE.value: (
        "Stale",
        "A real observation that has exceeded the source freshness threshold.",
        False,
    ),
}


def classify_freshness(
    observed_at: Optional[datetime], entity_type: str, now: Optional[datetime] = None
) -> str:
    """Return LATEST_AVAILABLE, STALE or PENDING_VERIFICATION based on observation date."""
    if observed_at is None:
        return ProvenanceStatus.PENDING_VERIFICATION.value
    current = now or datetime.now(timezone.utc)
    if observed_at.tzinfo is None:
        observed = observed_at.replace(tzinfo=timezone.utc)
    else:
        observed = observed_at
    threshold = FRESHNESS_DAYS.get(entity_type.split("_")[0], DEFAULT_FRESHNESS_DAYS)
    if current - observed > timedelta(days=threshold):
        return ProvenanceStatus.STALE.value
    return ProvenanceStatus.LATEST_AVAILABLE.value


class ProvenanceService:
    @staticmethod
    def status_list():
        return [
            {"value": value, "label": label, "description": desc, "requires_evidence": req}
            for value, (label, desc, req) in STATUS_DEFINITIONS.items()
        ]

    @staticmethod
    def get(db: Session, entity_type: str, entity_id: str) -> Optional[ProvenanceMetadataRecord]:
        return (
            db.query(ProvenanceMetadataRecord)
            .filter(
                ProvenanceMetadataRecord.entity_type == entity_type,
                ProvenanceMetadataRecord.entity_id == entity_id,
            )
            .first()
        )

    @staticmethod
    def upsert(
        db: Session, actor, payload: ProvenanceMetadataIn
    ) -> ProvenanceMetadataRecord:
        record = ProvenanceService.get(db, payload.entity_type, payload.entity_id)
        data = payload.model_dump()
        actor_id = getattr(actor, "id", None)
        if record is None:
            record = ProvenanceMetadataRecord(**data, created_by_user_id=actor_id)
            db.add(record)
            action = "provenance.create"
        else:
            for key, value in data.items():
                setattr(record, key, value)
            action = "provenance.update"
        if actor_id is not None:
            db.add(
                AuditLog(
                    user_id=actor_id,
                    actor_role=str(getattr(actor, "role", "")),
                    action=action,
                    entity_type=payload.entity_type,
                    entity_id=payload.entity_id,
                    metadata_json=str({"verification_status": payload.verification_status}),
                )
            )
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def effective_status(record: Optional[ProvenanceMetadataRecord], entity_type: str) -> str:
        if record is None:
            return ProvenanceStatus.PENDING_VERIFICATION.value
        return classify_freshness(record.observed_at, entity_type)
