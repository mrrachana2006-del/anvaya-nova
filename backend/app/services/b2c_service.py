"""B2C direct selling: retail references, per-listing plans and net-return estimates.

Nothing in this module invents a price:

* retail references exist only when an administrator records one with a cited source and date;
* a farmer may enter their own observed price, which is labelled USER_ENTERED;
* every calculation is labelled ESTIMATE and carries its assumptions.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.b2c import B2CSellingPlan, RetailPriceReference
from backend.app.database.domain.enums import RetailChannel
from backend.app.database.domain.identity import FarmerProfile
from backend.app.schemas.b2c import (
    CatalogueEntry,
    CatalogueResponse,
    ChannelOut,
    EstimateOut,
    EstimateRequest,
    RetailReferenceCreate,
    RetailReferenceOut,
    SellingPlanOut,
    SellingPlanUpsert,
)
from backend.app.services.return_calculator import CalculationError, compute_return

# --------------------------------------------------------------------------- #
# Fixed channel taxonomy. These are generic descriptions, not fee claims.
# --------------------------------------------------------------------------- #
CHANNELS: List[Dict[str, Any]] = [
    {
        "value": "direct_consumer",
        "label": "Direct to consumers",
        "description": "Sell directly to households, for example at a farm gate, local market stall or a pre-order group.",
        "typical_buyer": "Households",
        "requires_packaging": True,
    },
    {
        "value": "local_retailer",
        "label": "Local retailer / kirana",
        "description": "Supply a neighbourhood shop that resells to households.",
        "typical_buyer": "Neighbourhood shops",
        "requires_packaging": True,
    },
    {
        "value": "supermarket",
        "label": "Supermarket / organised retail",
        "description": "Supply an organised store. Packaging and grading expectations are usually stricter.",
        "typical_buyer": "Supermarket chains",
        "requires_packaging": True,
    },
    {
        "value": "online_marketplace",
        "label": "Online marketplace",
        "description": "List on an online grocery or marketplace platform. Platform fees vary and are not assumed here.",
        "typical_buyer": "Online shoppers",
        "requires_packaging": True,
    },
    {
        "value": "farm_gate",
        "label": "Farm-gate pickup",
        "description": "Consumers or small traders collect at the farm, so transport cost may be nil.",
        "typical_buyer": "Consumers and small traders",
        "requires_packaging": False,
    },
]

CHANNEL_LABELS = {item["value"]: item["label"] for item in CHANNELS}

DISCLAIMER = (
    "This is an estimate for planning only. It is not a market quotation, a guaranteed price, "
    "or a promise that anyone will buy the produce."
)

EMPTY_REFERENCE_NOTE = (
    "No verified retail price reference has been recorded for these filters. The platform does "
    "not generate or estimate retail prices. An administrator can add a reference with a cited "
    "source and observation date, or you can enter your own observed price — it will be labelled "
    "as your input."
)


class B2CNotFoundError(LookupError):
    pass


class B2CInvalidError(ValueError):
    pass


def _iso(value: Any) -> Optional[str]:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _text(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _owned_listing(db: Session, user_id: int, listing_id: int) -> ProduceListing:
    farmer = _farmer(db, user_id)
    if farmer is None:
        raise B2CNotFoundError("Listing not found.")
    listing = (
        db.query(ProduceListing)
        .filter(ProduceListing.id == listing_id, ProduceListing.farmer_id == farmer.id)
        .first()
    )
    if listing is None:
        raise B2CNotFoundError("Listing not found.")
    return listing


def _round(value: Optional[float], places: int = 2) -> Optional[float]:
    if value is None:
        return None
    return round(float(value), places)


class RetailPriceService:
    @staticmethod
    def channels() -> List[ChannelOut]:
        return [ChannelOut(**item) for item in CHANNELS]

    @staticmethod
    def create(
        db: Session, user_id: int, payload: RetailReferenceCreate
    ) -> RetailPriceReference:
        from backend.app.database.models import CropModel

        crop = db.query(CropModel).filter(CropModel.crop_id == payload.crop_id).first()
        if crop is None:
            raise B2CInvalidError(f"Unknown crop '{payload.crop_id}'.")
        if payload.observed_on > date.today():
            raise B2CInvalidError("observed_on cannot be in the future.")

        reference = RetailPriceReference(
            crop_id=payload.crop_id,
            variety=(payload.variety or None),
            grade=payload.grade,
            channel=payload.channel,
            state=payload.state or None,
            district=payload.district or None,
            price_per_kg=payload.price_per_kg,
            currency=payload.currency or "INR",
            source_name=payload.source_name.strip(),
            source_url=payload.source_url or None,
            observed_on=payload.observed_on,
            is_active=True,
            notes=payload.notes,
            created_by_user_id=user_id,
        )
        db.add(reference)
        db.commit()
        db.refresh(reference)
        return reference

    @staticmethod
    def list_active(
        db: Session,
        *,
        crop_id: Optional[str] = None,
        grade: Optional[str] = None,
        channel: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        limit: int = 100,
    ) -> List[RetailPriceReference]:
        query = db.query(RetailPriceReference).filter(RetailPriceReference.is_active.is_(True))
        if crop_id:
            query = query.filter(RetailPriceReference.crop_id == crop_id)
        if grade:
            query = query.filter(RetailPriceReference.grade == grade.upper())
        if channel:
            query = query.filter(RetailPriceReference.channel == channel)
        if state:
            query = query.filter(RetailPriceReference.state.ilike(f"%{state}%"))
        if district:
            query = query.filter(RetailPriceReference.district.ilike(f"%{district}%"))
        return (
            query.order_by(
                RetailPriceReference.observed_on.desc(), RetailPriceReference.id.desc()
            )
            .limit(limit)
            .all()
        )

    @staticmethod
    def get(db: Session, reference_id: int) -> RetailPriceReference:
        reference = (
            db.query(RetailPriceReference)
            .filter(RetailPriceReference.id == reference_id)
            .first()
        )
        if reference is None:
            raise B2CNotFoundError("Retail price reference not found.")
        return reference

    @staticmethod
    def deactivate(db: Session, reference_id: int) -> RetailPriceReference:
        reference = RetailPriceService.get(db, reference_id)
        reference.is_active = False
        db.commit()
        db.refresh(reference)
        return reference

    @staticmethod
    def to_out(reference: RetailPriceReference, crop_name: Optional[str] = None) -> RetailReferenceOut:
        name = crop_name
        if name is None and getattr(reference, "crop", None) is not None:
            name = reference.crop.common_name
        return RetailReferenceOut(
            id=reference.id,
            crop_id=reference.crop_id,
            crop_name=name,
            variety=reference.variety,
            grade=reference.grade,
            channel=_text(reference.channel),
            state=reference.state,
            district=reference.district,
            price_per_kg=float(reference.price_per_kg),
            currency=reference.currency or "INR",
            source_name=reference.source_name,
            source_url=reference.source_url,
            observed_on=_iso(reference.observed_on) or "",
            provenance=_text(reference.provenance),
            is_active=reference.is_active,
            notes=reference.notes,
            created_at=_iso(reference.created_at) or "",
            updated_at=_iso(reference.updated_at) or "",
        )


class SellingPlanService:
    @staticmethod
    def get(db: Session, listing_id: int) -> Optional[B2CSellingPlan]:
        return (
            db.query(B2CSellingPlan)
            .filter(B2CSellingPlan.listing_id == listing_id)
            .first()
        )

    @staticmethod
    def upsert(
        db: Session, user_id: int, listing_id: int, payload: SellingPlanUpsert
    ) -> B2CSellingPlan:
        listing = _owned_listing(db, user_id, listing_id)
        farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
        plan = SellingPlanService.get(db, listing_id)
        if plan is None:
            plan = B2CSellingPlan(
                listing_id=listing.id,
                farmer_id=farmer.id,
                channel=RetailChannel.DIRECT_CONSUMER,
                wastage_pct=0,
                packaging_cost_per_kg=0,
                transport_cost_total=0,
                marketing_cost_total=0,
                labour_cost_total=0,
                other_cost_total=0,
                commission_pct=0,
            )
            db.add(plan)

        provided = payload.model_fields_set
        if "channel" in provided:
            if payload.channel is None:
                raise B2CInvalidError("channel cannot be null.")
            plan.channel = payload.channel
        if "selling_quantity_kg" in provided:
            plan.selling_quantity_kg = payload.selling_quantity_kg
        if "expected_retail_price_per_kg" in provided:
            plan.expected_retail_price_per_kg = payload.expected_retail_price_per_kg
        if "retail_price_reference_id" in provided:
            if payload.retail_price_reference_id is not None:
                reference = RetailPriceService.get(db, payload.retail_price_reference_id)
                if not reference.is_active:
                    raise B2CInvalidError("That retail price reference is no longer active.")
                if reference.crop_id != listing.crop_id:
                    raise B2CInvalidError(
                        "The retail price reference is for a different crop than this listing."
                    )
            plan.retail_price_reference_id = payload.retail_price_reference_id
        if "wastage_pct" in provided:
            plan.wastage_pct = payload.wastage_pct if payload.wastage_pct is not None else 0
        if "packaging_type" in provided:
            plan.packaging_type = payload.packaging_type
        for field in (
            "packaging_cost_per_kg",
            "transport_cost_total",
            "marketing_cost_total",
            "labour_cost_total",
            "other_cost_total",
            "commission_pct",
        ):
            if field in provided:
                value = getattr(payload, field)
                setattr(plan, field, value if value is not None else 0)
        if "notes" in provided:
            plan.notes = payload.notes

        if (
            plan.expected_retail_price_per_kg is not None
            and plan.retail_price_reference_id is not None
        ):
            raise B2CInvalidError(
                "Provide either expected_retail_price_per_kg or retail_price_reference_id, not both."
            )

        db.commit()
        db.refresh(plan)
        return plan

    @staticmethod
    def to_out(plan: B2CSellingPlan) -> SellingPlanOut:
        return SellingPlanOut(
            listing_id=plan.listing_id,
            channel=_text(plan.channel),
            selling_quantity_kg=_round(plan.selling_quantity_kg),
            expected_retail_price_per_kg=_round(plan.expected_retail_price_per_kg),
            retail_price_reference_id=plan.retail_price_reference_id,
            wastage_pct=float(plan.wastage_pct or 0),
            packaging_type=plan.packaging_type,
            packaging_cost_per_kg=float(plan.packaging_cost_per_kg or 0),
            transport_cost_total=float(plan.transport_cost_total or 0),
            marketing_cost_total=float(plan.marketing_cost_total or 0),
            labour_cost_total=float(plan.labour_cost_total or 0),
            other_cost_total=float(plan.other_cost_total or 0),
            commission_pct=float(plan.commission_pct or 0),
            notes=plan.notes,
            updated_at=_iso(plan.updated_at),
        )


class EstimateService:
    @staticmethod
    def estimate(
        db: Session, user_id: int, listing_id: int, overrides: EstimateRequest
    ) -> EstimateOut:
        listing = _owned_listing(db, user_id, listing_id)
        plan = SellingPlanService.get(db, listing_id)

        merged: Dict[str, Any] = {
            "channel": _text(plan.channel) if plan else RetailChannel.DIRECT_CONSUMER.value,
            "selling_quantity_kg": plan.selling_quantity_kg if plan else None,
            "expected_retail_price_per_kg": plan.expected_retail_price_per_kg if plan else None,
            "retail_price_reference_id": plan.retail_price_reference_id if plan else None,
            "wastage_pct": float(plan.wastage_pct or 0) if plan else 0.0,
            "packaging_type": plan.packaging_type if plan else None,
            "packaging_cost_per_kg": float(plan.packaging_cost_per_kg or 0) if plan else 0.0,
            "transport_cost_total": float(plan.transport_cost_total or 0) if plan else 0.0,
            "marketing_cost_total": float(plan.marketing_cost_total or 0) if plan else 0.0,
            "labour_cost_total": float(plan.labour_cost_total or 0) if plan else 0.0,
            "other_cost_total": float(plan.other_cost_total or 0) if plan else 0.0,
            "commission_pct": float(plan.commission_pct or 0) if plan else 0.0,
        }
        for field in overrides.model_fields_set:
            merged[field] = getattr(overrides, field)

        quantity = (
            merged.get("selling_quantity_kg")
            if merged.get("selling_quantity_kg") is not None
            else float(listing.quantity_kg or 0)
        )
        quantity = float(quantity or 0)
        if quantity <= 0:
            raise B2CInvalidError("The listing has no sellable quantity.")

        wastage = float(merged.get("wastage_pct") or 0)
        if not 0 <= wastage < 100:
            raise B2CInvalidError("wastage_pct must be between 0 and less than 100.")

        commission = float(merged.get("commission_pct") or 0)
        if not 0 <= commission < 100:
            raise B2CInvalidError("commission_pct must be between 0 and less than 100.")

        reference: Optional[RetailPriceReference] = None
        reference_id = merged.get("retail_price_reference_id")
        manual_price = merged.get("expected_retail_price_per_kg")
        if reference_id is not None and manual_price is not None:
            raise B2CInvalidError(
                "Provide either expected_retail_price_per_kg or retail_price_reference_id, not both."
            )
        if reference_id is not None:
            reference = RetailPriceService.get(db, int(reference_id))
            if not reference.is_active:
                raise B2CInvalidError("That retail price reference is no longer active.")
            if reference.crop_id != listing.crop_id:
                raise B2CInvalidError(
                    "The retail price reference is for a different crop than this listing."
                )
            price = float(reference.price_per_kg)
        elif manual_price is not None:
            price = float(manual_price)
        else:
            raise B2CInvalidError(
                "No retail price supplied. Select a verified reference or enter your own observed "
                "price before calculating."
            )
        if price <= 0:
            raise B2CInvalidError("The retail price must be greater than zero.")

        packaging_rate = float(merged.get("packaging_cost_per_kg") or 0)
        fixed_costs = round(
            float(merged.get("transport_cost_total") or 0)
            + float(merged.get("marketing_cost_total") or 0)
            + float(merged.get("labour_cost_total") or 0)
            + float(merged.get("other_cost_total") or 0),
            2,
        )
        try:
            breakdown = compute_return(
                quantity_kg=quantity,
                wastage_pct=wastage,
                price_per_kg=price,
                packaging_cost_per_kg=packaging_rate,
                fixed_costs=fixed_costs,
                commission_pct=commission,
            )
        except CalculationError as exc:
            raise B2CInvalidError(str(exc)) from exc

        sellable = breakdown.sellable_quantity_kg
        gross = breakdown.gross_revenue
        packaging_cost = breakdown.packaging_cost
        commission_amount = breakdown.commission_amount
        fixed_costs = breakdown.fixed_costs
        total_expenses = breakdown.total_expenses
        net_return = breakdown.net_return
        net_per_kg = breakdown.net_per_kg
        break_even = breakdown.break_even_price_per_kg

        channel = merged.get("channel") or RetailChannel.DIRECT_CONSUMER.value
        channel_label = CHANNEL_LABELS.get(channel, channel.replace("_", " "))

        if reference is not None:
            price_source = f"Verified retail reference: {reference.source_name}"
            price_provenance = "VERIFIED_REFERENCE"
        else:
            price_source = "Your declared retail price"
            price_provenance = "USER_ENTERED"

        assumptions = [
            "All values are calculated from the figures entered here; nothing is fetched or assumed.",
            (
                f"Sellable quantity = {quantity:.2f} kg less {wastage:.2f}% wastage "
                f"= {sellable:.2f} kg."
            ),
            (
                f"Retail price of {price:.2f} {reference.currency if reference else 'INR'}/kg "
                f"comes from: {price_source}"
                + (f", observed on {_iso(reference.observed_on)}." if reference else ".")
            ),
            f"Packaging is charged at {packaging_rate:.2f}/kg on the sellable quantity.",
            f"Commission of {commission:.2f}% is charged on gross revenue.",
            "Transport, marketing, labour and other costs are treated as fixed for this lot.",
            "No mandi fee, GST, platform fee, or spoilage beyond the stated wastage is assumed.",
        ]
        if net_return < 0:
            assumptions.append(
                "At these inputs the activity returns a loss; the negative figure is shown rather "
                "than hidden."
            )

        return EstimateOut(
            listing_id=listing.id,
            listing_code=listing.listing_code,
            crop_id=listing.crop_id,
            channel=channel,
            channel_label=channel_label,
            quantity_kg=round(quantity, 2),
            wastage_pct=round(wastage, 2),
            sellable_quantity_kg=round(sellable, 2),
            retail_price_per_kg=round(price, 2),
            price_source_label=price_source,
            price_provenance=price_provenance,
            reference_id=reference.id if reference else None,
            reference_source_name=reference.source_name if reference else None,
            reference_observed_on=_iso(reference.observed_on) if reference else None,
            gross_revenue=gross,
            packaging_cost=packaging_cost,
            commission_amount=commission_amount,
            fixed_costs=fixed_costs,
            total_expenses=total_expenses,
            net_return=net_return,
            net_per_kg=net_per_kg,
            break_even_price_per_kg=break_even,
            assumptions=assumptions,
            disclaimer=DISCLAIMER,
        )


class CatalogueService:
    @staticmethod
    def entries(
        db: Session, user_id: int, page: int = 1, page_size: int = 20
    ) -> CatalogueResponse:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return CatalogueResponse(
                total=0,
                page=page,
                page_size=page_size,
                items=[],
                note=EMPTY_REFERENCE_NOTE,
            )

        query = db.query(ProduceListing).filter(
            ProduceListing.farmer_id == farmer.id
        )
        total = query.count()
        listings = (
            query.order_by(ProduceListing.created_at.desc(), ProduceListing.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        items = CatalogueService._build_entries(db, listings)
        note = (
            None
            if total
            else "No produce listings yet. Create a listing before planning a direct sale."
        )
        return CatalogueResponse(
            total=total, page=page, page_size=page_size, items=items, note=note
        )

    @staticmethod
    def _build_entries(
        db: Session, listings: List[ProduceListing]
    ) -> List[CatalogueEntry]:
        """Build catalogue entries with batched reference/plan lookups (no N+1)."""
        from backend.app.database.models import CropModel

        if not listings:
            return []

        crop_ids = {listing.crop_id for listing in listings}
        crop_names = {
            row.crop_id: row.common_name
            for row in db.query(CropModel).filter(CropModel.crop_id.in_(crop_ids)).all()
        }

        # Rank in SQL: top five per (crop, normalised grade) for the exact-grade
        # lookup, plus the crop-level top five used as the no-grade fallback.
        # This bounds the reference read by the number of crops/grades on the
        # page instead of loading every active reference for each crop.
        grade_rank = func.row_number().over(
            partition_by=(
                RetailPriceReference.crop_id,
                func.upper(RetailPriceReference.grade),
            ),
            order_by=(
                RetailPriceReference.observed_on.desc(),
                RetailPriceReference.id.desc(),
            ),
        ).label("grade_rank")
        crop_rank = func.row_number().over(
            partition_by=RetailPriceReference.crop_id,
            order_by=(
                RetailPriceReference.observed_on.desc(),
                RetailPriceReference.id.desc(),
            ),
        ).label("crop_rank")
        ranked = (
            db.query(
                RetailPriceReference.id.label("id"),
                grade_rank,
                crop_rank,
            )
            .filter(
                RetailPriceReference.is_active.is_(True),
                RetailPriceReference.crop_id.in_(crop_ids),
            )
            .subquery()
        )
        references = (
            db.query(RetailPriceReference)
            .filter(
                RetailPriceReference.id.in_(
                    select(ranked.c.id).where(
                        or_(
                            ranked.c.grade_rank <= 5,
                            ranked.c.crop_rank <= 5,
                        )
                    )
                )
            )
            .order_by(
                RetailPriceReference.observed_on.desc(),
                RetailPriceReference.id.desc(),
            )
            .all()
        )
        by_crop: Dict[str, List[RetailPriceReference]] = {}
        by_crop_grade: Dict[Tuple[str, str], List[RetailPriceReference]] = {}
        for reference in references:
            by_crop.setdefault(reference.crop_id, []).append(reference)
            grade_key = (reference.crop_id, (reference.grade or "").upper())
            by_crop_grade.setdefault(grade_key, []).append(reference)

        listing_ids = [listing.id for listing in listings]
        plans = {
            plan.listing_id: plan
            for plan in db.query(B2CSellingPlan)
            .filter(B2CSellingPlan.listing_id.in_(listing_ids))
            .all()
        }

        items: List[CatalogueEntry] = []
        for listing in listings:
            grade = _text(listing.grade).upper()
            if grade:
                references_for_listing = by_crop_grade.get(
                    (listing.crop_id, grade), []
                )[:5]
            else:
                references_for_listing = []
            if not references_for_listing:
                # Fall back to crop-level references so the farmer still sees cited context.
                references_for_listing = by_crop.get(listing.crop_id, [])[:5]
            reference_out = [
                RetailPriceService.to_out(ref, crop_names.get(ref.crop_id))
                for ref in references_for_listing
            ]
            plan = plans.get(listing.id)
            note = None
            if not reference_out:
                note = EMPTY_REFERENCE_NOTE
            items.append(
                CatalogueEntry(
                    listing_id=listing.id,
                    listing_code=listing.listing_code,
                    crop_id=listing.crop_id,
                    crop_name=crop_names.get(listing.crop_id),
                    variety=listing.variety,
                    grade=_text(listing.grade) or None,
                    freshness_score=listing.freshness_score,
                    freshness_label=listing.freshness_label,
                    quantity_kg=float(listing.quantity_kg or 0),
                    asking_price_per_kg=float(listing.asking_price_per_kg)
                    if listing.asking_price_per_kg is not None
                    else None,
                    state=listing.state,
                    district=listing.district,
                    harvest_date=_iso(listing.harvest_date),
                    status=_text(listing.status),
                    references=reference_out,
                    plan=SellingPlanService.to_out(plan) if plan else None,
                    note=note,
                )
            )
        return items

    @staticmethod
    def entry(db: Session, user_id: int, listing_id: int) -> CatalogueEntry:
        listing = _owned_listing(db, user_id, listing_id)
        items = CatalogueService._build_entries(db, [listing])
        if not items:
            raise B2CNotFoundError("Listing not found.")
        return items[0]
