from datetime import date
from decimal import Decimal

from basis.calendar import HolidayCalendar, empty_calendar
from basis.curve import Curve
from basis.daycount import year_fraction
from basis.engine import price_bond
from basis.price import discount_terms, present_value
from basis.schedule import build_schedule
from basis.term_sheet import BusinessDayConvention, DayCount, TermSheet, YieldConvention


def _bullet(**overrides) -> TermSheet:
    fields = dict(
        instrument_id="BULLET",
        face=Decimal("100"),
        coupon_rate=Decimal("0.08"),
        frequency=2,
        day_count=DayCount.ACT_ACT_ICMA,
        business_day=BusinessDayConvention.UNADJUSTED,
        dated=date(2026, 1, 15),
        maturity=date(2031, 1, 15),
        yield_convention=YieldConvention.COMPOUND,
        calendar="none",
    )
    fields.update(overrides)
    return TermSheet(**fields)


def test_dirty_equals_clean_plus_accrued():
    result = price_bond(_bullet(), date(2026, 3, 16), empty_calendar(), yield_=Decimal("0.077"))
    assert result.dirty - result.clean - result.accrued == 0


def test_accrued_is_zero_on_a_coupon_date_and_inside_one_coupon():
    sheet = _bullet(coupon_rate=Decimal("0.0726"))
    on_coupon = price_bond(sheet, date(2026, 1, 15), empty_calendar(), yield_=Decimal("0.0726"))
    assert on_coupon.accrued == 0
    mid = price_bond(sheet, date(2026, 3, 15), empty_calendar(), yield_=Decimal("0.0726"))
    assert mid.accrued == (Decimal("3.63") * Decimal(59) / Decimal(181)).quantize(Decimal("1e-12"))
    assert Decimal(0) < mid.accrued < Decimal("3.63")


def test_30e_accrued_on_a_31st_stub_uses_the_30_day_count():
    sheet = _bullet(
        coupon_rate=Decimal("0.09"),
        day_count=DayCount.THIRTY_E_360,
        dated=date(2026, 1, 31),
        maturity=date(2028, 1, 31),
    )
    result = price_bond(sheet, date(2026, 3, 31), empty_calendar(), yield_=Decimal("0.09"))
    # 31 Jan to 31 Jul is 180 30E days. 31 Jan to 31 Mar is 60.
    assert result.accrued == Decimal("4.5") * Decimal(60) / Decimal(180)


def test_same_inputs_are_deterministic():
    sheet = _bullet()
    settlement = date(2026, 4, 20)
    y = Decimal("0.083")
    first = price_bond(sheet, settlement, empty_calendar(), yield_=y)
    second = price_bond(sheet, settlement, empty_calendar(), yield_=y)
    assert first == second


def test_a_higher_yield_produces_a_lower_price_including_a_negative_yield():
    sheet = _bullet()
    settlement = date(2026, 4, 20)
    prices = [
        price_bond(sheet, settlement, empty_calendar(), yield_=y).dirty
        for y in (Decimal("-0.01"), Decimal("0.02"), Decimal("0.08"), Decimal("0.15"))
    ]
    assert prices == sorted(prices, reverse=True)
    assert len(set(prices)) == 4


def test_sum_of_discounted_cashflows_equals_dirty_price():
    result = price_bond(_bullet(), date(2026, 5, 15), empty_calendar(), yield_=Decimal("0.091"))
    assert sum((flow.present_value for flow in result.cashflows), Decimal(0)) == result.dirty


def test_par_bond_on_a_coupon_date_prices_at_par():
    sheet = _bullet()
    result = price_bond(sheet, date(2026, 1, 15), empty_calendar(), yield_=Decimal("0.08"))
    assert result.accrued == 0
    assert abs(result.dirty - Decimal("100")) < Decimal("1e-12")
    assert abs(result.clean - Decimal("100")) < Decimal("1e-12")


def test_mid_period_par_yield_matches_the_compound_closed_form():
    sheet = _bullet(coupon_rate=Decimal("0.08"))
    settlement = date(2026, 3, 15)
    result = price_bond(sheet, settlement, empty_calendar(), yield_=Decimal("0.08"))
    periods = build_schedule(sheet, empty_calendar())
    terms = discount_terms(sheet, settlement, periods)
    w = terms.taus[0]
    closed = Decimal("100") * (Decimal("1.04") ** (1 - w))
    assert abs(result.dirty - closed) < Decimal("1e-12")
    # Linear accrued and compound discount disagree between coupon dates. The gap is the invoice, not a second model.
    assert abs(result.clean - Decimal("100")) < Decimal("0.05")


