"""Phase 3 crop knowledge service."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from backend.app.config import settings

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "data" / "crop_knowledge"

STATUS_RANK = {
    "PENDING_VERIFICATION": 0,
    "USER_ENTERED": 1,
    "FARMER_ENTERED": 1,
    "ESTIMATE": 1,
    "DEMONSTRATION": 1,
    "LATEST_AVAILABLE": 2,
    "VERIFIED_RESEARCH": 3,
    "VERIFIED_OFFICIAL": 4,
    "EXPERT_VERIFIED": 4,
    "REAL_TIME": 4,
    "STALE": 1,
}

SECTIONS = [
    "crop_information", "harvesting", "quality_assessment", "sorting_grading",
    "post_harvest_handling", "storage", "value_addition",
]


class CropKnowledgeService:
    @staticmethod
    def list_crop_ids() -> list[str]:
        return sorted(p.stem for p in KNOWLEDGE_DIR.glob("crop_*.json"))

    @staticmethod
    def load(crop_id: str) -> Optional[dict]:
        path = KNOWLEDGE_DIR / f"{crop_id}.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def coverage() -> list[dict]:
        out = []
        for cid in CropKnowledgeService.list_crop_ids():
            data = CropKnowledgeService.load(cid)
            if not data:
                continue
            sections = {s: data.get(s, {}).get("verification_status", "PENDING_VERIFICATION") for s in SECTIONS}
            out.append({
                "crop_id": cid,
                "common_name": data.get("common_name"),
                "sections": sections,
                "overall_verification_status": data.get("overall_verification_status", "PENDING_VERIFICATION"),
            })
        return out
