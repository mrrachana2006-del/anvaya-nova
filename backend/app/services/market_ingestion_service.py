"""Official Agmarknet/OGD market ingestion engine (Phase 2)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database.domain.enums import IngestionStatus
from backend.app.database.domain.market import MarketIngestionRun
from backend.app.database.models import MarketRecordModel
from backend.app.services.provenance_service import ProvenanceService
from backend.app.schemas.provenance import ProvenanceMetadataIn

OFFICIAL_HOST = "api.data.gov.in"
RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"

# Crop -> accepted Agmarknet commodity names. Deliberately conservative.
CROP_COMMODITY_MAP = {
    "crop_wheat": ["wheat"],
    "crop_rice": ["rice", "paddy"],
    "crop_maize": ["maize", "corn"],
    "crop_ragi": ["ragi", "finger millet", "ragi (finger millet)"],
    "crop_tomato": ["tomato"],
    "crop_potato": ["potato"],
    "crop_onion": ["onion"],
    "crop_ginger": ["ginger"],
    "crop_mango": ["mango"],
    "crop_banana": ["banana"],
    "crop_apple": ["apple"],
}

FIELD_MAP = {
    "state": ["state", "State", "state_name"],
    "district": ["district", "District", "district_name"],
    "market": ["market", "Market", "market_name", "apmc"],
    "commodity": ["commodity", "Commodity", "commodity_name"],
    "variety": ["variety", "Variety", "grade"],
    "arrival_date": ["arrival_date", "Arrival_Date", "date", "arrivalDate"],
    "min_price": ["min_price", "Min_Price", "minPrice"],
    "max_price": ["max_price", "Max_Price", "maxPrice"],
    "modal_price": ["modal_price", "Modal_Price", "modalPrice", "price"],
    "arrivals_qtl": ["arrivals_qtl", "Arrivals_Qtl", "arrivals", "arrival_qty", "quantity"],
}


def _pick(record: dict, keys: list[str]) -> Any:
    for k in keys:
        if k in record and record[k] not in (None, ""):
            return record[k]
    return None


def _to_float(value: Any) -> Optional[float]:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def parse_observed_date(value: Any) -> Optional[str]:
    """Normalise dd/mm/yyyy and yyyy-mm-dd into yyyy-mm-dd."""
    raw = str(value or "").strip()
    if not raw:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def normalise_crop(crop_id: str) -> list[str]:
    return CROP_COMMODITY_MAP.get(crop_id, [])


def commodity_matches(commodity: str, crop_id: Optional[str]) -> bool:
    if not crop_id:
        return True
    names = normalise_crop(crop_id)
    if not names:
        return False
    c = commodity.lower().strip()
    return any(name in c for name in names)


def validate_record(record: dict, crop_id: Optional[str] = None) -> tuple[Optional[dict], list[str]]:
    """Validate a raw OGD record. Returns (normalised, reject_reasons)."""
    reasons: list[str] = []
    state = _pick(record, FIELD_MAP["state"])
    district = _pick(record, FIELD_MAP["district"])
    market = _pick(record, FIELD_MAP["market"])
    commodity = _pick(record, FIELD_MAP["commodity"])
    for label, value in (("state", state), ("district", district), ("market", market), ("commodity", commodity)):
        if not value:
            reasons.append(f"missing_{label}")
    arrival_raw = _pick(record, FIELD_MAP["arrival_date"])
    observed = parse_observed_date(arrival_raw)
    if observed is None:
        reasons.append("invalid_or_missing_arrival_date")

    modal = _to_float(_pick(record, FIELD_MAP["modal_price"]))
    minimum = _to_float(_pick(record, FIELD_MAP["min_price"]))
    maximum = _to_float(_pick(record, FIELD_MAP["max_price"]))
    arrivals = _to_float(_pick(record, FIELD_MAP["arrivals_qtl"]))

    if modal is None or modal <= 0:
        reasons.append("missing_or_invalid_modal_price")
    for label, value in (("min_price", minimum), ("max_price", maximum), ("arrivals_qtl", arrivals)):
        if value is not None and value < 0:
            reasons.append(f"negative_{label}")

    if reasons:
        return None, reasons

    # Source fields are NOT NULL in the existing table. Missing values are stored as 0.0
    # with an explicit quality flag so the UI never presents them as real observations.
    flags: list[str] = []
    if minimum is None:
        minimum = 0.0
        flags.append("min_price_unavailable")
    if maximum is None:
        maximum = 0.0
        flags.append("max_price_unavailable")
    if arrivals is None:
        arrivals = 0.0
        flags.append("arrivals_unavailable")

    if minimum > modal:
        flags.append("min_above_modal")
    if maximum < modal:
        flags.append("max_below_modal")

    if commodity and not commodity_matches(str(commodity), crop_id):
        reasons.append("crop_commodity_mismatch")

    if reasons:
        return None, reasons

    return {
        "state": str(state).strip(),
        "district": str(district).strip(),
        "market": str(market).strip(),
        "commodity": str(commodity).strip(),
        "variety": str(_pick(record, FIELD_MAP["variety"]) or "Unknown").strip(),
        "arrival_date": observed,
        "min_price": minimum,
        "max_price": maximum,
        "modal_price": modal,
        "arrivals_qtl": arrivals,
        "quality_flags": flags,
    }, flags


def fetch_page(
    api_key: str,
    filters: dict,
    limit: int,
    offset: int,
    retries: int = 3,
    timeout: int = 30,
) -> list[dict]:
    """Fetch one page with controlled retries; never logs the API key."""
    params = {
        "api-key": api_key,
        "format": "json",
        "limit": str(limit),
        "offset": str(offset),
    }
    for key, value in filters.items():
        if value:
            params[f"filters[{key}]"] = value
    url = f"{settings.OGD_BASE_URL.rstrip('/')}/{RESOURCE_ID}?{urllib.parse.urlencode(params)}"
    last_error = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "ANVAYA-NOVA/1.0"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            records = payload.get("records") or payload.get("data") or []
            return records if isinstance(records, list) else []
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code}"
            if exc.code in (401, 403):
                break
            time.sleep(2 ** attempt)
        except Exception as exc:  # noqa: BLE001
            last_error = type(exc).__name__
            time.sleep(2 ** attempt)
    raise RuntimeError(f"OGD request failed after {retries} attempts: {last_error}")


class MarketIngestionService:
    @staticmethod
    def active_run(db: Session) -> Optional[MarketIngestionRun]:
        return db.query(MarketIngestionRun).filter(
            MarketIngestionRun.status == IngestionStatus.RUNNING
        ).first()

    @staticmethod
    def list_runs(db: Session, limit: int = 20) -> list[MarketIngestionRun]:
        return db.query(MarketIngestionRun).order_by(
            MarketIngestionRun.id.desc()
        ).limit(limit).all()

    @staticmethod
    def ingest(
        db: Session,
        *,
        trigger: str = "manual",
        crop_id: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        commodity: Optional[str] = None,
        page_size: int = 500,
        max_pages: int = 4,
        dry_run: bool = False,
    ) -> MarketIngestionRun:
        api_key = settings.OGD_API_KEY
        if not api_key:
            raise ValueError("OGD_API_KEY is not configured. Live ingestion is disabled.")

        if MarketIngestionService.active_run(db) is not None:
            raise RuntimeError("Another ingestion run is already in progress.")

        run = MarketIngestionRun(
            trigger=trigger,
            started_at=datetime.now(timezone.utc),
            status=IngestionStatus.RUNNING,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        filters = {
            "state": state,
            "district": district,
            "commodity": commodity or (normalise_crop(crop_id)[0] if crop_id else None),
        }

        fetched = 0
        inserted = 0
        duplicates = 0
        rejected = 0
        failed_requests = 0
        rejected_samples: list[dict] = []
        latest_observation: Optional[str] = None
        retrieved_at = datetime.now(timezone.utc).isoformat()

        try:
            for page in range(max_pages):
                offset = page * page_size
                try:
                    raw = fetch_page(api_key, filters, page_size, offset)
                except Exception:  # noqa: BLE001
                    failed_requests += 1
                    break
                if not raw:
                    break
                fetched += len(raw)
                for record in raw:
                    item, flags = validate_record(record, crop_id)
                    if item is None:
                        rejected += 1
                        if len(rejected_samples) < 10:
                            rejected_samples.append({"reasons": flags})
                        continue
                    if item["arrival_date"] and (
                        latest_observation is None or item["arrival_date"] > latest_observation
                    ):
                        latest_observation = item["arrival_date"]
                    if dry_run:
                        continue
                    exists = db.query(MarketRecordModel).filter(
                        MarketRecordModel.state == item["state"],
                        MarketRecordModel.district == item["district"],
                        MarketRecordModel.market == item["market"],
                        MarketRecordModel.commodity == item["commodity"],
                        MarketRecordModel.variety == item["variety"],
                        MarketRecordModel.arrival_date == item["arrival_date"],
                    ).first()
                    if exists:
                        duplicates += 1
                        continue
                    db.add(MarketRecordModel(
                        state=item["state"],
                        district=item["district"],
                        market=item["market"],
                        commodity=item["commodity"],
                        variety=item["variety"],
                        arrival_date=item["arrival_date"],
                        min_price=item["min_price"],
                        max_price=item["max_price"],
                        modal_price=item["modal_price"],
                        arrivals_qtl=item["arrivals_qtl"],
                        source_name="Agmarknet (OGD India)",
                        source_url=f"{settings.OGD_BASE_URL.rstrip('/')}/{RESOURCE_ID}",
                        collected_at=retrieved_at,
                        published_at=None,
                        provenance_type="REAL_DATA",
                        verification_status="VERIFIED_OFFICIAL",
                        source_resource_id=RESOURCE_ID,
                        retrieved_at=retrieved_at,
                        quality_flags=json.dumps(flags) if flags else None,
                    ))
                    inserted += 1
                if len(raw) < page_size:
                    break
                db.commit()

            if not dry_run:
                db.commit()
                ProvenanceService.upsert(
                    db,
                    actor=None,
                    payload=ProvenanceMetadataIn(
                        entity_type="market",
                        entity_id=crop_id or "agmarknet",
                        source_name="Agmarknet (OGD India)",
                        source_url=f"{settings.OGD_BASE_URL.rstrip('/')}/{RESOURCE_ID}",
                        source_reference=RESOURCE_ID,
                        observed_at=datetime.fromisoformat(latest_observation) if latest_observation else None,
                        retrieved_at=datetime.now(timezone.utc),
                        verification_status="LATEST_AVAILABLE",
                        data_origin="official_api",
                        notes=f"Ingestion run {run.id}: {inserted} inserted, {duplicates} duplicates.",
                    ),
                )
            run.status = IngestionStatus.SUCCESS
            run.message = f"Fetched {fetched}; inserted {inserted}; duplicates {duplicates}; rejected {rejected}."
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            run.status = IngestionStatus.FAILED
            run.error_message = str(exc)[:500]

        run.finished_at = datetime.now(timezone.utc)
        run.records_fetched = fetched
        run.records_inserted = inserted
        run.requested_records = fetched
        run.duplicate_records = duplicates
        run.rejected_records = rejected
        run.failed_requests = failed_requests
        run.latest_observation_date = latest_observation
        run.details_json = json.dumps({"rejected_samples": rejected_samples})
        db.add(run)
        db.commit()
        db.refresh(run)
        return run
