"""Quality analysis persistence service."""
from __future__ import annotations

import json
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database.domain.agriculture import AIPrediction, QualityAnalysis
from backend.app.database.domain.enums import AnalysisSource, AnalysisStatus, QualityGrade
from backend.app.database.domain.identity import FarmerProfile
from backend.app.schemas.quality import (
    AiPredictionIn,
    QualityAnalysisCreate,
    QualityAnalysisDetail,
    QualityAnalysisSummary,
)


def _analysis_code() -> str:
    return f"QA-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _farmer_profile(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _grade_enum(value: Optional[str]) -> Optional[QualityGrade]:
    if not value:
        return None
    try:
        return QualityGrade(value)
    except ValueError:
        return None


class QualityService:
    @staticmethod
    def save_analysis(
        db: Session,
        user_id: int,
        payload: QualityAnalysisCreate,
        image: Optional[UploadFile] = None,
    ) -> QualityAnalysis:
        farmer = _farmer_profile(db, user_id)
        if farmer is None:
            raise ValueError("Farmer profile not found for this account.")

        vr = payload.vision_result or {}
        bs = vr.get("batch_summary", {}) or {}
        prov = vr.get("provenance", {}) or {}
        specimens = vr.get("specimens", []) or []
        image_meta = vr.get("image_metadata", {}) or {}

        code = _analysis_code()
        image_path = None
        if image is not None and image.filename:
            allowed = {"image/jpeg", "image/png", "image/webp"}
            ctype = (image.content_type or "").lower()
            if ctype not in allowed:
                raise ValueError("Unsupported image type. Use JPEG, PNG, or WebP.")
            # Size check uses the same configured limit as the ASGI upload middleware. The
            # middleware rejects oversized HTTP requests with 413 before this service runs;
            # this check remains defense-in-depth for direct service calls.
            image.file.seek(0, 2)
            size = image.file.tell()
            image.file.seek(0)
            if size > settings.MAX_UPLOAD_BYTES:
                limit_mb = settings.MAX_UPLOAD_BYTES / (1024 * 1024)
                raise ValueError(f"Image exceeds the {limit_mb:g} MB upload limit.")
            media_root = settings.MEDIA_DIR / "quality" / str(farmer.id)
            media_root.mkdir(parents=True, exist_ok=True)
            suffix = Path(image.filename).suffix or ".jpg"
            dest = media_root / f"{code}{suffix}"
            with dest.open("wb") as f:
                shutil.copyfileobj(image.file, f)
            image_path = str(dest.relative_to(settings.BASE_DIR))

        grades = [s.get("grade") for s in specimens]
        batch_grade = None
        if grades:
            # dominant grade
            from collections import Counter
            batch_grade = Counter(grades).most_common(1)[0][0]

        analysis = QualityAnalysis(
            analysis_code=code,
            farmer_id=farmer.id,
            crop_id=payload.crop_id,
            source=AnalysisSource.AI_TOMATO,
            status=AnalysisStatus.COMPLETED,
            image_path=image_path,
            model_name=prov.get("detector_model"),
            model_version=prov.get("verification_status"),
            weights_sha256=prov.get("detector_weights_sha256"),
            detection_count=int(bs.get("total_detected", 0)),
            grade_a_count=int(bs.get("grade_a_count", 0)),
            grade_b_count=int(bs.get("grade_b_count", 0)),
            grade_c_count=int(bs.get("grade_c_count", 0)),
            reject_count=int(bs.get("reject_count", 0)),
            batch_grade=_grade_enum(batch_grade),
            freshness_index=float(bs.get("marketable_recovery_percentage", 0.0)),
            avg_confidence=None,
            inference_ms=None,
            payload_json=json.dumps(vr),
            created_at=datetime.now(timezone.utc),
        )
        db.add(analysis)
        db.flush()

        for idx, spec in enumerate(specimens):
            bbox = spec.get("bbox", []) or []
            x1 = bbox[0] if len(bbox) > 0 else None
            y1 = bbox[1] if len(bbox) > 1 else None
            x2 = bbox[2] if len(bbox) > 2 else None
            y2 = bbox[3] if len(bbox) > 3 else None
            pred = AIPrediction(
                analysis_id=analysis.id,
                item_index=int(spec.get("specimen_id", idx)),
                bbox_x1=x1,
                bbox_y1=y1,
                bbox_x2=x2,
                bbox_y2=y2,
                detector_confidence=float(spec.get("detection_confidence", 0.0)),
                freshness_label=spec.get("freshness"),
                freshness_confidence=float(spec.get("freshness_confidence", 0.0)),
                grade=_grade_enum(spec.get("grade")),
                grade_confidence=float(spec.get("grade_confidence", 0.0)),
                visible_defects=json.dumps([spec.get("defect_type", "none")]),
                recommendation=None,
            )
            db.add(pred)

        db.commit()
        db.refresh(analysis)
        return analysis

    @staticmethod
    def list_analyses(
        db: Session,
        user_id: int,
        crop_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[int, List[QualityAnalysis]]:
        farmer = _farmer_profile(db, user_id)
        if farmer is None:
            return 0, []
        q = db.query(QualityAnalysis).filter(QualityAnalysis.farmer_id == farmer.id)
        if crop_id:
            q = q.filter(QualityAnalysis.crop_id == crop_id)
        total = q.count()
        items = (
            q.order_by(QualityAnalysis.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_analysis(db: Session, user_id: int, analysis_id: int) -> Optional[QualityAnalysis]:
        farmer = _farmer_profile(db, user_id)
        if farmer is None:
            return None
        return (
            db.query(QualityAnalysis)
            .filter(QualityAnalysis.id == analysis_id, QualityAnalysis.farmer_id == farmer.id)
            .first()
        )

    @staticmethod
    def to_summary(a: QualityAnalysis) -> QualityAnalysisSummary:
        vr = {}
        try:
            vr = json.loads(a.payload_json or "{}")
        except Exception:
            vr = {}
        bs = vr.get("batch_summary", {}) or {}
        return QualityAnalysisSummary(
            id=a.id,
            analysis_code=a.analysis_code,
            farmer_id=a.farmer_id,
            crop_id=a.crop_id,
            status=a.status.value if hasattr(a.status, "value") else str(a.status),
            source=a.source.value if hasattr(a.source, "value") else str(a.source),
            detected_count=a.detection_count,
            fresh_count=int(bs.get("fresh_count", 0)),
            rotten_count=int(bs.get("rotten_count", 0)),
            grade_a_count=a.grade_a_count,
            grade_b_count=a.grade_b_count,
            grade_c_count=a.grade_c_count,
            reject_count=a.reject_count,
            marketable_recovery_percentage=float(bs.get("marketable_recovery_percentage", 0.0)),
            model_id=a.model_name,
            model_version=a.model_version,
            created_at=a.created_at,
            image_url=a.image_path,
        )

    @staticmethod
    def to_detail(a: QualityAnalysis, db: Session) -> QualityAnalysisDetail:
        vr = {}
        try:
            vr = json.loads(a.payload_json or "{}")
        except Exception:
            vr = {}
        bs = vr.get("batch_summary", {}) or {}
        preds = db.query(AIPrediction).filter(AIPrediction.analysis_id == a.id).all()
        specimens = []
        for p in preds:
            bbox = []
            if p.bbox_x1 is not None:
                bbox = [p.bbox_x1, p.bbox_y1, p.bbox_x2, p.bbox_y2]
            specimens.append(
                AiPredictionIn(
                    item_index=p.item_index,
                    bbox=bbox,
                    detection_confidence=p.detector_confidence or 0.0,
                    freshness=p.freshness_label or "fresh",
                    freshness_confidence=p.freshness_confidence or 0.0,
                    grade=p.grade.value if hasattr(p.grade, "value") else (p.grade or "C"),
                    grade_confidence=p.grade_confidence or 0.0,
                    grade_distribution={},
                    defect_type=json.loads(p.visible_defects or "[]")[0] if p.visible_defects else "none",
                )
            )
        return QualityAnalysisDetail(
            id=a.id,
            analysis_code=a.analysis_code,
            farmer_id=a.farmer_id,
            crop_id=a.crop_id,
            status=a.status.value if hasattr(a.status, "value") else str(a.status),
            source=a.source.value if hasattr(a.source, "value") else str(a.source),
            detected_count=a.detection_count,
            fresh_count=int(bs.get("fresh_count", 0)),
            rotten_count=int(bs.get("rotten_count", 0)),
            grade_a_count=a.grade_a_count,
            grade_b_count=a.grade_b_count,
            grade_c_count=a.grade_c_count,
            reject_count=a.reject_count,
            marketable_recovery_percentage=float(bs.get("marketable_recovery_percentage", 0.0)),
            model_id=a.model_name,
            model_version=a.model_version,
            created_at=a.created_at,
            image_url=a.image_path,
            grading_standard_id=vr.get("provenance", {}).get("grading_standard_id"),
            warnings=[],
            provenance=vr.get("provenance", {}),
            specimens=specimens,
            disclaimers=vr.get("disclaimers", {}),
            image_metadata=vr.get("image_metadata", {}),
            inference_duration_ms=a.inference_ms,
        )