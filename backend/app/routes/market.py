"""Market routes."""
from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.core.deps import AdminUser, ApprovedBuyerUser, DbSession, FarmerUser, Pagination
from backend.app.schemas.market import (
    GradeWisePriceEstimate,
    IngestionRequest,
    IngestionRunOut,
    MarketAlertCreate,
    MarketAlertListResponse,
    MarketAlertOut,
    MarketComparisonOut,
    CropMarketPriceSummary,
    MarketKpiSummary,
    MarketPricesResponse,
    MarketStatusResponse,
    MarketTrendResponse,
)
from backend.app.services.market_service import MarketService

router = APIRouter(prefix="/market", tags=["Market Analysis"])


@router.get("/status", response_model=MarketStatusResponse)
def get_market_status(db: DbSession):
    return MarketService.get_market_status(db)


@router.get("/prices", response_model=MarketPricesResponse)
def get_market_prices(
    db: DbSession,
    commodity: str = "Tomato",
    state: Optional[str] = None,
    district: Optional[str] = None,
    market: Optional[str] = None,
    page: Annotated[int, Query(ge=1, description="1-based page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=1000, description="Rows per page (max 1000)")] = 1000,
):
    return MarketService.get_market_prices(
        db,
        commodity=commodity,
        state=state,
        district=district,
        market=market,
        offset=(page - 1) * page_size,
        limit=page_size,
    )


@router.get("/locations")
def market_locations(db: DbSession, state: Optional[str] = None, district: Optional[str] = None):
    return MarketService.get_market_locations(db, state=state, district=district)


@router.get("/trend", response_model=MarketTrendResponse)
def market_trend(
    db: DbSession,
    commodity: str = "Tomato",
    state: Optional[str] = None,
    district: Optional[str] = None,
):
    return MarketService.get_market_trend(db, commodity=commodity, state=state, district=district)


@router.get("/grade-wise-estimate", response_model=GradeWisePriceEstimate)
def grade_wise_estimate(
    db: DbSession,
    commodity: str = "Tomato",
    grade: str = "A",
):
    return MarketService.get_grade_wise_estimate(db, commodity=commodity, grade=grade)


@router.get("/kpi-summary", response_model=MarketKpiSummary, status_code=status.HTTP_200_OK)
def market_kpi_summary(db: DbSession, crop_id: str = "crop_tomato", state: Optional[str] = None, district: Optional[str] = None, market: Optional[str] = None):
    try:
        return MarketService.get_kpi_summary(db, crop_id, state, district, market)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/crop-price-summary", response_model=list[CropMarketPriceSummary], status_code=status.HTTP_200_OK)
def crop_price_summary(db: DbSession):
    return MarketService.get_crop_price_summary(db)


@router.get("/comparison", response_model=MarketComparisonOut, status_code=status.HTTP_200_OK)
def market_comparison(db: DbSession, commodity: str = "Tomato"):
    return MarketService.get_comparison(db, commodity=commodity)


@router.get("/trend-window", response_model=MarketTrendResponse, status_code=status.HTTP_200_OK)
def market_trend_window(db: DbSession, commodity: str = "Tomato", days: int = 7):
    if days not in (7, 30, 90):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="days must be 7, 30 or 90.")
    return MarketService.get_windowed_trend(db, commodity=commodity, days=days)


@router.get("/ingestion-runs", response_model=list[IngestionRunOut], status_code=status.HTTP_200_OK)
def list_ingestion_runs(db: DbSession, user: AdminUser):
    from backend.app.services.market_ingestion_service import MarketIngestionService
    runs = MarketIngestionService.list_runs(db)
    return [
        IngestionRunOut(
            id=r.id, trigger=r.trigger, started_at=r.started_at.isoformat(),
            finished_at=r.finished_at.isoformat() if r.finished_at else None,
            status=r.status.value if hasattr(r.status, "value") else str(r.status),
            records_fetched=r.records_fetched,
            records_inserted=r.records_inserted,
            duplicate_records=r.duplicate_records or 0,
            rejected_records=r.rejected_records or 0,
            failed_requests=r.failed_requests or 0,
            latest_observation_date=r.latest_observation_date,
            message=r.message, error_message=r.error_message,
        )
        for r in runs
    ]


@router.post("/ingest", response_model=IngestionRunOut, status_code=status.HTTP_200_OK)
def trigger_ingestion(payload: IngestionRequest, db: DbSession, user: AdminUser):
    from backend.app.services.market_ingestion_service import MarketIngestionService
    try:
        run = MarketIngestionService.ingest(
            db, trigger="manual", crop_id=payload.crop_id, state=payload.state,
            district=payload.district, commodity=payload.commodity,
            page_size=payload.page_size, max_pages=payload.max_pages, dry_run=payload.dry_run,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return IngestionRunOut(
        id=run.id, trigger=run.trigger, started_at=run.started_at.isoformat(),
        finished_at=run.finished_at.isoformat() if run.finished_at else None,
        status=run.status.value if hasattr(run.status, "value") else str(run.status),
        records_fetched=run.records_fetched, records_inserted=run.records_inserted,
        duplicate_records=run.duplicate_records or 0, rejected_records=run.rejected_records or 0,
        failed_requests=run.failed_requests or 0, latest_observation_date=run.latest_observation_date,
        message=run.message, error_message=run.error_message,
    )


# ---- Price alerts (farmer-owned) ----

@router.get("/alerts", response_model=MarketAlertListResponse)
def list_alerts(db: DbSession, user: FarmerUser, pagination: Pagination):
    from backend.app.database.domain.market import MarketAlert
    query = db.query(MarketAlert).filter(MarketAlert.user_id == user.id)
    total = query.count()
    rows = (
        query.order_by(MarketAlert.created_at.desc(), MarketAlert.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
        .all()
    )
    from backend.app.schemas.market import MarketAlertOut
    items = [
        MarketAlertOut(
            id=r.id, user_id=r.user_id, crop_id=r.crop_id, market=r.market,
            rule_type=r.rule_type.value if hasattr(r.rule_type, "value") else str(r.rule_type),
            threshold_value=r.threshold_value, is_active=r.is_active,
            last_triggered_at=r.last_triggered_at.isoformat() if r.last_triggered_at else None,
            created_at=r.created_at.isoformat(), updated_at=r.updated_at.isoformat(),
        )
        for r in rows
    ]
    return MarketAlertListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        items=items,
    )


@router.post("/alerts", response_model=MarketAlertOut, status_code=201)
def create_alert(payload: MarketAlertCreate, db: DbSession, user: FarmerUser):
    from backend.app.database.domain.market import MarketAlert
    from backend.app.database.domain.enums import AlertRuleType
    alert = MarketAlert(
        user_id=user.id,
        crop_id=payload.crop_id,
        market=payload.market,
        rule_type=AlertRuleType(payload.rule_type),
        threshold_value=payload.threshold_value,
        is_active=True,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return MarketAlertOut(
        id=alert.id, user_id=alert.user_id, crop_id=alert.crop_id, market=alert.market,
        rule_type=alert.rule_type.value if hasattr(alert.rule_type, "value") else str(alert.rule_type),
        threshold_value=alert.threshold_value, is_active=alert.is_active,
        last_triggered_at=None,
        created_at=alert.created_at.isoformat(), updated_at=alert.updated_at.isoformat(),
    )


@router.delete("/alerts/{alert_id}", status_code=204)
def delete_alert(alert_id: int, db: DbSession, user: FarmerUser):
    from backend.app.database.domain.market import MarketAlert
    alert = db.query(MarketAlert).filter(MarketAlert.id == alert_id, MarketAlert.user_id == user.id).first()
    if alert is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Alert not found."})
    db.delete(alert)
    db.commit()
    return None