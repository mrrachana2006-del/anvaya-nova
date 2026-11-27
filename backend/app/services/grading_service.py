"""
Grading Standards Service
"""
import json
from pathlib import Path
from typing import Optional
from backend.app.config import settings
from backend.app.schemas.grading import GradingStandardSummary, GradingResponse

class GradingService:
    @staticmethod
    def get_grading_for_crop(crop_id: str) -> Optional[GradingResponse]:
        """Retrieves all grading standards available for a given crop ID."""
        # Normalize crop_id
        target_crop = crop_id if crop_id.startswith("crop_") else f"crop_{crop_id}"
        
        # Verify the crop exists
        crops_dir = settings.DATA_DIR / "reference" / "crops"
        if not (crops_dir / f"{target_crop}.json").exists():
            return None
            
        grading_dir = settings.DATA_DIR / "reference" / "grading"
        standards: list[GradingStandardSummary] = []
        
        if grading_dir.exists():
            for f in [
                grading_dir / "official_agmark_standards.json",
                grading_dir / "research_reference_standards.json",
                grading_dir / "project_experimental_thresholds.json"
            ]:
                if f.exists():
                    with open(f, "r", encoding="utf-8") as handle:
                        data = json.load(handle)
                        # Filter to the requested crop
                        if data.get("crop_id") == target_crop:
                            standards.append(
                                GradingStandardSummary(
                                    standard_id=data["standard_id"],
                                    crop_id=data["crop_id"],
                                    standard_type=data["standard_type"],
                                    governing_body=data["governing_body"],
                                    standard_name=data["standard_name"],
                                    gazette_or_protocol_reference=data.get("gazette_or_protocol_reference"),
                                    legal_applicability=data.get("legal_applicability"),
                                    quality_classes=data.get("quality_classes", []),
                                    size_grading=data.get("size_grading"),
                                    disclaimer=data.get("disclaimer"),
                                    source_name=data["source_name"],
                                    source_url=data["source_url"],
                                    provenance_type=data["provenance_type"],
                                    verification_status=data["verification_status"]
                                )
                            )
        
        return GradingResponse(
            crop_id=target_crop,
            total_standards=len(standards),
            standards=standards
        )

