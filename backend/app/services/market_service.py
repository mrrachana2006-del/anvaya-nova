"""
Market Telemetry Service
"""
import json
from datetime import datetime, timezone
from typing import Optional
from pathlib import Path
from sqlalchemy import and_, case, func, or_, select, true
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.database.models import MarketRecordModel
from backend.app.schemas.market import (
    MarketStatusResponse,
    MarketPricesResponse,
    MarketPriceItem,
    MarketTrendResponse,
    MarketTrendPoint,
    GradeWisePriceEstimate,
)


def _next_prefix(value: str) -> Optional[str]:
    """Return the smallest string greater than every string starting with ``value``.

    Used to express a prefix match as an index-friendly range (``>= value AND < upper``)
    instead of a leading-wildcard ``LIKE '%value%'`` that forces a full table scan.
    """
    chars = list(value)
    while chars:
        code = ord(chars[-1])
        if code < 0x10FFFF:
            chars[-1] = chr(code + 1)
            return "".join(chars)
        chars.pop()
    return None


def _prefix_condition(column, value: str):
    """Case-sensitive prefix predicate that SQLite can satisfy from a B-tree index."""
    value = (value or "").strip()
    if not value:
        return true()
    upper = _next_prefix(value)
    if upper is None:
        return column >= value
    return and_(column >= value, column < upper)


def _prefix_match(column, value: str):
    """Case-insensitive prefix match that still lets SQLite use a B-tree index.

    A case-insensitive comparison cannot be expressed directly against a BINARY
    index, so the predicate has two parts:

    1. an index-friendly coarse range on the first character in its common casings
       (``K``/``k``), which SQLite can satisfy from the index; and
    2. an exact prefix range on ``lower(column)`` for the whole value.

    The coarse range keeps the candidate set bounded, while the ``lower()`` range
    makes multi-word values such as ``Kolar APMC`` match ``kolar apmc``. SQLite's
    ``lower()`` folds ASCII letters, which covers the Agmarknet values in use.
    """
    value = (value or "").strip()
    if not value:
        return true()

    first = value[0]
    coarse = or_(*[
        _prefix_condition(column, variant)
        for variant in {first, first.lower(), first.upper()}
        if variant and len(variant) == 1
    ])

    lowered = value.lower()
    upper = _next_prefix(lowered)
    if upper is None:
        exact = func.lower(column) >= lowered
    else:
        exact = and_(func.lower(column) >= lowered, func.lower(column) < upper)
    return and_(coarse, exact)


def _windowed_arrival_dates(db: Session, cutoff: str) -> dict[str, str]:
    """Map stored ``arrival_date`` values to ISO dates inside the window.

    The pre-optimisation implementation parsed every row with ``parse_observed_date``.
    Reusing it here keeps legacy DD/MM/YYYY values in the requested window and
    preserves the accepted semantics for invalid dates (which are omitted).
    """
    from backend.app.services.market_ingestion_service import parse_observed_date

    mapped: dict[str, str] = {}
    for (raw,) in db.query(MarketRecordModel.arrival_date).distinct().all():
        parsed = parse_observed_date(raw)
        if parsed is not None and parsed >= cutoff:
            mapped[raw] = parsed
    return mapped


