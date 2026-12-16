"""
Post-Harvest Storage, Cold Chain, and Farmer Action Plan Service.
"""
import json
from pathlib import Path
from typing import Optional, Dict, Any, List
from backend.app.config import settings
from backend.app.schemas.post_harvest import (
    PostHarvestProtocolResponse,
    ChillingInjuryDetailResponse,
    FarmerActionPlanRequest,
    FarmerActionPlanResponse,
    ChannelAllocation,
    ValueAdditionEligibility,
)


class PostHarvestService:
    """Service providing verified post-harvest storage protocols and farmer action recommendations."""

    @classmethod
    def _normalize_crop_id(cls, crop_id: str) -> str:
        cid = crop_id.lower().strip()
        if not cid.startswith("crop_"):
            cid = f"crop_{cid}"
        return cid

    @classmethod
    def get_crop_storage_index(cls, crop_id: str):
        from backend.app.schemas.post_harvest import CropStorageIndexResponse

        norm_id = cls._normalize_crop_id(crop_id)
        path = settings.DATA_DIR / "reference" / "post_harvest" / f"{norm_id}.json"
        if not path.is_file():
            return None
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return CropStorageIndexResponse(**data)

    @classmethod
    def list_supported_crops(cls) -> list[str]:
        d = settings.DATA_DIR / "reference" / "post_harvest"
        return sorted(p.stem for p in d.glob("crop_*.json"))

    @classmethod
    def calculate_storage_decision(cls, payload):
        from backend.app.schemas.post_harvest import StorageDecisionRequest, StorageDecisionResponse

        qty = float(payload.quantity_kg)
        current_price = float(payload.current_price_per_kg)
        days = int(payload.storage_duration_days)
        cost_per_day = float(payload.storage_cost_per_day)
        wastage = float(payload.wastage_pct)
        future_price = payload.expected_future_price_per_kg
        transport = float(payload.transport_cost)
        handling = float(payload.handling_cost)

        if not 0 <= wastage < 100:
            raise ValueError("wastage_pct must be between 0 and less than 100.")

        current_gross = round(qty * current_price, 2)
        storage_expenses = round(cost_per_day * days + transport + handling, 2)
        saleable = round(qty * (1 - wastage / 100), 4)
        if saleable <= 0:
            raise ValueError("Wastage leaves no saleable quantity.")

        future_gross = None
        net_return = None
        break_even = None
        difference = None
        if future_price is not None:
            future_gross = round(saleable * float(future_price), 2)
            net_return = round(future_gross - storage_expenses, 2)
            break_even = round(storage_expenses / saleable, 2)
            difference = round(net_return - (current_gross - 0), 2)

        assumptions = [
            f"Current gross revenue of {current_gross:.2f} assumes selling all {qty:.2f} kg now at {current_price:.2f}/kg.",
            f"Storage expenses of {storage_expenses:.2f} include {cost_per_day:.2f}/day for {days} days plus transport and handling.",
            f"Saleable quantity after {wastage:.2f}% wastage is {saleable:.2f} kg.",
        ]
        if future_price is None:
            assumptions.append(
                "No expected future price was supplied, so future revenue, net return and break-even "
                "are not computed. Enter your own expected price to complete the scenario."
            )
            scenario_note = "Scenario incomplete: enter an expected future price to compare storing vs selling now."
        else:
            assumptions.append(
                f"Expected future price of {float(future_price):.2f}/kg was entered by you and is not a prediction."
            )
            if net_return is not None and net_return < 0:
                assumptions.append("Storing returns a loss at these inputs; the negative figure is shown.")
            scenario_note = "Scenario complete: compare net return with selling now."

        return StorageDecisionResponse(
            quantity_kg=round(qty, 2),
            current_gross_revenue=current_gross,
            storage_expenses=storage_expenses,
            saleable_quantity_kg=round(saleable, 4),
            expected_future_gross_revenue=future_gross,
            estimated_net_return=net_return,
            break_even_future_price_per_kg=break_even,
            difference_vs_sell_now=difference,
            scenario_note=scenario_note,
            assumptions=assumptions,
            disclaimer="All figures are ESTIMATES based on your inputs. No future market price is predicted.",
        )
        """Loads and returns post-harvest protocol for a given crop ID if cataloged."""
        norm_id = cls._normalize_crop_id(crop_id)
        post_harvest_dir = settings.DATA_DIR / "reference" / "post_harvest"

        # Map crop_id to protocol files
        file_map = {
            "crop_tomato": post_harvest_dir / "tomato_handling_and_storage.json",
        }

        target_file = file_map.get(norm_id)
        if not target_file or not target_file.is_file():
            return None

        with open(target_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        return PostHarvestProtocolResponse(**data)

    @classmethod
    def get_protocol_for_crop(cls, crop_id: str) -> Optional[PostHarvestProtocolResponse]:
        from backend.app.schemas.post_harvest import PostHarvestProtocolResponse
        norm_id = cls._normalize_crop_id(crop_id)
        post_harvest_dir = settings.DATA_DIR / "reference" / "post_harvest"
        file_map = {
            "crop_tomato": post_harvest_dir / "tomato_handling_and_storage.json",
        }
        target_file = file_map.get(norm_id)
        if not target_file or not target_file.is_file():
            return None
        with open(target_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return PostHarvestProtocolResponse(**data)

    @classmethod
    def get_chilling_injury_details(cls, crop_id: str):
        """Extracts and returns dedicated chilling injury specifications."""
        protocol = cls.get_protocol_for_crop(crop_id)
        if not protocol:
            return None

        ci = protocol.chilling_injury_warnings
        return ChillingInjuryDetailResponse(
            crop_id=protocol.crop_id,
            protocol_id=protocol.protocol_id,
            critical_temperature_threshold_celsius=ci.critical_temperature_threshold_celsius,
            risk_description=ci.risk_description,
            observable_symptoms=ci.observable_symptoms,
            physiological_mechanism=ci.physiological_mechanism,
            irreversibility_warning=ci.irreversibility_warning,
            handling_precautions=protocol.handling_precautions,
            source_name=protocol.source_name,
            source_url=protocol.source_url,
            provenance_type=protocol.provenance_type,
            verification_status=protocol.verification_status,
        )

    @classmethod
    def generate_farmer_action_plan(
        cls, request: FarmerActionPlanRequest
    ) -> FarmerActionPlanResponse:
        """
        Synthesizes an actionable post-harvest routing plan based on farmer lot parameters,
        strictly enforcing FSSAI food safety regulations and ICAR-IIHR storage physics.
        """
        norm_id = cls._normalize_crop_id(request.crop_id)
        grade = request.quality_grade
        freshness = request.freshness_score
        total_kg = request.quantity_kg
        storage_type = request.storage_type or "ambient"
        days_to_market = request.days_to_market if request.days_to_market is not None else 2

        # 1. Determine Channel Allocations & Value Addition Eligibility
        allocations: List[ChannelAllocation] = []
        is_food_eligible = False
        recommended_pathways: List[str] = []
        prohibited_reason: Optional[str] = None
        secondary_inspection_required: bool = False
        veterinary_warning: Optional[str] = None

        if grade == "Reject":
            # 1A. STATUTORY HUMAN FOOD PROHIBITION [STATUTORY_REQUIREMENT]
            # Produce classified as AGMARK Reject or exhibiting active rot/decay is legally prohibited from human food under Section 26 read with Section 3(1)(zz) of the FSS Act, 2006 and FSSAI Regulations 2.3.14 & 2.3.27.
            is_food_eligible = False
            prohibited_reason = (
                "STATUTORY FOOD SAFETY PROHIBITION (HUMAN CONSUMPTION) [STATUTORY_REQUIREMENT]: Produce classified as 'Reject' or "
                "exhibiting active rot, fungal decay, or unwholesome breakdown is legally prohibited from human food processing or "
                "commercial distribution under Section 26 read with Section 3(1)(zz) of the Food Safety and Standards Act, 2006 "
                "and FSSAI Regulations 2.3.14 & 2.3.27. Such produce is unwholesome and unfit for human intake. Segregate lot for "
                "controlled non-feed composting, anaerobic biomethanation, or approved agricultural waste disposal."
            )
            veterinary_warning = (
                "VETERINARY SAFETY ADVISORY (LIVESTOCK FEED PRECAUTION) [VETERINARY_BEST_PRACTICE]: Spoiled, rotten, or mold-infested "
                "tomatoes should NOT be fed to cattle or livestock. While livestock feed is outside FSSAI jurisdiction, veterinary "
                "health research (ICAR-NDRI) demonstrates that fungal colonization (e.g. Alternaria alternata, Rhizopus) produces toxic "
                "mycotoxins (Alternariol, Tenuazonic acid) causing acute rumen acidosis, enteritis, and potential excretion into milk. "
                "Controlled non-feed composting or biomethanation is strongly advised."
            )
            allocations.append(
                ChannelAllocation(
                    channel="composting_discard",
                    channel_display_name="Controlled Non-Feed Bio-Composting & Safe Waste Disposal",
                    percentage=100.0,
                    quantity_kg=round(total_kg, 1),
                    recommended_timing="Immediate segregation within 4 hours",
                    rationale="Statutory food safety rejection for human food: Eliminates cross-contamination of fungal pathogen spores. Precautionary non-feed disposal protects livestock from mycotoxin exposure.",
                )
            )
            primary_rec = "Human food prohibition: Immediate cull segregation and conversion to controlled non-feed organic compost or biomethanation."

        elif freshness < 50.0:
            # 1B. PROJECT-DEFINED EXPERIMENTAL FRESHNESS THRESHOLD [PROJECT_EXPERIMENTAL_THRESHOLD]
            # Freshness score below 50.0% is an ANVAYA NOVA empirical heuristic indicating severe physiological breakdown.
            is_food_eligible = False
            prohibited_reason = (
                "QUALITY THRESHOLD DISQUALIFICATION [PROJECT_EXPERIMENTAL_THRESHOLD]: Freshness score "
                f"({freshness:.1f}%) is below the ANVAYA NOVA project-defined experimental threshold of 50.0%. "
                "While not a statutory FSSAI defect designation, advanced physiological breakdown and tissue softening "
                "make the lot unviable for standard value addition. In accordance with platform risk-minimization protocol, "
                "this lot is disqualified from human food processing and routed to non-feed composting or biomethanation."
            )
            veterinary_warning = (
                "VETERINARY PRECAUTIONARY NOTICE [PROJECT_EXPERIMENTAL_THRESHOLD]: Highly degraded produce with low "
                "freshness scores is vulnerable to opportunistic mycotoxin development and should not be fed to livestock "
                "as primary ration. Controlled composting or bio-energy conversion is recommended."
            )
            allocations.append(
                ChannelAllocation(
                    channel="composting_discard",
                    channel_display_name="Controlled Non-Feed Bio-Composting & Safe Waste Disposal",
                    percentage=100.0,
                    quantity_kg=round(total_kg, 1),
                    recommended_timing="Immediate segregation within 4 hours",
                    rationale="Advanced physiological senescence disqualifies lot under project experimental threshold (<50% freshness). Routed to composting.",
                )
            )
            primary_rec = "Project experimental threshold (<50% freshness): Segregate and route to controlled non-feed composting or biomethanation due to advanced senescence."

        elif grade == "A":
            is_food_eligible = True
            recommended_pathways = ["Puree", "Paste", "Ketchup", "Sun-Dried Slices"]
            mandi_pct = 80.0
            cold_pct = 20.0
            allocations.append(
                ChannelAllocation(
                    channel="fresh_mandi",
                    channel_display_name="Direct APMC Mandi / Premium Retail Dispatch",
                    percentage=mandi_pct,
                    quantity_kg=round(total_kg * (mandi_pct / 100.0), 1),
                    recommended_timing="Dispatch within 24 hours (early morning auction)",
                    rationale="Grade A produce commands maximum market realization in fresh table consumption channels.",
                )
            )
            allocations.append(
                ChannelAllocation(
                    channel="cold_storage_holding",
                    channel_display_name="Cold Storage Buffer (12.5°C – 13.5°C)",
                    percentage=cold_pct,
                    quantity_kg=round(total_kg * (cold_pct / 100.0), 1),
                    recommended_timing=f"Hold for 3 to {min(14, max(5, days_to_market + 4))} days",
                    rationale="Buffer reserve to hedge against daily arrival price slumps at local mandi.",
                )
            )
            primary_rec = "Priority direct commercial dispatch for fresh consumption with 20% packhouse buffer holding."

        elif grade == "B":
            is_food_eligible = True
            recommended_pathways = ["Puree", "Ketchup", "Paste"]
            mandi_pct = 65.0
            va_pct = 25.0
            cold_pct = 10.0
            allocations.append(
                ChannelAllocation(
                    channel="fresh_mandi",
                    channel_display_name="Wholesale Mandi Liquidation",
                    percentage=mandi_pct,
                    quantity_kg=round(total_kg * (mandi_pct / 100.0), 1),
                    recommended_timing="Sell within 24–36 hours",
                    rationale="Sound commercial fruit suitable for rapid wholesale distribution.",
                )
            )
            allocations.append(
                ChannelAllocation(
                    channel="value_addition",
                    channel_display_name="Farm-Gate / FPO Value Addition (Puree/Ketchup)",
                    percentage=va_pct,
                    quantity_kg=round(total_kg * (va_pct / 100.0), 1),
                    recommended_timing="Process within 48 hours",
                    rationale="High pulp recovery; converting minor cosmetic defect fruit captures 35-50% value uplift.",
                )
            )
            allocations.append(
                ChannelAllocation(
                    channel="cold_storage_holding",
                    channel_display_name="Controlled Cool Buffer",
                    percentage=cold_pct,
                    quantity_kg=round(total_kg * (cold_pct / 100.0), 1),
                    recommended_timing="Hold max 5 days",
                    rationale="Prevents accelerated softening before secondary processing.",
                )
            )
            primary_rec = "Balanced distribution: 65% wholesale fresh sale, 25% value-addition processing, 10% buffering."

        else:  # Grade C
            secondary_inspection_required = True
            is_food_eligible = True
            recommended_pathways = ["Tomato Puree", "Industrial Paste"]
            va_pct = 70.0
            mandi_pct = 20.0
            cull_pct = 10.0
            allocations.append(
                ChannelAllocation(
                    channel="value_addition",
                    channel_display_name="Pulping & Puree (Subject to Secondary Soundness Sorting)",
                    percentage=va_pct,
                    quantity_kg=round(total_kg * (va_pct / 100.0), 1),
                    recommended_timing="Sort, wash, and process within 24–48 hours",
                    rationale="Conditionally eligible: Grade C sound tomatoes with superficial blemishes yield high-quality puree meeting FSSAI ≥9.0° Brix ONLY IF secondary sorting eliminates weeping cracks or fungal lesions.",
                )
            )
            allocations.append(
                ChannelAllocation(
                    channel="fresh_mandi",
                    channel_display_name="Local Spot Market Quick Sale",
                    percentage=mandi_pct,
                    quantity_kg=round(total_kg * (mandi_pct / 100.0), 1),
                    recommended_timing="Sell same day (spot clearance)",
                    rationale="Clear cosmetic defect fruit at local roadside or village haat without transport overhead.",
                )
            )
            allocations.append(
                ChannelAllocation(
                    channel="composting_discard",
                    channel_display_name="Trimming & Sorting Cull (Non-Feed Composting)",
                    percentage=cull_pct,
                    quantity_kg=round(total_kg * (cull_pct / 100.0), 1),
                    recommended_timing="Immediate segregation",
                    rationale="Remove sunscald or damaged weeping portions during packhouse sorting.",
                )
            )
            primary_rec = "Conditional value-addition: Direct 70% to puree processing following mandatory packhouse defect sorting and washing."

        # 2. Storage Directives
        storage_directives = [
            "Maintain storage chamber strictly between 12.0°C and 14.0°C. Never allow ambient temperature to drop below 10.0°C to prevent chilling injury.",
            "Maintain 85% to 90% relative humidity. Use fine misting or wet gunny curtains if operating in dry ambient packhouses.",
            "Stack fruit in rigid plastic crates (CFB/HDPE) no more than 2 to 3 layers deep. Do not use overfilled gunny sacks.",
            "Pre-cool harvested crates within 4 hours using shaded forced-air ventilation to remove field heat.",
            "Do not co-store green/turning tomatoes with high-ethylene fruits (ripe bananas, apples) unless intentional ripening is required.",
        ]

        # 3. Loss Reduction Checkpoints
        loss_reduction = [
            "Early morning harvest: Conclude all picking before 10:00 AM to minimize solar pulp temperature.",
            "Smooth handling: Prevent drops >30 cm into collection baskets to eliminate internal bruising.",
            "Sanitized water wash: If cleaning fruit, maintain wash water 2–5°C warmer than fruit pulp with 100–150 ppm NaOCl.",
            "Transit cushioning: Line truck bed with corrugated rubber mats and maintain secure crate tie-downs.",
            "Ventilated transport: Cover open trailers with reflective mesh tarpaulins allowing continuous air exchange.",
        ]

        return FarmerActionPlanResponse(
            crop_id=norm_id,
            lot_id=request.lot_id,
            input_summary={
                "quantity_kg": total_kg,
                "freshness_score": freshness,
                "quality_grade": grade,
                "storage_type": storage_type,
                "days_to_market": days_to_market,
            },
            primary_recommendation=primary_rec,
            channel_allocations=allocations,
            storage_directives=storage_directives,
            value_addition_eligibility=ValueAdditionEligibility(
                is_eligible_for_human_food=is_food_eligible,
                recommended_pathways=recommended_pathways,
                secondary_inspection_required=secondary_inspection_required,
                prohibited_reason=prohibited_reason,
                veterinary_safety_warning=veterinary_warning,
                disclaimer="Physical suitability and project risk triage: RGB computer vision image analysis does not detect microbiological pathogens, bacterial toxins, or chemical residue levels, and does not certify statutory food safety under FSSAI.",
            ),
            loss_reduction_checkpoints=loss_reduction,
            food_safety_notice="STATUTORY FOOD SAFETY ADVISORY: Rotten, decayed, or unwholesome fruit is prohibited from human food processing lines under Section 26 read with Section 3(1)(zz) of the Food Safety and Standards Act, 2006 and FSSAI Regulations 2.3.14 / 2.3.27.",
            scientific_disclaimer="SCIENTIFIC LIMITATION NOTICE: Shelf-life duration and loss metrics represent research benchmarks from ICAR-IIHR and CSIR-CFTRI. Actual post-harvest longevity requires continuous empirical temperature and humidity telemetry data logging.",
            provenance_type="AI_PREDICTION" if freshness > 0 else "USER_ENTERED_DATA",
            verification_status="VERIFIED_RESEARCH",
        )
    @classmethod
    def _record_code(cls) -> str:
        import uuid
        return f"STR-{uuid.uuid4().hex[:10].upper()}"

    @classmethod
    def create_storage_record(cls, db, user_id, payload):
        from backend.app.database.domain import FarmerStorageRecord, StorageInspection
        from backend.app.schemas.post_harvest import StorageRecordCreate, StorageRecordOut
        import datetime as _dt

        # resolve farmer profile
        from backend.app.database.domain import FarmerProfile
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        if farmer is None:
            raise ValueError("Farmer profile not found.")

        # validate crop
        from backend.app.database.models import CropModel
        crop = db.query(CropModel).filter(CropModel.crop_id == payload.crop_id).first()
        if crop is None:
            raise ValueError(f"Unknown crop '{payload.crop_id}'.")

        # validate listing ownership if provided
        if payload.listing_id is not None:
            from backend.app.database.domain import ProduceListing
            listing = db.query(ProduceListing).filter(ProduceListing.id == payload.listing_id).first()
            if listing is None or listing.farmer_id != farmer.id:
                raise ValueError("Listing not found or not owned by you.")

        record = FarmerStorageRecord(
            record_code=cls._record_code(),
            farmer_id=farmer.id,
            listing_id=payload.listing_id,
            crop_id=payload.crop_id,
            variety=payload.variety,
            quantity_kg=payload.quantity_kg,
            harvest_date=payload.harvest_date,
            storage_start_date=payload.storage_start_date,
            storage_facility=payload.storage_facility,
            storage_type=payload.storage_type,
            observed_temperature_c=payload.observed_temperature_c,
            observed_rh_pct=payload.observed_rh_pct,
            notes=payload.notes,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @classmethod
    def list_storage_records(cls, db, user_id, page: int = 1, page_size: int = 20):
        from backend.app.database.domain import FarmerProfile, FarmerStorageRecord
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        if farmer is None:
            return 0, []
        query = db.query(FarmerStorageRecord).filter(
            FarmerStorageRecord.farmer_id == farmer.id
        )
        total = query.count()
        items = (
            query.order_by(FarmerStorageRecord.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @classmethod
    def get_storage_record(cls, db, user_id, record_id):
        from backend.app.database.domain import FarmerProfile, FarmerStorageRecord
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        if farmer is None:
            return None
        return db.query(FarmerStorageRecord).filter(FarmerStorageRecord.id == record_id, FarmerStorageRecord.farmer_id == farmer.id).first()

    @classmethod
    def add_inspection(cls, db, user_id, record_id, payload):
        from backend.app.database.domain import FarmerProfile, FarmerStorageRecord, StorageInspection
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        if farmer is None:
            raise ValueError("Farmer profile not found.")
        record = db.query(FarmerStorageRecord).filter(FarmerStorageRecord.id == record_id, FarmerStorageRecord.farmer_id == farmer.id).first()
        if record is None:
            raise ValueError("Storage record not found.")
        insp = StorageInspection(
            record_id=record.id,
            inspection_date=payload.inspection_date,
            observed_quality=payload.observed_quality,
            damaged_quantity_kg=payload.damaged_quantity_kg,
            remaining_quantity_kg=payload.remaining_quantity_kg,
            notes=payload.notes,
        )
        db.add(insp)
        # update record remaining/damaged if provided
        if payload.remaining_quantity_kg is not None:
            record.remaining_quantity_kg = payload.remaining_quantity_kg
        if payload.damaged_quantity_kg is not None:
            record.damaged_quantity_kg = payload.damaged_quantity_kg
        db.commit()
        db.refresh(insp)
        return insp
