"""Single source of truth for return arithmetic (Phases C and D).

Both the B2C estimate and the B2B-vs-B2C comparison call this module, so the two features can
never drift apart. Nothing here invents a price: it only multiplies and subtracts the values it
is given.
"""
from __future__ import annotations

from dataclasses import dataclass


class CalculationError(ValueError):
    """Raised when the inputs cannot produce a meaningful result."""


@dataclass(frozen=True)
class ReturnBreakdown:
    sellable_quantity_kg: float
    gross_revenue: float
    packaging_cost: float
    commission_amount: float
    fixed_costs: float
    total_expenses: float
    net_return: float
    net_per_kg: float
    cost_per_kg: float
    break_even_price_per_kg: float


def compute_return(
    *,
    quantity_kg: float,
    wastage_pct: float,
    price_per_kg: float,
    packaging_cost_per_kg: float = 0.0,
    fixed_costs: float = 0.0,
    commission_pct: float = 0.0,
) -> ReturnBreakdown:
    """Compute one route's revenue and net return from explicit inputs.

    The caller is responsible for choosing the price; this function only validates ranges and
    performs the arithmetic documented in ``PHASE_D_CALCULATION_RULES.md``.
    """
    quantity = float(quantity_kg or 0)
    if quantity <= 0:
        raise CalculationError("The quantity must be greater than zero.")

    wastage = float(wastage_pct or 0)
    if not 0 <= wastage < 100:
        raise CalculationError("wastage_pct must be between 0 and less than 100.")

    price = float(price_per_kg or 0)
    if price <= 0:
        raise CalculationError("The price per kg must be greater than zero.")

    packaging_rate = float(packaging_cost_per_kg or 0)
    if packaging_rate < 0:
        raise CalculationError("Packaging cost per kg cannot be negative.")

    fixed = float(fixed_costs or 0)
    if fixed < 0:
        raise CalculationError("Fixed costs cannot be negative.")

    commission = float(commission_pct or 0)
    if not 0 <= commission < 100:
        raise CalculationError("commission_pct must be between 0 and less than 100.")

    sellable = round(quantity * (1 - wastage / 100), 4)
    if sellable <= 0:
        raise CalculationError("Wastage leaves no sellable quantity.")

    gross = round(price * sellable, 2)
    packaging_cost = round(packaging_rate * sellable, 2)
    commission_amount = round(gross * commission / 100, 2)
    total_expenses = round(packaging_cost + commission_amount + fixed, 2)
    net_return = round(gross - total_expenses, 2)
    net_per_kg = round(net_return / sellable, 2)
    cost_per_kg = round(total_expenses / sellable, 2)
    break_even = round((fixed + packaging_rate * sellable) / (sellable * (1 - commission / 100)), 2)

    return ReturnBreakdown(
        sellable_quantity_kg=sellable,
        gross_revenue=gross,
        packaging_cost=packaging_cost,
        commission_amount=commission_amount,
        fixed_costs=round(fixed, 2),
        total_expenses=total_expenses,
        net_return=net_return,
        net_per_kg=net_per_kg,
        cost_per_kg=cost_per_kg,
        break_even_price_per_kg=break_even,
    )
