"""Quality analysis persistence routes."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response

from backend.app.core.deps import FarmerUser, DbSession, Pagination
from backend.app.schemas.quality import (
    QualityAnalysisCreate,
    QualityAnalysisDetail,
    QualityAnalysisListResponse,
)
from backend.app.services.quality_service import QualityService

router = APIRouter(prefix="/quality", tags=["Quality Analysis"])


@router.post("/analyses", response_model=QualityAnalysisDetail, status_code=status.HTTP_201_CREATED)
async def create_analysis(
    db: DbSession,
    user: FarmerUser,
    payload: str = Form(..., description="JSON-encoded QualityAnalysisCreate"),
    file: Optional[UploadFile] = File(None),
):
    try:
        data = json.loads(payload)
        create = QualityAnalysisCreate(**data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_payload", "message": str(exc)})
    try:
        analysis = QualityService.save_analysis(db=db, user_id=user.id, payload=create, image=file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "save_failed", "message": str(exc)})
    return QualityService.to_detail(analysis, db)


@router.get("/analyses", response_model=QualityAnalysisListResponse)
def list_analyses(
    db: DbSession,
    user: FarmerUser,
    pagination: Pagination,
    crop_id: Optional[str] = None,
):
    total, items = QualityService.list_analyses(
        db=db, user_id=user.id, crop_id=crop_id, page=pagination.page, page_size=pagination.page_size
    )
    return QualityAnalysisListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=[QualityService.to_summary(a) for a in items],
    )


@router.get("/analyses/{analysis_id}", response_model=QualityAnalysisDetail)
def get_analysis(analysis_id: int, db: DbSession, user: FarmerUser):
    analysis = QualityService.get_analysis(db=db, user_id=user.id, analysis_id=analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Analysis not found."})
    return QualityService.to_detail(analysis, db)


@router.get("/analyses/{analysis_id}/report.pdf")
def download_report(analysis_id: int, db: DbSession, user: FarmerUser):
    analysis = QualityService.get_analysis(db=db, user_id=user.id, analysis_id=analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Analysis not found."})
    detail = QualityService.to_detail(analysis, db)

    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Quality Report {detail.analysis_code}")
    styles = getSampleStyleSheet()
    story = []
    story.append(Paragraph("ANVAYA NOVA — Bio-Quality AI Report", styles["Title"]))
    story.append(Paragraph("Experimental AI grading — NOT official AGMARK certification", styles["Italic"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Report ID: {detail.analysis_code}", styles["Normal"]))
    story.append(Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", styles["Normal"]))
    story.append(Paragraph(f"Crop: {detail.crop_id}", styles["Normal"]))
    story.append(Paragraph(f"Analysis date: {detail.created_at}", styles["Normal"]))
    story.append(Paragraph(f"Detected tomatoes: {detail.detected_count}", styles["Normal"]))
    story.append(Paragraph(f"Fresh: {detail.fresh_count}  Rotten: {detail.rotten_count}", styles["Normal"]))
    story.append(Paragraph(f"Grade A: {detail.grade_a_count}  B: {detail.grade_b_count}  C: {detail.grade_c_count}  Reject: {detail.reject_count}", styles["Normal"]))
    story.append(Paragraph(f"Marketable recovery: {detail.marketable_recovery_percentage:.1f}%", styles["Normal"]))
    story.append(Paragraph(f"Model: {detail.model_id or '—'} ({detail.model_version or '—'})", styles["Normal"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Limitations", styles["Heading3"]))
    story.append(Paragraph(
        "Image-based AI computer vision evaluates visible external morphological characteristics only. "
        "It does not establish internal quality, Brix, firmness, chemical/pesticide residues, or "
        "microbial safety. Experimental AI grades are not official AGMARK certification.",
        styles["Normal"],
    ))
    doc.build(story)
    pdf_bytes = buf.getvalue()
    buf.close()
    return Response(content=pdf_bytes, media_type="application/pdf",
                   headers={"Content-Disposition": f'attachment; filename="{detail.analysis_code}.pdf"'})