"""Duration, convexity, DV01, and yield elasticity are derivatives of the price function."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from basis.price import DiscountTerms, _value_and_derivatives


@dataclass(frozen=True)
class Risk:
    modified_duration: Decimal
    macaulay_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    elasticity: Decimal
    d_price_d_yield: Decimal


def risk_from_yield(terms: DiscountTerms, yield_: Decimal, dirty: Decimal) -> Risk:
    if dirty <= 0:
        raise ValueError("risk is undefined for a non-positive dirty price")
    price, slope, second = _value_and_derivatives(terms, yield_)
    if abs(price - dirty) > Decimal("1e-9"):
        # Callers pass the dirty they are about to publish. Refuse a mismatch.
        raise ValueError("risk was asked for a dirty price this yield does not produce")
    modified = -slope / dirty
    y = Decimal(yield_)
    if terms.money_market:
        macaulay = terms.taus[0]
    else:
        macaulay = modified * (Decimal(1) + y / Decimal(terms.frequency))
    convexity = second / dirty
    dv01 = -slope * Decimal("0.0001")
    elasticity = slope * y / dirty
    return Risk(
        modified_duration=modified,
        macaulay_duration=macaulay,
        convexity=convexity,
        dv01=dv01,
        elasticity=elasticity,
        d_price_d_yield=slope,
    )
