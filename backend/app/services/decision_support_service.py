"""Phase 4 advisory service â€” composes existing services without duplicating logic."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import FarmerStorageRecord, QualityAnalysis
from backend.app.database.domain.enums import DataOrigin, VerificationStatus
from backend.app.database.domain.identity import Industry, IndustryRequirement
from backend.app.schemas.industries import MatchRequest
from backend.app.services.crop_knowledge_service import CropKnowledgeService
from backend.app.services.industries_service import MatchingService
from backend.app.services.market_service import MarketService
from backend.app.services.value_addition_service import ValueAdditionService

PENDING = "PENDING_VERIFICATION"

DISCLAIMER = (
    "Information is shown only when supported by a verified source. Pending fields contain no "
    "invented values. Estimates are calculations over farmer-entered inputs, not guaranteed returns."
)


class DecisionSupportService:
    @staticmethod
    def _knowledge(crop_id: str) -> Optional[dict]:
        return CropKnowledgeService.load(crop_id)

    @staticmethod
    def storage_advisor(db: Session, crop_id: str, farmer_id: Optional[int] = None) -> dict:
        data = DecisionSupportService._knowledge(crop_id)
        if data is None:
            raise LookupError(f"No knowledge record for crop '{crop_id}'.")
        storage = data.get("storage", {})
        numerical = storage.get("numerical_parameters") or []
        pending = []
        has_temperature = storage.get("temperature_c") is not None or any(
            str(p.get("parameter", "")).lower() == "temperature" for p in numerical
        )
        has_humidity = storage.get("relative_humidity_pct") is not None or any(
            "humidity" in str(p.get("parameter", "")).lower() for p in numerical
        )
        for field, present in (
            ("temperature_c", has_temperature),
            ("relative_humidity_pct", has_humidity),
            ("storage_duration_days", storage.get("storage_duration_days") not in (None, "")),
            ("ventilation", storage.get("ventilation") not in (None, "", [], {})),
            ("packaging", storage.get("packaging") not in (None, "", [], {})),
        ):
            if not present:
                pending.append(field)
        records = []
        if farmer_id is not None:
            rows = db.query(FarmerStorageRecord).filter(
                FarmerStorageRecord.farmer_id == farmer_id,
                FarmerStorageRecord.crop_id == crop_id,
            ).order_by(FarmerStorageRecord.id.desc()).limit(10).all()
            records = [
                {
                    "id": r.id,
                    "record_code": r.record_code,
                    "quantity_kg": float(r.quantity_kg),
                    "storage_start_date": r.storage_start_date.isoformat(),
                    "storage_facility": r.storage_facility,
                    "status": r.status,
                    "observations_are_user_entered": True,
                }
                for r in rows
            ]
        return {
            "crop_id": crop_id,
            "crop_name": data.get("common_name"),
            "verification_status": storage.get("verification_status", PENDING),
            "temperature_parameters": storage.get("numerical_parameters", []),
            "relative_humidity_percent": storage.get("relative_humidity_pct"),
            "storage_duration_days": storage.get("storage_duration_days"),
            "handling_precautions": storage.get("risks", []),
            "risks": storage.get("risks", []),
            "farmer_records": records,
            "pending_fields": pending,
            "sources": storage.get("sources", []),
            "disclaimer": DISCLAIMER,
        }

    @staticmethod
    def harvesting_advisor(crop_id: str) -> dict:
        data = DecisionSupportService._knowledge(crop_id)
        if data is None:
            raise LookupError(f"No knowledge record for crop '{crop_id}'.")
        h = data.get("harvesting", {})
        pending = [k for k, v in (
            ("maturity_indicators", h.get("maturity_indicators")),
            ("methods", h.get("methods")),
            ("precautions", h.get("precautions")),
            ("initial_handling", h.get("initial_handling")),
        ) if not v]
        return {
            "crop_id": crop_id,
            "crop_name": data.get("common_name"),
            "verification_status": h.get("verification_status", PENDING),
            "maturity_indicators": h.get("maturity_indicators", []),
            "methods": h.get("methods", []),
            "precautions": h.get("precautions", []),
            "initial_handling": h.get("initial_handling", []),
            "pending_fields": pending,
            "sources": h.get("sources", []),
            "disclaimer": DISCLAIMER,
        }

    @staticmethod
    def quality_decision(db: Session, farmer_id: Optional[int], analysis_id: Optional[int], crop_id: str) -> dict:
        analysis = None
        if analysis_id is not None:
            analysis = db.query(QualityAnalysis).filter(
                QualityAnalysis.id == analysis_id,
                QualityAnalysis.farmer_id == farmer_id,
                QualityAnalysis.crop_id == crop_id,
            ).first()
            if analysis is None:
                raise LookupError("Quality analysis not found or not owned by you.")
        elif farmer_id is not None:
            # Latest owned analysis for this crop. The explicit-id path above is still
            # validated for ownership and crop so one crop's analysis cannot be reused
            # as another crop's grade evidence.
            analysis = (
                db.query(QualityAnalysis)
                .filter(
                    QualityAnalysis.farmer_id == farmer_id,
                    QualityAnalysis.crop_id == crop_id,
                )
                .order_by(QualityAnalysis.created_at.desc(), QualityAnalysis.id.desc())
                .first()
            )
        counts = {}
        source = None
        if analysis is not None:
            counts = {
                "A": analysis.grade_a_count or 0,
                "B": analysis.grade_b_count or 0,
                "C": analysis.grade_c_count or 0,
                "reject": analysis.reject_count or 0,
            }
            source = str(analysis.source)
        ai_source = source and "ai" in source.lower()
        grade_label = "Experimental AI grade (tomato pilot)" if ai_source else (
            "Farmer-declared grade" if source else "No grade available"
        )
        advice = []
        if counts:
            advice.append(f"Grade A: {counts['A']}, B: {counts['B']}, C: {counts['C']}, Reject: {counts['reject']}.")
            if ai_source:
                advice.append("Experimental computer-vision grade â€” not AGMARK certification.")
            advice.append("Sort out damaged/reject produce before storage or sale.")
            advice.append("Only the tomato pilot has validated AI grading; other crops rely on declared grades.")
        else:
            advice.append("No quality analysis available. Provide an analysis or a declared grade for tailored advice.")
        return {
            "analysis_id": analysis.id if analysis else None,
            "analysis_code": analysis.analysis_code if analysis else None,
            "crop_id": crop_id,
            "source": source,
            "grade_counts": counts,
            "grade_source_label": grade_label,
            "external_quality_note": "Visible external attributes may be assessed by RGB imaging in the tomato pilot.",
            "internal_quality_note": "RGB images cannot determine internal defects, Brix, firmness, chemical residues, microbial contamination or food safety.",
            "advice": advice,
            "provenance": "ESTIMATE",
        }

    @staticmethod
    def value_addition_advisor(crop_id: str) -> dict:
        data = DecisionSupportService._knowledge(crop_id)
        if data is None:
            raise LookupError(f"No knowledge record for crop '{crop_id}'.")
        va = data.get("value_addition", {})
        products = []
        for p in va.get("products", []):
            products.append({
                "product_name": p.get("product_name"),
                "verification_status": p.get("verification_status", PENDING),
                "raw_material_requirements": p.get("raw_material_requirements", []),
                "processing_steps": p.get("processing_steps", []),
                "equipment": p.get("equipment", []),
                "packaging": p.get("packaging", []),
                "storage": p.get("storage", []),
                "food_safety_considerations": p.get("food_safety_considerations", []),
                "industry_categories": p.get("industry_categories", []),
                "conversion_ratio": p.get("conversion_ratio"),
                "processing_cost": p.get("processing_cost"),
                "sources": p.get("sources", []),
            })
        no_data = [k for k in ("conversion_ratio", "processing_cost", "processing_steps", "equipment")
                   if not any(p.get(k) for p in products)]
        return {
            "crop_id": crop_id,
            "crop_name": data.get("common_name"),
            "verification_status": va.get("verification_status", PENDING),
            "products": products,
            "pending_fields": no_data,
            "calculator_available": True,
            "disclaimer": DISCLAIMER,
        }

    @staticmethod
    def industry_advisor(db: Session, crop_id: str, farmer_id: Optional[int] = None) -> dict:
        # Count in SQL instead of materialising every industry and requirement row.
        verified_query = db.query(Industry).filter(
            Industry.verification == VerificationStatus.VERIFIED,
            Industry.is_active.is_(True),
            Industry.data_origin != DataOrigin.DEMONSTRATION,
        )
        verified_count = int(verified_query.count())
        demo_count = int(
            db.query(Industry)
            .filter(Industry.data_origin == DataOrigin.DEMONSTRATION)
            .count()
        )
        today = date.today()
        requirements_count = int(
            db.query(func.count(IndustryRequirement.id))
            .join(Industry, Industry.id == IndustryRequirement.industry_id)
            .filter(
                Industry.verification == VerificationStatus.VERIFIED,
                Industry.is_active.is_(True),
                Industry.data_origin != DataOrigin.DEMONSTRATION,
                IndustryRequirement.crop_id == crop_id,
                IndustryRequirement.is_active.is_(True),
                or_(
                    IndustryRequirement.valid_from.is_(None),
                    IndustryRequirement.valid_from <= today,
                ),
                or_(
                    IndustryRequirement.valid_to.is_(None),
                    IndustryRequirement.valid_to >= today,
                ),
            )
            .scalar()
            or 0
        )
        matches = []
        matching_failed = False
        if verified_count and requirements_count:
            try:
                result = MatchingService.match(db, MatchRequest(crop_id=crop_id))
                for m in result:
                    # Defense in depth: the matching service already filters verified
                    # industries, but demonstration records must never surface as buyers.
                    if getattr(m, "verification", None) != "verified":
                        continue
                    if getattr(m, "data_origin", None) == "demonstration":
                        continue
                    # "not_matched" is an explicit incompatibility, not an opportunity.
                    if getattr(m, "match_status", None) not in ("matched", "partial"):
                        continue
                    matches.append({
                        "industry_name": getattr(m, "industry_name", None),
                        "requirement_id": getattr(m, "requirement_id", None),
                        "match_status": getattr(m, "match_status", None),
                        "match_score": getattr(m, "match_score", None),
                        "missing_information": getattr(m, "missing_information", []),
                        "verification": getattr(m, "verification", None),
                        "data_origin": getattr(m, "data_origin", None),
                        "state": getattr(m, "state", None),
                        "district": getattr(m, "district", None),
                    })
                matches = matches[:10]
            except Exception:
                matching_failed = True
                matches = []
        if not verified_count:
            message = "No verified industries or procurement requirements are currently available."
        elif not requirements_count:
            message = "Verified industries exist but have no active procurement requirements for this crop."
        elif matching_failed:
            message = "Matching could not be completed, so no procurement opportunities are shown."
        elif not matches:
            message = "Verified requirements exist for this crop, but none match the available lot information."
        else:
            message = (
                f"{len(matches)} verified industry requirement match(es) found. "
                "Review missing information; a match is not a purchase."
            )
        return {
            "crop_id": crop_id,
            "verified_industry_count": verified_count,
            "demonstration_industry_count": demo_count,
            "active_requirements_count": requirements_count,
            "matches": matches,
            "message": message,
            "disclaimer": "A match is not a purchase. Demonstration records are never shown as verified businesses.",
        }

    @staticmethod
    def profit_comparison(
        db: Session, crop_id: str, quantity_kg: float, state: Optional[str] = None,
        storage_cost_total: Optional[float] = None, handling_cost_total: float = 0.0,
        packaging_cost_total: float = 0.0, processing_cost_total: Optional[float] = None,
        expected_future_price_per_kg: Optional[float] = None,
        conversion_ratio: Optional[float] = None,
        value_addition_selling_price_per_kg: Optional[float] = None,
        transport_cost_total: Optional[float] = None,
    ) -> dict:
        if DecisionSupportService._knowledge(crop_id) is None:
            raise LookupError(f"No knowledge record for crop '{crop_id}'.")
        missing = []
        # AGMARKNET modal prices are published in INR per quintal (1 quintal = 100 kg).
        # Every comparison below is computed in INR per kg, so convert once, explicitly.
        QUINTAL_KG = 100.0
        transport = 0.0 if transport_cost_total is None else transport_cost_total
        if transport_cost_total is None:
            missing.append("transport_cost_total")
        try:
            kpi = MarketService.get_kpi_summary(db, crop_id, state)
            # get_kpi_summary returns a Pydantic model; support attribute access only through
            # the documented shape so a schema change fails loudly instead of fabricating a price.
            primary = kpi.primary
            modal = primary.modal_price
            observation_date = kpi.observation_date
            market_context = {
                "market": primary.market,
                "district": primary.district,
                "state": primary.state,
                "source_name": primary.source_name,
            }
        except (LookupError, ValueError, AttributeError):
            modal = None
            observation_date = None
            market_context = {}
            missing.append("current_verified_mandi_price")

        raw = {"status": "ESTIMATED" if modal else "INSUFFICIENT_DATA"}
        if modal:
            modal_per_kg = modal / QUINTAL_KG
            raw.update({
                "market_modal_price_per_quintal": round(modal, 2),
                "price_per_kg": round(modal_per_kg, 2),
                "gross_revenue": round(quantity_kg * modal_per_kg, 2),
                "expenses": round(transport + handling_cost_total + packaging_cost_total, 2),
                "estimated_net": round(
                    quantity_kg * modal_per_kg - transport - handling_cost_total - packaging_cost_total, 2
                ),
                "price_basis": "Observed AGMARKNET modal price converted from INR/quintal to INR/kg.",
                "market_context": market_context,
            })

        storage = {"status": "INSUFFICIENT_DATA"}
        # A storage comparison is only meaningful when both the future price and the
        # storage cost are explicitly supplied. An omitted cost is unknown, not zero.
        if expected_future_price_per_kg is not None and storage_cost_total is not None:
            gross = round(quantity_kg * expected_future_price_per_kg, 2)
            expenses = round(transport + storage_cost_total + handling_cost_total + packaging_cost_total, 2)
            storage = {
                "status": "ESTIMATED",
                "gross_revenue": gross,
                "expenses": expenses,
                "estimated_net": round(gross - expenses, 2),
                "expected_future_price_per_kg": expected_future_price_per_kg,
                "assumption": "Farmer-entered expected price and storage cost; not a prediction.",
            }
        else:
            if expected_future_price_per_kg is None:
                missing.append("expected_future_price_per_kg")
            if storage_cost_total is None:
                missing.append("storage_cost_total")

        va = {"status": "INSUFFICIENT_DATA"}
        # Processing cost is required for a value-addition net figure; omitted cost is
        # reported as missing rather than silently treated as zero.
        if (
            conversion_ratio is not None
            and value_addition_selling_price_per_kg is not None
            and processing_cost_total is not None
        ):
            finished = round(quantity_kg * conversion_ratio, 4)
            if finished > 0:
                gross = round(finished * value_addition_selling_price_per_kg, 2)
                expenses = round(
                    transport + processing_cost_total + packaging_cost_total + handling_cost_total, 2
                )
                va = {
                    "status": "ESTIMATED",
                    "finished_quantity_kg": finished,
                    "gross_revenue": gross,
                    "expenses": expenses,
                    "estimated_net": round(gross - expenses, 2),
                    "conversion_ratio": conversion_ratio,
                    "selling_price_per_kg": value_addition_selling_price_per_kg,
                    "assumption": "Farmer-entered ratio, price and processing cost; not verified.",
                }
        else:
            if conversion_ratio is None or value_addition_selling_price_per_kg is None:
                missing.append("conversion_ratio_and_value_addition_selling_price")
            if processing_cost_total is None:
                missing.append("processing_cost_total")

        return {
            "crop_id": crop_id,
            "quantity_kg": quantity_kg,
            "observation_date": observation_date,
            "unit": "INR",
            "price_basis": (
                "Market prices are observed in INR/quintal and converted to INR/kg for all "
                "comparisons (1 quintal = 100 kg)."
            ),
            "raw_sale": raw,
            "storage": storage,
            "value_addition": va,
            "missing_information": missing,
            "disclaimer": (
                "Gross revenue and estimated net are not the same. Net figures exclude unlisted costs "
                "and are not guaranteed profit. No processing cost, conversion ratio or future price "
                "was invented."
            ),
        }
