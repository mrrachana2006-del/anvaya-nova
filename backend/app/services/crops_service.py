"""
Crop Information Service
"""
import json
from pathlib import Path
from typing import Optional
from backend.app.config import settings
from backend.app.schemas.crops import CropSummary, CropCategory, CropDetailResponse

class CropsService:
    @staticmethod
    def get_all_crops() -> list[CropSummary]:
        """Reads all registered crops from the reference directory."""
        crops_dir = settings.DATA_DIR / "reference" / "crops"
        crops: list[CropSummary] = []
        
        if not crops_dir.exists():
            return crops
            
        for f in sorted(crops_dir.glob("crop_*.json")):
            with open(f, "r", encoding="utf-8") as handle:
                data = json.load(handle)
                cat = data.get("crop_category", {})
                crops.append(
                    CropSummary(
                        crop_id=data["crop_id"],
                        common_name=data["common_name"],
                        scientific_name=data["scientific_name"],
                        category=CropCategory(
                            botanical_classification=cat.get("botanical_classification", ""),
                            commercial_classification=cat.get("commercial_classification", ""),
                            agronomic_group=cat.get("agronomic_group", ""),
                            family=cat.get("family")
                        ),
                        provenance_type=data["provenance_type"],
                        verification_status=data["verification_status"]
                    )
                )
        return crops

    @staticmethod
    def get_crop_by_id(crop_id: str) -> Optional[CropDetailResponse]:
        """Fetches detailed reference specifications for a specific crop ID."""
        crops_dir = settings.DATA_DIR / "reference" / "crops"
        crop_file = crops_dir / f"{crop_id}.json"
        
        # Also try prepending crop_ if omitted
        if not crop_file.exists() and not crop_id.startswith("crop_"):
            crop_file = crops_dir / f"crop_{crop_id}.json"
            
        if not crop_file.exists():
            return None
            
        with open(crop_file, "r", encoding="utf-8") as handle:
            data = json.load(handle)
            cat = data.get("crop_category", {})
            return CropDetailResponse(
                crop_id=data["crop_id"],
                common_name=data["common_name"],
                scientific_name=data["scientific_name"],
                crop_category=CropCategory(
                    botanical_classification=cat.get("botanical_classification", ""),
                    commercial_classification=cat.get("commercial_classification", ""),
                    agronomic_group=cat.get("agronomic_group", ""),
                    family=cat.get("family")
                ),
                available_quality_attributes=data.get("available_quality_attributes", {}),
                supported_assessment_methods=data.get("supported_assessment_methods", []),
                source_name=data["source_name"],
                source_url=data["source_url"],
                collected_at=data["collected_at"],
                published_at=data.get("published_at"),
                provenance_type=data["provenance_type"],
                verification_status=data["verification_status"],
                unit=data.get("unit")
            )

