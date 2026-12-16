"""PERF-01: market query optimization.

Covers index-friendly prefix predicates, SQL-side aggregation, removal of the
crop-price-summary N+1 query, and server-side pagination for ``/market/prices``.
Phase 2 KPI semantics (substring crop mapping) must remain unchanged.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import event

from backend.app.database.models import MarketRecordModel
from backend.app.services.market_service import MarketService


def _record(
    commodity: str,
    market: str,
    arrival_date: str,
    *,
    modal_price: float = 200.0,
    min_price: float = 100.0,
    max_price: float = 300.0,
    arrivals_qtl: float = 1.0,
    state: str = "Karnataka",
    district: str = "Kolar",
) -> MarketRecordModel:
    return MarketRecordModel(
        state=state,
        district=district,
        market=market,
        commodity=commodity,
        variety="Hybrid",
        arrival_date=arrival_date,
        min_price=min_price,
        max_price=max_price,
        modal_price=modal_price,
        arrivals_qtl=arrivals_qtl,
        source_name="Agmarknet",
        source_url="https://api.data.gov.in",
        collected_at="2026-11-18",
        provenance_type="REAL_DATA",
        verification_status="VERIFIED_OFFICIAL",
    )


# ---------------------------------------------------------------------------
# /market/prices pagination and prefix matching
# ---------------------------------------------------------------------------

def test_prices_prefix_match_and_pagination(client, db):
    commodity = "PerfOneCommodity"
    db.add_all([
        _record(commodity, f"PerfMandi{i}", "2026-01-01", modal_price=100.0 + i)
        for i in range(5)
    ])
    # Substring-only match must NOT be returned: the filter is a prefix, not '%value%'.
    db.add(_record(f"Other {commodity}", "OtherMandi", "2026-01-01"))
    db.commit()

    first = client.get(
        "/api/v1/market/prices",
        params={"commodity": commodity, "page": 1, "page_size": 2},
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["total_records"] == 5
    assert len(body["data"]) == 2
    assert {row["commodity"] for row in body["data"]} == {commodity}

    last = client.get(
        "/api/v1/market/prices",
        params={"commodity": commodity, "page": 3, "page_size": 2},
    ).json()
    assert last["total_records"] == 5
    assert len(last["data"]) == 1
    assert last["data"][0]["commodity"] == commodity

    beyond = client.get(
        "/api/v1/market/prices",
        params={"commodity": commodity, "page": 4, "page_size": 2},
    ).json()
    assert beyond["total_records"] == 5
    assert beyond["data"] == []


def test_prices_location_filter_is_prefix_not_substring(client, db):
    commodity = "PerfOneFilter"
    db.add_all([
        _record(commodity, "FilterMandiA", "2026-01-01", state="PerfStateAlpha"),
        _record(commodity, "FilterMandiB", "2026-01-01", state="PrefixPerfStateAlpha"),
    ])
    db.commit()

    body = client.get(
        "/api/v1/market/prices",
        params={"commodity": commodity, "state": "PerfStateAlpha"},
    ).json()
    assert body["total_records"] == 1
    assert body["data"][0]["state"] == "PerfStateAlpha"


# ---------------------------------------------------------------------------
# SQL aggregation
# ---------------------------------------------------------------------------

def test_trend_aggregates_per_day_in_sql(client, db):
    commodity = "PerfOneTrend"
    db.add_all([
        _record(commodity, "TrendMandi", "2026-01-01", modal_price=100.0,
                min_price=80.0, max_price=120.0, arrivals_qtl=10.0),
        _record(commodity, "TrendMandi", "2026-01-01", modal_price=300.0,
                min_price=250.0, max_price=350.0, arrivals_qtl=5.0),
        _record(commodity, "TrendMandi", "2026-01-02", modal_price=200.0,
                min_price=150.0, max_price=250.0, arrivals_qtl=7.0),
    ])
    db.commit()

    body = client.get(
        "/api/v1/market/trend", params={"commodity": commodity}
    ).json()
    assert [point["date"] for point in body["points"]] == ["2026-01-01", "2026-01-02"]

    day_one = body["points"][0]
    assert day_one["min_price"] == 80.0
    assert day_one["max_price"] == 350.0
    assert day_one["modal_price"] == 200.0
    assert day_one["arrivals_qtl"] == 15.0
    assert day_one["record_count"] == 2

    day_two = body["points"][1]
    assert day_two["modal_price"] == 200.0
    assert day_two["record_count"] == 1


def test_windowed_trend_applies_date_cutoff_in_sql(client, db):
    commodity = "PerfOneWindow"
    today = date.today()
    db.add_all([
        _record(commodity, "WindowMandi", today.isoformat(), modal_price=200.0),
        _record(commodity, "WindowMandi", (today - timedelta(days=60)).isoformat(),
                modal_price=50.0),
    ])
    db.commit()

    body = client.get(
        "/api/v1/market/trend-window",
        params={"commodity": commodity, "days": 7},
    ).json()
    assert len(body["points"]) == 1
    assert body["points"][0]["date"] == today.isoformat()


def test_comparison_keeps_latest_observation_per_market(client, db):
    commodity = "PerfOneCompare"
    db.add_all([
        _record(commodity, "CompareA", "2026-01-01", modal_price=100.0),
        _record(commodity, "CompareA", "2026-01-05", modal_price=250.0),
        _record(commodity, "CompareB", "2026-01-03", modal_price=150.0),
    ])
    db.commit()

    body = client.get(
        "/api/v1/market/comparison", params={"commodity": commodity}
    ).json()
    assert body["market_count"] == 2
    assert body["highest_modal_price"] == 250.0
    assert body["lowest_modal_price"] == 150.0
    assert body["difference"] == 100.0
    assert body["observation_dates"] == ["2026-01-03", "2026-01-05"]


def test_grade_wise_estimate_uses_sql_average_and_excludes_zero(client, db):
    commodity = "PerfOneGrade"
    db.add_all([
        _record(commodity, "GradeMandi", "2026-01-01", modal_price=100.0),
        _record(commodity, "GradeMandi", "2026-01-01", modal_price=200.0),
        # Stored 0.0 placeholder for an unavailable modal price must be ignored.
        _record(commodity, "GradeMandi", "2026-01-01", modal_price=0.0),
    ])
    db.commit()

    body = client.get(
        "/api/v1/market/grade-wise-estimate",
        params={"commodity": commodity, "grade": "B"},
    ).json()
    assert body["verification_status"] == "ESTIMATE"
    assert body["base_modal_price"] == 150.0
    assert body["estimated_price"] == 150.0


# ---------------------------------------------------------------------------
# N+1 removal
# ---------------------------------------------------------------------------

def test_crop_price_summary_issues_one_market_query(db):
    statements: list[str] = []

    def _capture(conn, cursor, statement, parameters, context, executemany):
        normalized = statement.lstrip().upper()
        if normalized.startswith("SELECT") and "MARKET_RECORDS" in normalized:
            statements.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", _capture)
    try:
        MarketService.get_crop_price_summary(db)
    finally:
        event.remove(engine, "before_cursor_execute", _capture)

    assert len(statements) == 1, statements


# ---------------------------------------------------------------------------
# Accepted KPI semantics preserved
# ---------------------------------------------------------------------------

def test_kpi_keeps_substring_crop_mapping(client, db):
    # crop_potato maps to "potato"; the accepted substring rule also matches
    # "Sweet Potato". Prefix matching would silently drop it, so this test guards
    # the deliberate exception documented in market_service.py.
    db.add(_record(
        "Sweet Potato", "SweetPotatoMandi", date.today().isoformat(),
        modal_price=42.0, min_price=40.0, max_price=45.0,
        state="PerfKpiState", district="PerfKpiDistrict",
    ))
    db.commit()

    response = client.get(
        "/api/v1/market/kpi-summary",
        params={
            "crop_id": "crop_potato",
            "state": "PerfKpiState",
            "district": "PerfKpiDistrict",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["primary"]["modal_price"] == 42.0
    assert body["commodity"] == "potato"


# ---------------------------------------------------------------------------
# PERF-01 remediation: legacy DD/MM/YYYY dates in /market/trend-window
# ---------------------------------------------------------------------------

def _legacy_windowed_expected(db, commodity: str, days: int) -> dict:
    """Reference implementation of the pre-optimisation windowed trend semantics."""
    from backend.app.services.market_ingestion_service import parse_observed_date

    cutoff = (date.today() - timedelta(days=days)).isoformat()
    rows = db.query(MarketRecordModel).filter(MarketRecordModel.commodity == commodity).all()
    buckets: dict = {}
    for row in rows:
        observed = parse_observed_date(row.arrival_date)
        if observed is None or observed < cutoff:
            continue
        buckets.setdefault(observed, []).append(row)

    expected = {}
    for day, records in buckets.items():
        modals = [r.modal_price for r in records if r.modal_price is not None]
        mins = [r.min_price for r in records if r.min_price is not None]
        maxs = [r.max_price for r in records if r.max_price is not None]
        expected[day] = {
            "modal_price": round(sum(modals) / len(modals), 2) if modals else 0.0,
            "min_price": round(min(mins), 2) if mins else 0.0,
            "max_price": round(max(maxs), 2) if maxs else 0.0,
            "arrivals_qtl": round(sum(r.arrivals_qtl or 0 for r in records), 2),
            "record_count": len(records),
        }
    return expected


def test_windowed_trend_keeps_legacy_ddmmyyyy_dates(client, db):
    commodity = "Perf Window Legacy"
    today = date.today()
    db.add_all([
        _record(commodity, "PerfWinA", today.isoformat(),
                modal_price=100.0, arrivals_qtl=1.0),
        _record(commodity, "PerfWinB", (today - timedelta(days=5)).strftime("%d/%m/%Y"),
                modal_price=200.0, arrivals_qtl=2.0),
        _record(commodity, "PerfWinC", (today - timedelta(days=60)).strftime("%d/%m/%Y"),
                modal_price=300.0, arrivals_qtl=3.0),
        _record(commodity, "PerfWinD", (today - timedelta(days=120)).strftime("%d/%m/%Y"),
                modal_price=400.0, arrivals_qtl=4.0),
    ])
    db.commit()

    for days in (7, 30, 90):
        response = client.get(
            "/api/v1/market/trend-window",
            params={"commodity": commodity, "days": days},
        )
        assert response.status_code == 200, response.text
        points = {point["date"]: point for point in response.json()["points"]}
        expected = _legacy_windowed_expected(db, commodity, days)
        assert set(points) == set(expected), (days, points, expected)
        for day, want in expected.items():
            got = points[day]
            assert got["modal_price"] == want["modal_price"]
            assert got["min_price"] == want["min_price"]
            assert got["max_price"] == want["max_price"]
            assert got["arrivals_qtl"] == want["arrivals_qtl"]
            assert got["record_count"] == want["record_count"]

    # The legacy row 5 days ago is inside every window; 60 days is inside 90 only.
    seven = {p["date"] for p in client.get(
        "/api/v1/market/trend-window",
        params={"commodity": commodity, "days": 7},
    ).json()["points"]}
    ninety = {p["date"] for p in client.get(
        "/api/v1/market/trend-window",
        params={"commodity": commodity, "days": 90},
    ).json()["points"]}
    assert (today - timedelta(days=5)).isoformat() in seven
    assert (today - timedelta(days=60)).isoformat() not in seven
    assert (today - timedelta(days=60)).isoformat() in ninety
    assert (today - timedelta(days=120)).isoformat() not in ninety


def test_windowed_trend_merges_mixed_date_formats_for_one_day(client, db):
    commodity = "Perf Window Merge"
    today = date.today()
    db.add_all([
        _record(commodity, "MergeMandi", today.isoformat(),
                modal_price=100.0, min_price=90.0, max_price=110.0, arrivals_qtl=1.0),
        _record(commodity, "MergeMandi", today.strftime("%d/%m/%Y"),
                modal_price=300.0, min_price=250.0, max_price=350.0, arrivals_qtl=2.0),
    ])
    db.commit()

    response = client.get(
        "/api/v1/market/trend-window",
        params={"commodity": commodity, "days": 7},
    )
    assert response.status_code == 200, response.text
    points = response.json()["points"]
    assert len(points) == 1
    point = points[0]
    assert point["date"] == today.isoformat()
    assert point["modal_price"] == 200.0
    assert point["min_price"] == 90.0
    assert point["max_price"] == 350.0
    assert point["arrivals_qtl"] == 3.0
    assert point["record_count"] == 2


# ---------------------------------------------------------------------------
# PERF-01 remediation: case-insensitive multi-word prefix matching
# ---------------------------------------------------------------------------

def test_prefix_match_is_case_insensitive_for_multiword_values(client, db):
    commodity = "Perf Case Commodity"
    other = "Perf Case Other"
    state = "Perf Case State"
    district_alpha = "Perf Case District Alpha"
    district_beta = "Perf Case District Beta"
    market_apmc = "Perf Case Market APMC"
    market_yard = "Perf Case Market Yard"

    db.add_all([
        _record(commodity, market_apmc, "2026-01-01",
                state=state, district=district_alpha),
        _record(commodity, market_yard, "2026-01-01",
                state=state, district=district_beta),
        _record(other, market_apmc, "2026-01-01",
                state=state, district=district_alpha),
    ])
    db.commit()

    def prices(**params):
        response = client.get("/api/v1/market/prices", params=params)
        assert response.status_code == 200, response.text
        return response.json()

    # Commodity: canonical, lowercase and arbitrary mixed case all agree.
    assert prices(commodity=commodity)["total_records"] == 2
    assert prices(commodity=commodity.lower())["total_records"] == 2
    assert prices(commodity="pErF cAsE cOmMoDiTy")["total_records"] == 2

    # State and district filters accept lowercase multi-word input.
    assert prices(commodity=commodity, state=state.lower())["total_records"] == 2
    alpha = prices(commodity=commodity, district=district_alpha.lower())
    assert alpha["total_records"] == 1
    assert alpha["data"][0]["district"] == district_alpha

    # Market filter accepts lowercase, including uppercase acronyms (APMC).
    apmc = prices(commodity=commodity, market=market_apmc.lower())
    assert apmc["total_records"] == 1
    assert apmc["data"][0]["market"] == market_apmc

    # Prefix-only: a leading portion matches both rows, a mid-string fragment matches none.
    assert prices(commodity=commodity, market="perf case market")["total_records"] == 2
    assert prices(commodity=commodity, market="case market")["total_records"] == 0
    assert prices(commodity="case commodity")["total_records"] == 0


# ---------------------------------------------------------------------------
# PERF-01 remediation: pagination notice accuracy
# ---------------------------------------------------------------------------

def test_pagination_notice_only_when_later_rows_exist(client, db):
    commodity = "Perf Notice Commodity"
    db.add_all([
        _record(commodity, f"NoticeMandi{i}", "2026-01-01")
        for i in range(3)
    ])
    db.commit()

    def page(**params):
        response = client.get("/api/v1/market/prices", params=params)
        assert response.status_code == 200, response.text
        return response.json()

    first = page(commodity=commodity, page=1, page_size=2)
    assert first["total_records"] == 3
    assert len(first["data"]) == 2
    assert "Additional matching records" in first["notice"]

    last = page(commodity=commodity, page=2, page_size=2)
    assert last["total_records"] == 3
    assert len(last["data"]) == 1
    assert "Additional matching records" not in last["notice"]

    beyond = page(commodity=commodity, page=9, page_size=2)
    assert beyond["total_records"] == 3
    assert beyond["data"] == []
    assert "Additional matching records" not in beyond["notice"]

    empty = page(commodity="Perf Notice Missing XYZ")
    assert empty["total_records"] == 0
    assert empty["data"] == []
    assert "Additional matching records" not in empty["notice"]
    assert "synthetic or mock" in empty["notice"].lower()