class MarketService:
    @staticmethod
    def get_market_status(db: Session) -> MarketStatusResponse:
        """Returns the ingestion health and metadata for Agmarknet / OGD mandi feeds."""
        meta_file = settings.DATA_DIR / "market" / "source_metadata.json"
        
        resource_id = "9ef84268-d588-465a-a308-a864a43d0070"
        title = "Current Daily Price and Arrival of Agricultural Commodities (Agmarknet)"
        agency = "Directorate of Marketing and Inspection (DMI) / OGD India"
        api_endpoint = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
        license_str = "Government Open Data License - India (GODL)"
        verification = "VERIFIED_OFFICIAL"
        provenance = "REAL_DATA"
        
        if meta_file.exists():
            with open(meta_file, "r", encoding="utf-8") as handle:
                meta = json.load(handle)
                resource_id = meta.get("resource_id", resource_id)
                title = meta.get("title", title)
                api_endpoint = meta.get("api_endpoint", api_endpoint)
                license_str = meta.get("license", license_str)
                verification = meta.get("verification_status", verification)
                provenance = meta.get("provenance_type", provenance)
                ag = meta.get("agency", {})
                if ag:
                    agency = f"{ag.get('directorate', 'DMI')}, {ag.get('ministry', '')}"
        
        total_records = db.query(MarketRecordModel).count()
        
        return MarketStatusResponse(
            status="STANDBY_AWAITING_INGESTION" if total_records == 0 else "ACTIVE",
            resource_id=resource_id,
            title=title,
            contributing_agency=agency,
            api_endpoint=api_endpoint,
            license=license_str,
            verification_status=verification,
            provenance_type=provenance,
            total_local_records=total_records,
            last_checked_at=datetime.now(timezone.utc).isoformat(),
            notice="In accordance with platform governance rules, zero synthetic or fabricated mandi prices are stored. Real APMC market quotes are ingested via authenticated OGD API calls using the OGD_API_KEY environment variable."
        )

    @staticmethod
    def get_market_prices(
        db: Session,
        commodity: str = "Tomato",
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        offset: int = 0,
        limit: int = 1000,
    ) -> MarketPricesResponse:
        """
        Returns verified physical mandi price quotes.

        Filters use prefix predicates so the existing B-tree indexes are usable, and the
        result set is bounded by ``offset``/``limit`` so a single request cannot materialise
        the entire price history. ``total_records`` reports the full match count.
        """
        query = db.query(MarketRecordModel).filter(
            _prefix_match(MarketRecordModel.commodity, commodity)
        )
        if state:
            query = query.filter(_prefix_match(MarketRecordModel.state, state))
        if district:
            query = query.filter(_prefix_match(MarketRecordModel.district, district))
        if market:
            query = query.filter(_prefix_match(MarketRecordModel.market, market))

        total = query.count()
        records = (
            query.order_by(MarketRecordModel.id.asc())
            .offset(max(0, offset))
            .limit(max(1, limit))
            .all()
        )

        data_items = [
            MarketPriceItem(
                state=r.state,
                district=r.district,
                market=r.market,
                commodity=r.commodity,
                variety=r.variety,
                arrival_date=r.arrival_date,
                min_price=r.min_price,
                max_price=r.max_price,
                modal_price=r.modal_price,
                arrivals_qtl=r.arrivals_qtl,
                source_name=r.source_name,
                source_url=r.source_url,
                provenance_type=r.provenance_type,
                verification_status=r.verification_status
            )
            for r in records
        ]

        if total == 0:
            message = f"No verified market price records found for commodity '{commodity}'. Real APMC auction telemetry has not yet been ingested."
            notice = "In adherence to ANVAYA NOVA truth-in-agriculture rules, synthetic or mock market prices are never generated. Ingestion requires an authenticated OGD India API session."
        else:
            message = f"Retrieved {len(data_items)} of {total} verified market price records for commodity '{commodity}'."
            notice = "All price quotes represent authenticated APMC mandi arrivals."
            if offset + len(data_items) < total:
                notice += " Additional matching records are available through page/page_size."

        return MarketPricesResponse(
            total_records=total,
            data=data_items,
            message=message,
            notice=notice
        )

    @staticmethod
    def get_market_trend(db: Session, commodity: str = "Tomato", state: Optional[str] = None, district: Optional[str] = None) -> MarketTrendResponse:
        query = db.query(
            MarketRecordModel.arrival_date.label("date"),
            func.min(MarketRecordModel.min_price).label("min_price"),
            func.max(MarketRecordModel.max_price).label("max_price"),
            func.avg(MarketRecordModel.modal_price).label("modal_price"),
            func.coalesce(func.sum(MarketRecordModel.arrivals_qtl), 0.0).label("arrivals"),
            func.count(MarketRecordModel.id).label("record_count"),
        ).filter(_prefix_match(MarketRecordModel.commodity, commodity))
        if state:
            query = query.filter(_prefix_match(MarketRecordModel.state, state))
        if district:
            query = query.filter(_prefix_match(MarketRecordModel.district, district))
        rows = (
            query.group_by(MarketRecordModel.arrival_date)
            .order_by(MarketRecordModel.arrival_date.asc())
            .all()
        )
        points = [
            MarketTrendPoint(
                date=row.date,
                min_price=round(row.min_price, 2) if row.min_price is not None else 0.0,
                max_price=round(row.max_price, 2) if row.max_price is not None else 0.0,
                modal_price=round(row.modal_price, 2) if row.modal_price is not None else 0.0,
                arrivals_qtl=round(row.arrivals, 2),
                record_count=row.record_count,
            )
            for row in rows
        ]
        notice = "Trend computed from verified APMC records." if points else "No verified records available for trend computation."
        return MarketTrendResponse(commodity=commodity, state=state, district=district, points=points, notice=notice)

    @staticmethod
    def get_grade_wise_estimate(db: Session, commodity: str = "Tomato", grade: str = "A") -> GradeWisePriceEstimate:
        commodity_filter = _prefix_match(MarketRecordModel.commodity, commodity)
        has_records = db.query(MarketRecordModel.id).filter(commodity_filter).first() is not None
        if not has_records:
            return GradeWisePriceEstimate(
                commodity=commodity, grade=grade, base_modal_price=0.0,
                grade_adjustment_factor=1.0, estimated_price=0.0,
                source="none", verification_status="PENDING_VERIFICATION",
                notice="No verified market records available for estimation.",
            )
        # SQL AVG ignores NULLs; ``!= 0`` preserves the previous truthiness rule that
        # treated a stored 0.0 placeholder as unavailable.
        average = db.query(func.avg(MarketRecordModel.modal_price)).filter(
            commodity_filter,
            MarketRecordModel.modal_price.isnot(None),
            MarketRecordModel.modal_price != 0,
        ).scalar()
        base = float(average) if average is not None else 0.0
        # Grade adjustment factors are indicative estimates, not verified market prices.
        factors = {"A": 1.15, "B": 1.0, "C": 0.85}
        factor = factors.get(grade.upper(), 1.0)
        estimated = round(base * factor, 2)
        return GradeWisePriceEstimate(
            commodity=commodity, grade=grade, base_modal_price=round(base, 2),
            grade_adjustment_factor=factor, estimated_price=estimated,
            source="Agmarknet (OGD India) — grade factor is an ESTIMATE",
            verification_status="ESTIMATE",
            notice="Grade-wise price is an estimate based on verified modal prices and an indicative grade adjustment factor. Not a verified market price.",
        )
    @staticmethod
    def get_market_locations(db: Session, state: Optional[str] = None, district: Optional[str] = None) -> dict:
        """Distinct states/districts/markets present in ingested records."""
        states = sorted({r[0] for r in db.query(MarketRecordModel.state).distinct() if r[0]})
        district_query = db.query(MarketRecordModel.district).distinct()
        market_query = db.query(MarketRecordModel.market).distinct()
        if state:
            state_filter = _prefix_match(MarketRecordModel.state, state)
            district_query = district_query.filter(state_filter)
            market_query = market_query.filter(state_filter)
        if district:
            market_query = market_query.filter(
                _prefix_match(MarketRecordModel.district, district)
            )
        districts = sorted({r[0] for r in district_query if r[0]})
        markets = sorted({r[0] for r in market_query if r[0]})
        commodities = sorted({r[0] for r in db.query(MarketRecordModel.commodity).distinct() if r[0]})
        return {"states": states, "districts": districts, "markets": markets, "commodities": commodities}


    @staticmethod
    def get_comparison(db: Session, commodity: str = "Tomato") -> dict:
        from backend.app.schemas.market import MarketComparisonOut
        # Rank rows per market in SQL and keep only the latest observation per market.
        ranked = db.query(
            MarketRecordModel.state,
            MarketRecordModel.district,
            MarketRecordModel.market,
            MarketRecordModel.arrival_date,
            MarketRecordModel.modal_price,
            func.row_number().over(
                partition_by=(
                    MarketRecordModel.state,
                    MarketRecordModel.district,
                    MarketRecordModel.market,
                ),
                order_by=(
                    MarketRecordModel.arrival_date.desc(),
                    MarketRecordModel.id.asc(),
                ),
            ).label("row_number"),
        ).filter(
            _prefix_match(MarketRecordModel.commodity, commodity)
        ).subquery()
        records = db.execute(select(ranked).where(ranked.c.row_number == 1)).all()
        if not records:
            return MarketComparisonOut(
                commodity=commodity, market_count=0,
                notice="No verified market observations are currently available for this crop.",
            )
        by_market = {
            (r.state, r.district, r.market): (r.arrival_date or "", r.modal_price)
            for r in records
        }
        points = [value[1] for value in by_market.values() if value[1] is not None]
        if not points:
            return MarketComparisonOut(
                commodity=commodity, market_count=0,
                notice="Records exist but no usable modal prices are available for comparison.",
            )
        highest = max(points)
        lowest = min(points)
        high_market = next(k for k, v in by_market.items() if v[1] == highest)
        low_market = next(k for k, v in by_market.items() if v[1] == lowest)
        dates = sorted({v[0] for v in by_market.values() if v[0]})
        return MarketComparisonOut(
            commodity=commodity,
            market_count=len(by_market),
            highest_market=" / ".join(high_market),
            highest_modal_price=round(highest, 2),
            lowest_market=" / ".join(low_market),
            lowest_modal_price=round(lowest, 2),
            difference=round(highest - lowest, 2),
            observation_dates=dates,
            notice="Compared latest available observation per market. Prices are INR/quintal from Agmarknet.",
        )

    @staticmethod
    def get_windowed_trend(db: Session, commodity: str, days: int) -> dict:
        from backend.app.schemas.market import MarketTrendResponse, MarketTrendPoint
        from datetime import date, timedelta

        cutoff = (date.today() - timedelta(days=days)).isoformat()
        in_window = _windowed_arrival_dates(db, cutoff)
        if not in_window:
            return MarketTrendResponse(
                commodity=commodity,
                points=[],
                notice=f"No verified observations in the last {days} days for this crop.",
            )

        # Group by the normalised ISO date so ISO and legacy DD/MM/YYYY rows for the
        # same day are aggregated together, while the per-day maths stays in SQLite.
        date_expr = case(in_window, value=MarketRecordModel.arrival_date, else_=None)
        rows = (
            db.query(
                date_expr.label("date"),
                func.min(MarketRecordModel.min_price).label("min_price"),
                func.max(MarketRecordModel.max_price).label("max_price"),
                func.avg(MarketRecordModel.modal_price).label("modal_price"),
                func.coalesce(func.sum(MarketRecordModel.arrivals_qtl), 0.0).label("arrivals"),
                func.count(MarketRecordModel.id).label("record_count"),
            )
            .filter(
                _prefix_match(MarketRecordModel.commodity, commodity),
                MarketRecordModel.arrival_date.in_(list(in_window)),
            )
            .group_by(date_expr)
            .order_by(date_expr.asc())
            .all()
        )
        points = [
            MarketTrendPoint(
                date=row.date,
                modal_price=round(row.modal_price, 2) if row.modal_price is not None else 0.0,
                min_price=round(row.min_price, 2) if row.min_price is not None else 0.0,
                max_price=round(row.max_price, 2) if row.max_price is not None else 0.0,
                arrivals_qtl=round(row.arrivals, 2),
                record_count=row.record_count,
            )
            for row in rows
        ]
        if not points:
            notice = f"No verified observations in the last {days} days for this crop."
        elif len(points) < 2:
            notice = f"Only {len(points)} observation day available; a trend cannot be established."
        else:
            notice = f"Trend computed from {len(points)} actual observation days in the last {days} days. No missing days were generated."
        return MarketTrendResponse(commodity=commodity, points=points, notice=notice)

    @staticmethod
    def get_crop_price_summary(db: Session) -> list:
        from backend.app.schemas.market import CropMarketPriceSummary
        from backend.app.services.market_ingestion_service import CROP_COMMODITY_MAP
        from backend.app.database.models import CropModel

        crops = db.query(CropModel).order_by(CropModel.common_name).all()
        # One query for every mapped commodity instead of one query per crop/alias (N+1).
        # Substring matching is retained here because it defines the accepted crop mapping
        # (e.g. ``Sweet Potato`` -> crop_potato); exact/prefix matching would change KPIs.
        all_names = sorted({name for crop in crops for name in CROP_COMMODITY_MAP.get(crop.crop_id, [])})
        records = []
        if all_names:
            records = db.query(MarketRecordModel).filter(
                or_(*[MarketRecordModel.commodity.ilike(f"%{name}%") for name in all_names])
            ).all()

        summaries = []
        for crop in crops:
            names = CROP_COMMODITY_MAP.get(crop.crop_id, [])
            rows = [
                r for r in records
                if any(name in (r.commodity or "").lower() for name in names)
            ]
            if not rows:
                summaries.append(CropMarketPriceSummary(
                    crop_id=crop.crop_id, crop_name=crop.common_name,
                    commodity=", ".join(names), market_count=0,
                ))
                continue
            latest = max(rows, key=lambda r: (r.arrival_date or ""))
            modals = [r.modal_price for r in rows if r.modal_price and r.modal_price > 0]
            mins = [r.min_price for r in rows if r.min_price and r.min_price > 0]
            maxs = [r.max_price for r in rows if r.max_price and r.max_price > 0]
            summaries.append(CropMarketPriceSummary(
                crop_id=crop.crop_id,
                crop_name=crop.common_name,
                commodity=latest.commodity,
                market_count=len({(r.district, r.market) for r in rows}),
                latest_modal_price=round(latest.modal_price, 2) if latest.modal_price else None,
                min_price=round(min(mins), 2) if mins else None,
                max_price=round(max(maxs), 2) if maxs else None,
                observation_date=latest.arrival_date,
            ))
        return summaries

    @staticmethod
    def get_kpi_summary(
        db: Session,
        crop_id: str,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
    ) -> dict:
        """Single server-side source for the three market KPI cards.

        Guarantees:
        - one crop -> one commodity mapping shared with ingestion
        - one observation date shared by all three KPIs
        - invalid / missing / zero prices excluded
        - one latest valid observation per market (duplicates handled)
        - no claim that the highest modal price is guaranteed farmer revenue
        """
        from backend.app.schemas.market import (
            MarketKpiSummary, MarketKpiPrimary, MarketKpiHighest,
        )
        from backend.app.services.market_ingestion_service import (
            CROP_COMMODITY_MAP, parse_observed_date,
        )
        from backend.app.database.models import CropModel

        crop = db.query(CropModel).filter(CropModel.crop_id == crop_id).first()
        crop_name = crop.common_name if crop else crop_id
        names = CROP_COMMODITY_MAP.get(crop_id, [])
        if not names:
            raise ValueError(f"No commodity mapping for crop '{crop_id}'.")

        query = db.query(MarketRecordModel)
        # Match any of the mapped commodity names (e.g. rice / paddy). Substring matching is
        # retained to preserve the accepted crop mapping semantics; the location filters
        # below use index-friendly prefix predicates.
        query = query.filter(or_(*[MarketRecordModel.commodity.ilike(f"%{n}%") for n in names]))
        if state:
            query = query.filter(_prefix_match(MarketRecordModel.state, state))
        if district:
            query = query.filter(_prefix_match(MarketRecordModel.district, district))
        if market:
            query = query.filter(_prefix_match(MarketRecordModel.market, market))
        rows = query.all()

        valid = []
        for r in rows:
            observed = parse_observed_date(r.arrival_date)
            if observed is None:
                continue
            modal = r.modal_price
            if modal is None or modal <= 0:
                continue
            minimum = r.min_price if (r.min_price is not None and r.min_price > 0) else None
            maximum = r.max_price if (r.max_price is not None and r.max_price > 0) else None
            valid.append((observed, r, modal, minimum, maximum))

        if not valid:
            raise LookupError("No verified market observations are currently available for this crop.")

        # Latest valid observation per market (handles multiple observations from one market).
        by_market: dict = {}
        for observed, r, modal, minimum, maximum in valid:
            key = (r.state, r.district, r.market)
            current = by_market.get(key)
            if current is None or observed > current[0]:
                by_market[key] = (observed, r, modal, minimum, maximum)

        # One observation date shared by all three KPIs: the latest available date.
        observation_date = max(item[0] for item in by_market.values())
        comparable = [item for item in by_market.values() if item[0] == observation_date]
        comparable.sort(key=lambda item: item[2], reverse=True)

        top = comparable[0]
        primary = MarketKpiPrimary(
            market=top[1].market, district=top[1].district, state=top[1].state,
            min_price=top[3], modal_price=round(top[2], 2), max_price=top[4],
            source_name=top[1].source_name,
        )
        mins = [item[3] for item in comparable if item[3] is not None]
        maxs = [item[4] for item in comparable if item[4] is not None]
        highest = MarketKpiHighest(
            market=top[1].market,
            modal_price=round(top[2], 2),
            difference_vs_primary=0.0,
            same_observation_date=True,
        )
        return MarketKpiSummary(
            crop_id=crop_id,
            crop_name=crop_name,
            commodity=", ".join(names),
            observation_date=observation_date,
            primary=primary,
            band_min_price=round(min(mins), 2) if mins else None,
            band_max_price=round(max(maxs), 2) if maxs else None,
            comparable_market_count=len(comparable),
            highest=highest,
            disclaimer=(
                "Observed modal prices from the official source on the stated observation date. "
                "These are not guaranteed farmer revenue: transportation, handling, commission and "
                "quality differences may change the actual return."
            ),
        )
