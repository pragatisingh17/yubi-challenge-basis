from datetime import date
from decimal import Decimal

from basis.calendar import empty_calendar
from basis.schedule import build_schedule
from basis.term_sheet import BusinessDayConvention, DayCount, TermSheet, YieldConvention


def _sheet(**overrides) -> TermSheet:
    fields = dict(
        instrument_id="T",
        face=Decimal("100"),
        coupon_rate=Decimal("0.0726"),
        frequency=2,
        day_count=DayCount.ACT_ACT_ICMA,
        business_day=BusinessDayConvention.UNADJUSTED,
        dated=date(2026, 1, 15),
        maturity=date(2028, 1, 15),
        yield_convention=YieldConvention.COMPOUND,
        calendar="none",
    )
    fields.update(overrides)
    return TermSheet(**fields)


def test_regular_coupon_is_face_times_rate_over_frequency():
    periods = build_schedule(_sheet(), empty_calendar())
    assert len(periods) == 4
    assert all(period.regular for period in periods)
    assert all(period.coupon == Decimal("3.63") for period in periods)
    assert periods[-1].principal == Decimal("100")
    assert periods[0].principal == 0


def test_odd_first_coupon_uses_the_quasi_period_length():
    sheet = _sheet(
        dated=date(2026, 1, 15),
        first_coupon=date(2026, 3, 15),
        maturity=date(2028, 3, 15),
    )
    periods = build_schedule(sheet, empty_calendar())
    # 15 Sep 2025 to 15 Mar 2026 is the quasi semi period: 181 actual days. Stub is 59.
    expected = Decimal("100") * Decimal("0.0726") * Decimal(59) / (Decimal(2) * Decimal(181))
    assert periods[0].regular is False
    assert periods[0].coupon == expected
    assert periods[1].coupon == Decimal("3.63")


def test_february_29_rolls_on_an_end_of_month_grid():
    sheet = _sheet(
        coupon_rate=Decimal("0.07"),
        frequency=1,
        dated=date(2024, 2, 29),
        maturity=date(2028, 2, 29),
    )
    periods = build_schedule(sheet, empty_calendar())
    assert periods[0].accrual_start == date(2024, 2, 29)
    assert periods[0].accrual_end == date(2025, 2, 28)
    assert periods[-1].accrual_end == date(2028, 2, 29)
    assert periods[0].regular is True
