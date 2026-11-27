"""
Reference-data seeders.

All seeders are **idempotent and additive**: they only INSERT rows that do not exist yet and only
fill columns that are still empty. No seeder ever deletes or overwrites a user-created record.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database.domain.platform import SystemSetting
from backend.app.database.models import (
    CropModel,
    DataSourceMetadataModel,
    GradingStandardModel,
)

logger = logging.getLogger("anvaya_nova_seed")

PLATFORM_CATEGORY_BY_GROUP = {
    "Cereals": "Cereals",
    "Fruits": "Fruits",
    "Vegetables": "Vegetables",
}

# Grading standard that the platform applies to each crop when no crop-specific official standard
# has been codified. Deliberately points at the *experimental* standard so nothing is mislabelled.
DEFAULT_STANDARD_BY_CROP = {
    "crop_tomato": "agmark_tomato_2008",
}


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read reference file %s: %s", path, exc)
        return None


def sync_crop_catalogue(db: Session) -> int:
    """Insert missing crops and backfill the additive platform columns. Returns rows touched."""
    registry_path = settings.DATA_DIR / "reference" / "crops" / "crops_registry.json"
    registry = _read_json(registry_path) or {}
    entries = registry.get("crops", [])

    # Registry entries are authoritative; also pick up any crop_*.json not yet listed.
    registry_ids = {entry["crop_id"] for entry in entries}
    crops_dir = settings.DATA_DIR / "reference" / "crops"
    if crops_dir.exists():
        for path in sorted(crops_dir.glob("crop_*.json")):
            data = _read_json(path)
            if not data or not data.get("crop_id"):
                continue
            if data["crop_id"] in registry_ids:
                continue
            category = data.get("crop_category", {})
            entries.append(
                {
                    "crop_id": data["crop_id"],
                    "common_name": data.get("common_name"),
                    "scientific_name": data.get("scientific_name"),
                    "botanical_classification": category.get("botanical_classification", ""),
                    "commercial_classification": category.get("commercial_classification", ""),
                    "agronomic_group": category.get("agronomic_group", ""),
                    "platform_category": PLATFORM_CATEGORY_BY_GROUP.get(
                        category.get("agronomic_group", ""), None
                    ),
                    "ai_model_available": False,
                    "reference_file": path.name,
                }
            )

    touched = 0
    for entry in entries:
        crop_id = entry.get("crop_id")
        if not crop_id:
            continue
        detail = _read_json(crops_dir / entry.get("reference_file", "")) if entry.get("reference_file") else None
        category_block = (detail or {}).get("crop_category", {})

        row = db.query(CropModel).filter(CropModel.crop_id == crop_id).first()
        if row is None:
            row = CropModel(
                crop_id=crop_id,
                common_name=entry.get("common_name") or (detail or {}).get("common_name", crop_id),
                scientific_name=entry.get("scientific_name") or (detail or {}).get("scientific_name", ""),
                botanical_classification=entry.get("botanical_classification")
                or category_block.get("botanical_classification", ""),
                commercial_classification=entry.get("commercial_classification")
                or category_block.get("commercial_classification", ""),
                agronomic_group=entry.get("agronomic_group") or category_block.get("agronomic_group", ""),
                family=category_block.get("family"),
                source_name=(detail or {}).get("source_name") or registry.get("source_name", ""),
                source_url=(detail or {}).get("source_url") or registry.get("source_url", ""),
                provenance_type=(detail or {}).get("provenance_type", "REAL_DATA"),
                verification_status=(detail or {}).get("verification_status", "PENDING_VERIFICATION"),
            )
            db.add(row)
            touched += 1
        # Backfill only when empty (never overwrite an administrator's edit)
        if hasattr(row, "category") and not getattr(row, "category", None):
            row.category = entry.get("platform_category") or PLATFORM_CATEGORY_BY_GROUP.get(
                row.agronomic_group or "", None
            )
        if hasattr(row, "default_grading_standard_id") and not getattr(row, "default_grading_standard_id", None):
            row.default_grading_standard_id = DEFAULT_STANDARD_BY_CROP.get(crop_id)
        if hasattr(row, "ai_supported") and getattr(row, "ai_supported", None) is None:
            row.ai_supported = bool(entry.get("ai_model_available", False))
        if hasattr(row, "description") and not getattr(row, "description", None) and detail:
            row.description = detail.get("platform_notes") or None

    db.commit()
    logger.info("Crop catalogue synced (%d new rows, %d entries)", touched, len(entries))
    return touched


def seed_grading_standards(db: Session) -> int:
    if db.query(GradingStandardModel).count() > 0:
        return 0
    grading_dir = settings.DATA_DIR / "reference" / "grading"
    created = 0
    for filename in (
        "official_agmark_standards.json",
        "research_reference_standards.json",
        "project_experimental_thresholds.json",
    ):
        data = _read_json(grading_dir / filename)
        if not data:
            continue
        db.add(
            GradingStandardModel(
                standard_id=data["standard_id"],
                crop_id=data["crop_id"],
                standard_type=data["standard_type"],
                governing_body=data["governing_body"],
                standard_name=data["standard_name"],
                gazette_or_protocol_reference=data.get("gazette_or_protocol_reference"),
                legal_applicability=data.get("legal_applicability"),
                source_name=data["source_name"],
                source_url=data["source_url"],
                provenance_type=data["provenance_type"],
                verification_status=data["verification_status"],
            )
        )
        created += 1
    db.commit()
    return created


def seed_market_sources(db: Session) -> int:
    if db.query(DataSourceMetadataModel).count() > 0:
        return 0
    data = _read_json(settings.DATA_DIR / "market" / "source_metadata.json")
    if not data:
        return 0
    agency = data.get("agency", {})
    db.add(
        DataSourceMetadataModel(
            resource_id=data["resource_id"],
            title=data["title"],
            ministry=agency.get("ministry"),
            department=agency.get("department"),
            api_endpoint=data["api_endpoint"],
            license=data["license"],
            verification_status=data["verification_status"],
            provenance_type=data["provenance_type"],
            frequency_of_update=data.get("frequency_of_update"),
        )
    )
    db.commit()
    return 1


DEFAULT_SETTINGS = {
    "platform.display_name": "ANVAYA NOVA",
    "platform.data_policy": (
        "Market prices are only stored from Agmarknet/OGD ingestion or an administrator CSV import "
        "of the same public dataset. Demonstration rows are permanently watermarked."
    ),
    "platform.ai_scope": "Trained tomato detector and graders only. Other crops return MODEL_UNAVAILABLE.",
    "notifications.demo_seeded": "false",
}


def seed_system_settings(db: Session) -> int:
    created = 0
    for key, value in DEFAULT_SETTINGS.items():
        if db.query(SystemSetting).filter(SystemSetting.key == key).first() is None:
            db.add(
                SystemSetting(
                    key=key,
                    value=value,
                    description="Seeded platform default. Editable by an administrator.",
                )
            )
            created += 1
    db.commit()
    return created


def seed_reference_data(db: Session) -> dict[str, int]:
    """Run every reference seeder in dependency order."""
    return {
        "crops_new": sync_crop_catalogue(db),
        "grading_standards_new": seed_grading_standards(db),
        "market_sources_new": seed_market_sources(db),
        "settings_new": seed_system_settings(db),
    }
