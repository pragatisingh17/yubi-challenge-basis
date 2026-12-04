"""Public pricing entry. Curve marks the price; yield math supplies the risk."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext

from basis.calendar import HolidayCalendar
from basis.curve import Curve
from basis.price import (
    DiscountTerms,
    PricedFlow,
    accrued_interest,
    dirty_from_curve,
    discount_terms,
    flows_from_yield,
    imply_yield,
    present_value,
)
from basis.risk import Risk, risk_from_yield
from basis.schedule import Period, build_schedule
from basis.term_sheet import TermSheet

_CTX = Context(prec=42)
# Published analytics stop at 12 decimal places. That is exact under the default
# 28-digit context, and it is many orders inside one paisa on a price per 100.
_PUBLISHED = Decimal("1e-12")


@dataclass(frozen=True)
class PricingResult:
    instrument_id: str
    settlement: date
    dirty: Decimal
    clean: Decimal
    accrued: Decimal
    ytm: Decimal
    modified_duration: Decimal
    macaulay_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    elasticity: Decimal
    cashflows: tuple[PricedFlow, ...]
    marked_from: str

    def consideration(self, notional: Decimal) -> Decimal:
        """Invoice the dirty proceeds once. Do not round clean and accrued separately."""
        notional = Decimal(notional)
        return (self.dirty / Decimal(100) * notional).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def price_bond(
    sheet: TermSheet,
    settlement: date,
    calendar: HolidayCalendar,
    yield_: Decimal | None = None,
    curve: Curve | None = None,
    z_spread: Decimal | None = None,
) -> PricingResult:
    if yield_ is None and curve is None:
        raise ValueError("provide a yield or a discount curve")
    with localcontext(_CTX):
        periods = build_schedule(sheet, calendar)
        return _price_periods(sheet, settlement, periods, yield_, curve, z_spread)


def price_periods(
    sheet: TermSheet,
    settlement: date,
    periods: tuple[Period, ...],
    yield_: Decimal | None = None,
    curve: Curve | None = None,
    z_spread: Decimal | None = None,
) -> PricingResult:
    with localcontext(_CTX):
        return _price_periods(sheet, settlement, periods, yield_, curve, z_spread)


def prepare_terms(
    sheet: TermSheet,
    settlement: date,
    calendar: HolidayCalendar,
) -> tuple[tuple[Period, ...], DiscountTerms]:
    with localcontext(_CTX):
        periods = build_schedule(sheet, calendar)
        return periods, discount_terms(sheet, settlement, periods)


def _price_periods(
    sheet: TermSheet,
    settlement: date,
    periods: tuple[Period, ...],
    yield_: Decimal | None,
    curve: Curve | None,
    z_spread: Decimal | None,
) -> PricingResult:
    terms = discount_terms(sheet, settlement, periods)
    accrued = accrued_interest(sheet, settlement, periods)
    if curve is not None:
        dirty, flows = dirty_from_curve(sheet, settlement, periods, curve, z_spread)
        guess = sheet.coupon_rate if sheet.coupon_rate > 0 else Decimal("0.06")
        if yield_ is not None:
            guess = Decimal(yield_)
        ytm = imply_yield(terms, dirty, guess)
        # Risk is the derivative of the yield price at the yield that matches this dirty price.
        yield_dirty, _ = present_value(terms, ytm)
        if abs(yield_dirty - dirty) > Decimal("1e-9"):
            raise ValueError("implied yield does not reprice the curve dirty price")
        marked = "curve"
        published = dirty
    else:
        assert yield_ is not None
        ytm = Decimal(yield_)
        published, _ = present_value(terms, ytm)
        flows = flows_from_yield(periods, settlement, terms, ytm)
        marked = "yield"
    greeks = risk_from_yield(terms, ytm, published if curve is None else present_value(terms, ytm)[0])
    if curve is not None:
        # Publish the curve sum. Greeks belong to the yield that reproduces it.
        greeks = _rebased(greeks, present_value(terms, ytm)[0], published)
    return _result(sheet, settlement, published, accrued, ytm, greeks, flows, marked)


def _rebased(greeks: Risk, yield_price: Decimal, curve_price: Decimal) -> Risk:
    """Scale 1/P measures onto the published curve price. Slope itself is unchanged."""
    if curve_price == yield_price:
        return greeks
    scale = yield_price / curve_price
    return Risk(
        modified_duration=greeks.modified_duration * scale,
        macaulay_duration=greeks.macaulay_duration * scale,
        convexity=greeks.convexity * scale,
        dv01=greeks.dv01,
        elasticity=greeks.elasticity * scale,
        d_price_d_yield=greeks.d_price_d_yield,
    )


def _q(value: Decimal) -> Decimal:
    return value.quantize(_PUBLISHED)


def _publish_flows(flows: tuple[PricedFlow, ...], dirty: Decimal) -> tuple[PricedFlow, ...]:
    published = [
        replace(
            flow,
            amount=_q(flow.amount),
            tau=_q(flow.tau),
            discount_factor=_q(flow.discount_factor),
            present_value=_q(flow.present_value),
        )
        for flow in flows
    ]
    residual = dirty - sum((flow.present_value for flow in published), Decimal(0))
    last = published[-1]
    published[-1] = replace(last, present_value=last.present_value + residual)
    return tuple(published)


def _result(
    sheet: TermSheet,
    settlement: date,
    dirty: Decimal,
    accrued: Decimal,
    ytm: Decimal,
    greeks: Risk,
    flows: tuple[PricedFlow, ...],
    marked: str,
) -> PricingResult:
    dirty_q = _q(dirty)
    accrued_q = _q(accrued)
    return PricingResult(
        instrument_id=sheet.instrument_id,
        settlement=settlement,
        dirty=dirty_q,
        clean=dirty_q - accrued_q,
        accrued=accrued_q,
        ytm=_q(ytm),
        modified_duration=_q(greeks.modified_duration),
        macaulay_duration=_q(greeks.macaulay_duration),
        convexity=_q(greeks.convexity),
        dv01=_q(greeks.dv01),
        elasticity=_q(greeks.elasticity),
        cashflows=_publish_flows(flows, dirty_q),
        marked_from=marked,
    )
