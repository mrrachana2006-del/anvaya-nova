"""B2B-versus-B2C comparison (Phase D).

The comparison is computed, never stored. It reads the caller's own listing for crop, quantity,
grade and location defaults, validates any cited retail reference, and then runs the same return
arithmetic that the B2C estimate uses.

Honesty rules:

* the B2B price is always the farmer's own figure — no reference or mandi price is accepted;
* the B2C price is either the farmer's figure or a cited retail reference;
* the result names the route with the higher calculated net return and explicitly says this is
  arithmetic, not a recommendation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.b2c import RetailPriceReference
from backend.app.schemas.b2c import (
    B2BComparisonInput,
    B2CComparisonInput,
    ComparisonDifferenceOut,
    ComparisonOut,
    ComparisonRequest,
    ComparisonSideOut,
)
from backend.app.services.b2c_service import (
    DISCLAIMER,
    B2CInvalidError,
    B2CNotFoundError,
    RetailPriceService,
    _iso,
    _owned_listing,
    _text,
)
from backend.app.services.return_calculator import (
    CalculationError,
    ReturnBreakdown,
    compute_return,
)

B2B_LABEL = "B2B — bulk / institutional buyer"
B2C_LABEL = "B2C — direct to consumer"

ROUTE_LABELS = {
    "b2b": B2B_LABEL,
    "b2c": B2C_LABEL,
}


@dataclass(frozen=True)
class _Context:
    crop_id: str
    crop_name: Optional[str]
    grade: Optional[str]
    state: Optional[str]
    district: Optional[str]
    quantity_kg: float
    listing: Optional[ProduceListing]


def _normalise_grade(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip().upper()
    return cleaned or None


def _fixed_costs(payload: B2BComparisonInput | B2CComparisonInput) -> float:
    return round(
        float(payload.transport_cost_total)
        + float(payload.marketing_cost_total)
        + float(payload.labour_cost_total)
        + float(payload.other_cost_total),
        2,
    )


def _resolve_context(db: Session, user_id: int, payload: ComparisonRequest) -> _Context:
    from backend.app.database.models import CropModel

    listing: Optional[ProduceListing] = None
    if payload.listing_id is not None:
        listing = _owned_listing(db, user_id, payload.listing_id)

    crop_id = payload.crop_id or (listing.crop_id if listing else None)
    if not crop_id:
        raise B2CInvalidError(
            "crop_id is required when no listing_id is supplied."
        )

    crop = db.query(CropModel).filter(CropModel.crop_id == crop_id).first()
    if crop is None:
        raise B2CInvalidError(f"Unknown crop '{crop_id}'.")

    quantity = payload.quantity_kg
    if quantity is None and listing is not None:
        quantity = float(listing.quantity_kg or 0)
    quantity = float(quantity or 0)
    if quantity <= 0:
        raise B2CInvalidError("The comparison quantity must be greater than zero.")

    grade = _normalise_grade(payload.grade)
    if grade is None and listing is not None:
        grade = _text(listing.grade) or None

    state = payload.state or (listing.state if listing else None)
    district = payload.district or (listing.district if listing else None)

    return _Context(
        crop_id=crop_id,
        crop_name=crop.common_name,
        grade=grade,
        state=state,
        district=district,
        quantity_kg=quantity,
        listing=listing,
    )


def _resolve_b2c_price(
    db: Session, payload: B2CComparisonInput, crop_id: str
) -> tuple[float, str, str, Optional[RetailPriceReference]]:
    """Return (price, provenance, source label, reference)."""
    manual = payload.price_per_kg
    reference_id = payload.retail_price_reference_id

    if manual is not None and reference_id is not None:
        raise B2CInvalidError(
            "Provide either price_per_kg or retail_price_reference_id for the B2C route, not both."
        )

    if reference_id is not None:
        reference = RetailPriceService.get(db, int(reference_id))
        if not reference.is_active:
            raise B2CInvalidError("That retail price reference is no longer active.")
        if reference.crop_id != crop_id:
            raise B2CInvalidError(
                "The retail price reference is for a different crop than this comparison."
            )
        return (
            float(reference.price_per_kg),
            "VERIFIED_REFERENCE",
            f"Verified retail reference: {reference.source_name}",
            reference,
        )

    if manual is not None:
        return (
            float(manual),
            "USER_ENTERED",
            "Your declared B2C price",
            None,
        )

    raise B2CInvalidError(
        "No B2C price supplied. Select a verified retail reference or enter your own price."
    )


def _build_side(
    *,
    route: str,
    price: float,
    provenance: str,
    source_label: str,
    reference: Optional[RetailPriceReference],
    quantity: float,
    inputs: B2BComparisonInput | B2CComparisonInput,
    breakdown: ReturnBreakdown,
) -> ComparisonSideOut:
    if route == "b2b":
        price_line = (
            f"B2B price of {price:.2f} INR/kg was entered by you; no buyer has confirmed it."
        )
    elif reference is not None:
        price_line = (
            f"B2C price of {price:.2f} {reference.currency}/kg comes from the cited reference "
            f"'{reference.source_name}', observed on {_iso(reference.observed_on)}."
        )
    else:
        price_line = (
            f"B2C price of {price:.2f} INR/kg was entered by you; it is not a platform-verified "
            "retail price."
        )

    assumptions = [
        price_line,
        (
            f"Sellable quantity = {quantity:.2f} kg less {float(inputs.wastage_pct):.2f}% wastage "
            f"= {breakdown.sellable_quantity_kg:.2f} kg."
        ),
        (
            f"Packaging/grading is charged at {float(inputs.packaging_cost_per_kg):.2f}/kg on the "
            "sellable quantity."
        ),
        f"Commission of {float(inputs.commission_pct):.2f}% is charged on gross revenue.",
        "Transport, marketing, labour and other costs are treated as fixed for this lot.",
    ]
    if breakdown.net_return < 0:
        assumptions.append(
            "At these inputs this route returns a loss; the negative figure is shown rather than "
            "hidden."
        )

    return ComparisonSideOut(
        route=route,
        route_label=ROUTE_LABELS[route],
        price_per_kg=round(price, 2),
        price_source_label=source_label,
        price_provenance=provenance,
        reference_id=reference.id if reference else None,
        reference_source_name=reference.source_name if reference else None,
        reference_observed_on=_iso(reference.observed_on) if reference else None,
        quantity_kg=round(quantity, 2),
        wastage_pct=round(float(inputs.wastage_pct), 2),
        sellable_quantity_kg=round(breakdown.sellable_quantity_kg, 2),
        gross_revenue=breakdown.gross_revenue,
        packaging_cost=breakdown.packaging_cost,
        commission_amount=breakdown.commission_amount,
        fixed_costs=breakdown.fixed_costs,
        total_expenses=breakdown.total_expenses,
        net_return=breakdown.net_return,
        net_per_kg=breakdown.net_per_kg,
        cost_per_kg=breakdown.cost_per_kg,
        break_even_price_per_kg=breakdown.break_even_price_per_kg,
        assumptions=assumptions,
    )


def _difference(
    b2b: ComparisonSideOut, b2c: ComparisonSideOut
) -> ComparisonDifferenceOut:
    net_difference = round(b2c.net_return - b2b.net_return, 2)
    per_kg_difference = round(b2c.net_per_kg - b2b.net_per_kg, 2)

    if net_difference > 0:
        higher = "b2c"
        label = f"B2C returns {abs(net_difference):.2f} INR more for this lot"
    elif net_difference < 0:
        higher = "b2b"
        label = f"B2B returns {abs(net_difference):.2f} INR more for this lot"
    else:
        higher = "tie"
        label = "Both routes return the same net amount for this lot"

    return ComparisonDifferenceOut(
        net_return_difference=net_difference,
        net_per_kg_difference=per_kg_difference,
        higher_net_return=higher,
        higher_net_return_label=label,
        note=(
            "The difference is B2C net return minus B2B net return. It is arithmetic over the "
            "inputs shown, not a recommendation to choose either route."
        ),
    )


class ComparisonService:
    @staticmethod
    def compare(db: Session, user_id: int, payload: ComparisonRequest) -> ComparisonOut:
        context = _resolve_context(db, user_id, payload)

        b2c_price, b2c_provenance, b2c_source, reference = _resolve_b2c_price(
            db, payload.b2c, context.crop_id
        )

        try:
            b2b_breakdown = compute_return(
                quantity_kg=context.quantity_kg,
                wastage_pct=payload.b2b.wastage_pct,
                price_per_kg=payload.b2b.price_per_kg,
                packaging_cost_per_kg=payload.b2b.packaging_cost_per_kg,
                fixed_costs=_fixed_costs(payload.b2b),
                commission_pct=payload.b2b.commission_pct,
            )
            b2c_breakdown = compute_return(
                quantity_kg=context.quantity_kg,
                wastage_pct=payload.b2c.wastage_pct,
                price_per_kg=b2c_price,
                packaging_cost_per_kg=payload.b2c.packaging_cost_per_kg,
                fixed_costs=_fixed_costs(payload.b2c),
                commission_pct=payload.b2c.commission_pct,
            )
        except CalculationError as exc:
            raise B2CInvalidError(str(exc)) from exc

        b2b_side = _build_side(
            route="b2b",
            price=float(payload.b2b.price_per_kg),
            provenance="USER_ENTERED",
            source_label="Your declared B2B price",
            reference=None,
            quantity=context.quantity_kg,
            inputs=payload.b2b,
            breakdown=b2b_breakdown,
        )
        b2c_side = _build_side(
            route="b2c",
            price=b2c_price,
            provenance=b2c_provenance,
            source_label=b2c_source,
            reference=reference,
            quantity=context.quantity_kg,
            inputs=payload.b2c,
            breakdown=b2c_breakdown,
        )

        assumptions = [
            (
                f"The same quantity of {context.quantity_kg:.2f} kg is compared on both routes; "
                "one lot can only be sold through one of them."
            ),
            "Both figures are planning estimates, not quotations or purchase commitments.",
            (
                "The route with the higher calculated net return is arithmetic over the inputs "
                "shown, not a recommendation."
            ),
            (
                "No mandi fee, GST, platform fee or spoilage beyond the stated wastage is "
                "included on either side."
            ),
            "The platform fetched no B2B price; every price here was entered or cited explicitly.",
        ]
        if b2b_breakdown.net_return < 0 and b2c_breakdown.net_return < 0:
            assumptions.append(
                "Both routes return a loss at these inputs; compare the size of the loss rather "
                "than assuming one is profitable."
            )

        return ComparisonOut(
            crop_id=context.crop_id,
            crop_name=context.crop_name,
            grade=context.grade,
            state=context.state,
            district=context.district,
            quantity_kg=round(context.quantity_kg, 2),
            b2b=b2b_side,
            b2c=b2c_side,
            difference=_difference(b2b_side, b2c_side),
            assumptions=assumptions,
            disclaimer=DISCLAIMER,
        )


__all__ = ["ComparisonService", "B2CInvalidError", "B2CNotFoundError"]