def test_elasticity_matches_a_finite_difference_of_the_same_price():
    sheet = _bullet()
    settlement = date(2026, 6, 1)
    y = Decimal("0.086")
    result = price_bond(sheet, settlement, empty_calendar(), yield_=y)
    periods = build_schedule(sheet, empty_calendar())
    terms = discount_terms(sheet, settlement, periods)
    shock = Decimal("0.000001")
    up, _ = present_value(terms, y + shock)
    down, _ = present_value(terms, y - shock)
    slope = (up - down) / (Decimal(2) * shock)
    finite = slope * y / result.dirty
    assert abs(finite - result.elasticity) < Decimal("1e-6")
    assert result.dv01 > 0
    assert result.modified_duration > 0
    assert result.convexity > 0


def test_zero_coupon_two_year_discount():
    sheet = _bullet(
        instrument_id="ZERO",
        coupon_rate=Decimal("0"),
        frequency=1,
        dated=date(2026, 1, 15),
        maturity=date(2028, 1, 15),
    )
    result = price_bond(sheet, date(2026, 1, 15), empty_calendar(), yield_=Decimal("0.07"))
    assert result.accrued == 0
    assert abs(result.dirty - Decimal("100") / (Decimal("1.07") ** 2)) < Decimal("1e-12")


def test_money_market_bill():
    sheet = _bullet(
        instrument_id="BILL",
        coupon_rate=Decimal("0"),
        frequency=1,
        day_count=DayCount.ACT_365F,
        dated=date(2026, 3, 16),
        maturity=date(2026, 6, 15),
        yield_convention=YieldConvention.MONEY_MARKET,
    )
    y = Decimal("0.065")
    result = price_bond(sheet, date(2026, 3, 16), empty_calendar(), yield_=y)
    t = year_fraction(DayCount.ACT_365F, date(2026, 3, 16), date(2026, 6, 15))
    assert abs(result.dirty - Decimal("100") / (1 + y * t)) < Decimal("1e-12")
    assert result.accrued == 0
    shock = Decimal("0.000001")
    up = price_bond(sheet, date(2026, 3, 16), empty_calendar(), yield_=y + shock).dirty
    down = price_bond(sheet, date(2026, 3, 16), empty_calendar(), yield_=y - shock).dirty
    finite = ((up - down) / (Decimal(2) * shock)) * y / result.dirty
    assert abs(finite - result.elasticity) < Decimal("1e-6")


def test_may_day_coupon_pays_on_the_modified_following_date():
    holidays = HolidayCalendar("mumbai", frozenset({date(2026, 5, 1)}))
    sheet = _bullet(
        dated=date(2024, 5, 1),
        maturity=date(2029, 5, 1),
        business_day=BusinessDayConvention.MODIFIED_FOLLOWING,
        calendar="mumbai",
    )
    result = price_bond(sheet, date(2026, 3, 16), holidays, yield_=Decimal("0.08"))
    assert result.cashflows[0].accrual_end == date(2026, 5, 1)
    assert result.cashflows[0].payment_date == date(2026, 5, 4)


def test_curve_sum_and_pillar_discount_factor():
    as_of = date(2026, 3, 16)
    pillar = date(2026, 9, 16)
    curve = Curve(as_of=as_of, pillars=((pillar, Decimal("0.07")),))
    t = year_fraction(DayCount.ACT_365F, as_of, pillar)
    assert abs(curve.discount_factor(pillar) - (Decimal("1.07") ** (-t))) < Decimal("1e-12")
    sheet = _bullet(
        coupon_rate=Decimal("0"),
        frequency=1,
        day_count=DayCount.ACT_365F,
        dated=as_of,
        maturity=pillar,
        yield_convention=YieldConvention.MONEY_MARKET,
    )
    result = price_bond(sheet, as_of, empty_calendar(), curve=curve)
    assert abs(sum((flow.present_value for flow in result.cashflows), Decimal(0)) - result.dirty) == 0
    assert result.marked_from == "curve"
    assert result.dv01 > 0


def test_fimmda_february_settlement_does_not_break_accrual():
    sheet = _bullet(
        day_count=DayCount.THIRTY_E_360_FIMMDA,
        dated=date(2027, 8, 30),
        maturity=date(2029, 2, 28),
        frequency=2,
        coupon_rate=Decimal("0.07"),
    )
    result = price_bond(sheet, date(2028, 2, 29), empty_calendar(), yield_=Decimal("0.07"))
    assert result.accrued >= 0
    assert result.dirty == result.clean + result.accrued
