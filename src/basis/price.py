"""One price function: dirty price is the sum of discounted contractual cashflows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from basis.curve import Curve
from basis.daycount import day_count_days, year_fraction
from basis.schedule import Period
from basis.term_sheet import TermSheet, YieldConvention


@dataclass(frozen=True)
class PricedFlow:
    accrual_start: date
    accrual_end: date
    payment_date: date
    amount: Decimal
    tau: Decimal
    discount_factor: Decimal
    present_value: Decimal


@dataclass(frozen=True)
class DiscountTerms:
    """Period grid shared by the Decimal kernel and the float64 batch kernel."""

    amounts: tuple[Decimal, ...]
    taus: tuple[Decimal, ...]
    frequency: int
    money_market: bool


def accrued_interest(sheet: TermSheet, settlement: date, periods: tuple[Period, ...]) -> Decimal:
    _require_settlement(sheet, settlement)
    current = _current_period(periods, settlement)
    if current is None:
        return Decimal(0)
    whole = day_count_days(sheet.day_count, current.accrual_start, current.accrual_end)
    elapsed = day_count_days(sheet.day_count, current.accrual_start, settlement)
    if whole <= 0:
        raise ValueError("accrual period has no days")
    return current.coupon * elapsed / whole


def discount_terms(sheet: TermSheet, settlement: date, periods: tuple[Period, ...]) -> DiscountTerms:
    _require_settlement(sheet, settlement)
    payable = [period for period in periods if period.accrual_end > settlement]
    if not payable:
        raise ValueError(f"{sheet.instrument_id}: no cashflows remain after {settlement.isoformat()}")
    money_market = sheet.yield_convention is YieldConvention.MONEY_MARKET
    if money_market:
        if len(payable) != 1:
            raise ValueError("money-market yield prices a single remaining cashflow")
        period = payable[0]
        tau = year_fraction(sheet.day_count, settlement, period.payment_date)
        return DiscountTerms(
            amounts=(period.amount,),
            taus=(tau,),
            frequency=sheet.frequency,
            money_market=True,
        )
    current = _current_period(periods, settlement)
    if current is None or current.accrual_end != payable[0].accrual_end:
        raise ValueError("settlement is outside the accrual schedule")
    whole = day_count_days(sheet.day_count, current.accrual_start, current.accrual_end)
    remaining = day_count_days(sheet.day_count, settlement, current.accrual_end)
    w = remaining / whole
    amounts = tuple(period.amount for period in payable)
    taus = tuple(Decimal(index) + w for index, _ in enumerate(payable))
    return DiscountTerms(amounts=amounts, taus=taus, frequency=sheet.frequency, money_market=False)


def present_value(terms: DiscountTerms, yield_: Decimal) -> tuple[Decimal, tuple[Decimal, ...]]:
    """Return dirty price and the discount factor on each cashflow."""
    y = Decimal(yield_)
    if terms.money_market:
        tau = terms.taus[0]
        growth = Decimal(1) + y * tau
        if growth <= 0:
            raise ValueError("money-market yield does not leave a positive denominator")
        df = Decimal(1) / growth
        return terms.amounts[0] * df, (df,)

    freq = Decimal(terms.frequency)
    base = Decimal(1) + y / freq
    if base <= 0:
        raise ValueError("yield is at or below -frequency; the discount base is not positive")
    factors = tuple(base ** (-tau) for tau in terms.taus)
    dirty = sum((amount * df for amount, df in zip(terms.amounts, factors)), Decimal(0))
    return dirty, factors


def flows_from_yield(
    periods: tuple[Period, ...],
    settlement: date,
    terms: DiscountTerms,
    yield_: Decimal,
) -> tuple[PricedFlow, ...]:
    payable = [period for period in periods if period.accrual_end > settlement]
    _, factors = present_value(terms, yield_)
    priced: list[PricedFlow] = []
    for period, tau, df in zip(payable, terms.taus, factors):
        priced.append(
            PricedFlow(
                accrual_start=period.accrual_start,
                accrual_end=period.accrual_end,
                payment_date=period.payment_date,
                amount=period.amount,
                tau=tau,
                discount_factor=df,
                present_value=period.amount * df,
            )
        )
    return tuple(priced)


def dirty_from_curve(
    sheet: TermSheet,
    settlement: date,
    periods: tuple[Period, ...],
    curve: Curve,
    z_spread: Decimal | None = None,
) -> tuple[Decimal, tuple[PricedFlow, ...]]:
    if curve.as_of != settlement:
        raise ValueError("curve as-of date and settlement date must be the same day")
    spread = sheet.z_spread if z_spread is None else Decimal(z_spread)
    payable = [period for period in periods if period.accrual_end > settlement]
    if not payable:
        raise ValueError(f"{sheet.instrument_id}: no cashflows remain after {settlement.isoformat()}")
    priced: list[PricedFlow] = []
    for period in payable:
        df = curve.discount_factor(period.payment_date, spread)
        priced.append(
            PricedFlow(
                accrual_start=period.accrual_start,
                accrual_end=period.accrual_end,
                payment_date=period.payment_date,
                amount=period.amount,
                tau=curve.time(period.payment_date),
                discount_factor=df,
                present_value=period.amount * df,
            )
        )
    dirty = sum((flow.present_value for flow in priced), Decimal(0))
    return dirty, tuple(priced)


def imply_yield(
    terms: DiscountTerms,
    target: Decimal,
    guess: Decimal,
) -> Decimal:
    """Solve dirty(yield) = target. The derivative is the same one DV01 uses."""
    y = Decimal(guess)
    target = Decimal(target)
    for _ in range(80):
        price, slope, _ = _value_and_derivatives(terms, y)
        gap = price - target
        if abs(gap) <= Decimal("1e-16") * max(Decimal(1), abs(target)):
            return y
        if slope == 0:
            break
        step = gap / slope
        y = y - step
        if terms.money_market:
            floor = Decimal("-0.99") / max(terms.taus[0], Decimal("0.01"))
        else:
            floor = -Decimal(terms.frequency) + Decimal("0.0000001")
        if y <= floor:
            y = floor
        if abs(step) <= Decimal("1e-18"):
            return y
    price, _, _ = _value_and_derivatives(terms, y)
    if abs(price - target) > Decimal("1e-10"):
        raise ValueError("yield solve did not converge")
    return y


def _value_and_derivatives(terms: DiscountTerms, yield_: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Dirty price, dP/dy, d2P/dy2 for the yield convention on this term sheet."""
    y = Decimal(yield_)
    if terms.money_market:
        amount = terms.amounts[0]
        tau = terms.taus[0]
        growth = Decimal(1) + y * tau
        price = amount / growth
        slope = -amount * tau / (growth ** 2)
        second = amount * Decimal(2) * (tau ** 2) / (growth ** 3)
        return price, slope, second

    freq = Decimal(terms.frequency)
    base = Decimal(1) + y / freq
    den = y + freq
    price = Decimal(0)
    slope = Decimal(0)
    second = Decimal(0)
    for amount, tau in zip(terms.amounts, terms.taus):
        df = base ** (-tau)
        pv = amount * df
        price += pv
        slope += pv * (-tau) / den
        second += pv * tau * (tau + 1) / (den ** 2)
    return price, slope, second


def _current_period(periods: tuple[Period, ...], settlement: date) -> Period | None:
    for period in periods:
        if period.accrual_start <= settlement < period.accrual_end:
            return period
    return None


def _require_settlement(sheet: TermSheet, settlement: date) -> None:
    if settlement < sheet.dated or settlement >= sheet.maturity:
        raise ValueError(
            f"{sheet.instrument_id}: settlement {settlement.isoformat()} is outside "
            f"{sheet.dated.isoformat()} and {sheet.maturity.isoformat()}"
        )
