"""Decision-support evaluation service (Phase F integrated)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from backend.app.services.return_calculator import compute_return


DISCLAIMER = (
    "All figures are ESTIMATES over the inputs you supplied. Missing inputs reduce accuracy. "
    "An industry match is not a confirmed purchase. This is not a profit guarantee."
)


def evaluate_scenarios(
    crop: str,
    quantity_kg: float,
    grade: str,
    current_market_price: float,
    storage_duration_days: int = 0,
    storage_cost_per_day: float = 0.0,
    transport_cost: float = 0.0,
    processing_cost_per_kg: float = 0.0,
    buyer_offer_price: Optional[float] = None,
    processing_yield_factor: float = 0.6,
) -> Dict[str, Any]:
    """Legacy heuristic comparison (kept for backward compatibility)."""
    q = max(0.0, float(quantity_kg))
    price = float(current_market_price)
    scenarios: List[Dict[str, Any]] = []

    gross_imm = q * price
    net_imm = gross_imm - transport_cost
    scenarios.append({
        "name": "Sell now at mandi",
        "assumption": "actual market price",
        "gross_revenue": round(gross_imm, 2),
        "known_costs": round(transport_cost, 2),
        "net_revenue": round(net_imm, 2),
        "unit_price": price,
    })

    storage_cost = storage_cost_per_day * max(0, storage_duration_days)
    stored_price = price
    gross_store = q * stored_price
    net_store = gross_store - transport_cost - storage_cost
    scenarios.append({
        "name": f"Store {storage_duration_days} days then sell",
        "assumption": "user storage cost; no price appreciation assumed",
        "gross_revenue": round(gross_store, 2),
        "known_costs": round(transport_cost + storage_cost, 2),
        "net_revenue": round(net_store, 2),
        "unit_price": round(stored_price, 2),
    })

    if buyer_offer_price is not None:
        gross_buyer = q * buyer_offer_price
        scenarios.append({
            "name": "Sell to institutional buyer",
            "assumption": "user-entered buyer offer price",
            "gross_revenue": round(gross_buyer, 2),
            "known_costs": 0.0,
            "net_revenue": round(gross_buyer, 2),
            "unit_price": buyer_offer_price,
        })

    best = max(scenarios, key=lambda s: s["net_revenue"])
    return {
        "crop": crop,
        "grade": grade,
        "quantity_kg": q,
        "current_market_price": price,
        "scenarios": scenarios,
        "best_scenario": best["name"],
        "notes": [
            "Estimates only — not a profit guarantee.",
            "No price appreciation or processing premium is assumed; values use only supplied inputs.",
            "Missing inputs reduce accuracy.",
        ],
    }


def evaluate_integrated(payload, db=None) -> dict:
    """Integrated 5-option decision support (Phase F)."""
    crop = payload.crop
    q = float(payload.quantity_kg)
    grade = payload.grade

    # --- Resolve mandi price (Phase A integration) ---
    market_price = payload.current_market_price
    market_source = payload.market_price_source
    if market_price is None and getattr(payload, "use_latest_market_price", False) and db is not None:
        try:
            from backend.app.database.models import MarketRecordModel
            from sqlalchemy import desc
            crop_id_hint = "crop_" + str(payload.crop).lower().replace(" ", "_")
            q = db.query(MarketRecordModel).filter(MarketRecordModel.commodity.ilike(f"%{payload.crop}%"))
            if payload.state:
                q = q.filter(MarketRecordModel.state.ilike(f"%{payload.state}%"))
            if payload.district:
                q = q.filter(MarketRecordModel.district.ilike(f"%{payload.district}%"))
            rec = q.order_by(desc(MarketRecordModel.arrival_date)).first()
            if rec is not None and rec.modal_price is not None:
                market_price = round(float(rec.modal_price) / 100.0, 2)
                market_source = f"{rec.market} ({rec.arrival_date}) [{rec.verification_status}]"
        except Exception:
            market_price = None
    if market_price is None:
        market_price = payload.current_market_price

    # --- Resolve B2B industry offer (Phase B integration) ---
    b2b_offer = payload.buyer_offer_price
    industry_matches = []
    if b2b_offer is None and db is not None:
        try:
            from backend.app.services.industries_service import IndustriesService, MatchingService
            from backend.app.schemas.industries import MatchRequest
            crop_id = "crop_" + str(payload.crop).lower().replace(" ", "_")
            match_payload = MatchRequest(
                crop_id=crop_id,
                variety=None,
                grade=payload.grade,
                quantity_kg=payload.quantity_kg,
                state=payload.state,
                district=payload.district,
            )
            matches = IndustriesService.match(db, match_payload)
            industry_matches = matches
            # use the first matched industry's offered price if available
            for m in matches:
                if getattr(m, "offered_price_per_kg", None):
                    b2b_offer = m.offered_price_per_kg
                    break
        except Exception:
            industry_matches = []

    missing: List[str] = []
    options: List[dict] = []
    assumptions: List[str] = []

    # --- Option 1: Mandi sale ---
    mandi_price = market_price
    mandi_status = "available" if mandi_price is not None and mandi_price > 0 else "not_enough_data"
    if mandi_status == "available":
        gross = round(q * float(mandi_price), 2)
        expenses = round(float(payload.transport_cost) + float(payload.handling_cost), 2)
        net = round(gross - expenses, 2)
        options.append({
            "option": "mandi",
            "label": "Sell now at mandi",
            "gross_revenue": gross,
            "total_expenses": expenses,
            "net_return": net,
            "data_status": "available",
            "assumptions": [
                f"Mandi price of {mandi_price:.2f}/kg ({market_source or payload.market_price_source or 'user-entered'}).",
                "Transport and handling costs as entered.",
            ],
            "missing_data": [],
        })
        assumptions.append(f"Mandi sale uses a price of {mandi_price:.2f}/kg.")
    else:
        missing.append("current_market_price (mandi price) for mandi sale")
        options.append({
            "option": "mandi",
            "label": "Sell now at mandi",
            "gross_revenue": None,
            "total_expenses": None,
            "net_return": None,
            "data_status": "not_enough_data",
            "assumptions": [],
            "missing_data": ["current_market_price"],
        })

    # --- Option 2: B2C direct selling ---
    b2c_status = "available"
    b2c_missing: List[str] = []
    b2c_price = payload.b2c_price_per_kg
    b2c_ref = payload.b2c_retail_price_reference_id
    if b2c_price is None and b2c_ref is None:
        b2c_status = "not_enough_data"
        b2c_missing.append("b2c price or retail price reference")
    b2c_result = None
    if b2c_status == "available":
        try:
            from backend.app.services.return_calculator import compute_return
            price = float(b2c_price) if b2c_price is not None else None
            if price is None:
                # reference not resolved here; treat as not available
                b2c_status = "not_enough_data"
                b2c_missing.append("b2c price (reference resolution not performed in this endpoint)")
            else:
                breakdown = compute_return(
                    quantity_kg=q,
                    wastage_pct=payload.b2c_wastage_pct,
                    price_per_kg=price,
                    packaging_cost_per_kg=payload.b2c_packaging_cost_per_kg,
                    fixed_costs=round(payload.b2c_transport_cost_total + payload.b2c_marketing_cost_total, 2),
                    commission_pct=payload.b2c_commission_pct,
                )
                b2c_result = breakdown
        except Exception as exc:
            b2c_status = "not_enough_data"
            b2c_missing.append(str(exc))

    if b2c_status == "available" and b2c_result is not None:
        options.append({
            "option": "b2c",
            "label": "Sell direct to consumers (B2C)",
            "gross_revenue": b2c_result.gross_revenue,
            "total_expenses": b2c_result.total_expenses,
            "net_return": b2c_result.net_return,
            "data_status": "available",
            "assumptions": [
                f"B2C price of {b2c_price:.2f}/kg as entered.",
                f"Sellable quantity {b2c_result.sellable_quantity_kg} kg after wastage.",
            ],
            "missing_data": [],
        })
    else:
        for m in b2c_missing:
            missing.append(m)
        options.append({
            "option": "b2c",
            "label": "Sell direct to consumers (B2C)",
            "gross_revenue": None,
            "total_expenses": None,
            "net_return": None,
            "data_status": "not_enough_data",
            "assumptions": [],
            "missing_data": b2c_missing,
        })

    # --- Option 3: B2B industry sale ---
    b2b_status = "available" if b2b_offer is not None and b2b_offer > 0 else "not_enough_data"
    if b2b_status == "available":
        gross = round(q * float(b2b_offer), 2)
        expenses = round(float(payload.transport_cost) + float(payload.handling_cost), 2)
        net = round(gross - expenses, 2)
        options.append({
            "option": "b2b",
            "label": "Sell to industry / institutional buyer (B2B)",
            "gross_revenue": gross,
            "total_expenses": expenses,
            "net_return": net,
            "data_status": "available",
            "assumptions": [
                f"Buyer offer price of {b2b_offer:.2f}/kg (user-entered or from industry match; not a confirmed purchase).",
                "Transport and handling as entered.",
            ],
            "missing_data": [],
        })
    else:
        missing.append("buyer_offer_price for B2B sale")
        options.append({
            "option": "b2b",
            "label": "Sell to industry / institutional buyer (B2B)",
            "gross_revenue": None,
            "total_expenses": None,
            "net_return": None,
            "data_status": "not_enough_data",
            "assumptions": [],
            "missing_data": ["buyer_offer_price"],
        })

    # --- Option 4: Store and sell later ---
    store_status = "available" if payload.expected_future_price_per_kg is not None else "not_enough_data"
    if store_status == "available":
        storage_expenses = round(float(payload.storage_cost_per_day) * max(0, payload.storage_duration_days) + float(payload.transport_cost) + float(payload.handling_cost), 2)
        saleable = round(q * (1 - float(payload.b2c_wastage_pct or 0) / 100), 4) if False else round(q * (1 - 0 / 100), 4)
        # use wastage 0 for storage unless provided; keep simple
        saleable = round(q, 4)
        wastage = 0.0
        saleable = round(q * (1 - wastage / 100), 4)
        future_gross = round(saleable * float(payload.expected_future_price_per_kg), 2)
        net = round(future_gross - storage_expenses, 2)
        options.append({
            "option": "storage",
            "label": "Store and sell later",
            "gross_revenue": future_gross,
            "total_expenses": storage_expenses,
            "net_return": net,
            "data_status": "available",
            "assumptions": [
                f"Expected future price of {payload.expected_future_price_per_kg:.2f}/kg (user-entered, not a prediction).",
                f"Storage cost {payload.storage_cost_per_day}/day for {payload.storage_duration_days} days.",
            ],
            "missing_data": [],
        })
    else:
        missing.append("expected_future_price_per_kg for storage scenario")
        options.append({
            "option": "storage",
            "label": "Store and sell later",
            "gross_revenue": None,
            "total_expenses": None,
            "net_return": None,
            "data_status": "not_enough_data",
            "assumptions": [],
            "missing_data": ["expected_future_price_per_kg"],
        })

    # --- Option 5: Value addition ---
    va_status = "available" if (payload.processing_conversion_ratio is not None and payload.processing_selling_price_per_kg is not None) else "not_enough_data"
    if va_status == "available":
        try:
            raw_qty = q
            wastage = 0.0
            usable = raw_qty * (1 - wastage / 100)
            finished = round(usable * float(payload.processing_conversion_ratio), 4)
            raw_cost = 0.0
            processing_expenses = round(
                float(payload.processing_cost_per_kg) * q + float(payload.transport_cost) + float(payload.handling_cost), 2
            )
            total_inv = round(raw_cost + processing_expenses, 2)
            gross = round(finished * float(payload.processing_selling_price_per_kg), 2)
            net = round(gross - total_inv, 2)
            options.append({
                "option": "value_addition",
                "label": "Convert into value-added product",
                "gross_revenue": gross,
                "total_expenses": total_inv,
                "net_return": net,
                "data_status": "available",
                "assumptions": [
                    f"Conversion ratio {payload.processing_conversion_ratio} (user-entered, not verified).",
                    f"Selling price {payload.processing_selling_price_per_kg}/kg (user-entered).",
                ],
                "missing_data": [],
            })
        except Exception as exc:
            va_status = "not_enough_data"
            options.append({
                "option": "value_addition",
                "label": "Convert into value-added product",
                "gross_revenue": None,
                "total_expenses": None,
                "net_return": None,
                "data_status": "not_enough_data",
                "assumptions": [],
                "missing_data": [str(exc)],
            })
    else:
        missing.append("processing_conversion_ratio and processing_selling_price_per_kg for value addition")
        options.append({
            "option": "value_addition",
            "label": "Convert into value-added product",
            "gross_revenue": None,
            "total_expenses": None,
            "net_return": None,
            "data_status": "not_enough_data",
            "assumptions": [],
            "missing_data": ["processing_conversion_ratio", "processing_selling_price_per_kg"],
        })

    # --- Recommendation ---
    available = [o for o in options if o["data_status"] == "available" and o.get("net_return") is not None]
    if available:
        best = max(available, key=lambda o: o["net_return"])
        recommendation = best["option"]
        reason = f"{best['label']} shows the highest estimated net return ({best['net_return']}) among available options."
    else:
        recommendation = "none"
        reason = "Not enough data to recommend any option. Provide the missing inputs listed."

    return {
        "crop": crop,
        "grade": grade,
        "quantity_kg": q,
        "options": options,
        "recommendation": recommendation,
        "recommendation_reason": reason,
        "missing_data": missing,
        "assumptions": assumptions + ["All figures are estimates over supplied inputs."],
        "disclaimer": DISCLAIMER,
        "provenance": "ESTIMATE",
    }
