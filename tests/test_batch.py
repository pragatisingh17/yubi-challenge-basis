from datetime import date
from decimal import Decimal

from basis.batch import PARITY_ABS_TOLERANCE, dirty_batch, max_abs_parity_gap
from basis.calendar import empty_calendar
from basis.engine import prepare_terms
from basis.term_sheet import BusinessDayConvention, DayCount, TermSheet, YieldConvention


def test_batch_kernel_stays_inside_one_e_minus_8():
    calendar = empty_calendar()
    settlement = date(2026, 6, 16)
    terms = []
    yields = []
    for index in range(40):
        sheet = TermSheet(
            instrument_id=f"P{index}",
            face=Decimal("100"),
            coupon_rate=Decimal("0.03") + Decimal(index) / Decimal(1000),
            frequency=2 if index % 5 else 1,
            day_count=DayCount.THIRTY_E_360 if index % 2 else DayCount.ACT_ACT_ICMA,
            business_day=BusinessDayConvention.UNADJUSTED,
            dated=date(2026, 3, 16),
            maturity=date(2028 + index % 7, 3, 16),
            yield_convention=YieldConvention.COMPOUND,
            calendar="none",
        )
        _, compiled = prepare_terms(sheet, settlement, calendar)
        terms.append(compiled)
        yields.append(Decimal("-0.005") if index == 0 else Decimal("0.05") + Decimal(index) / Decimal(2000))
    gap = max_abs_parity_gap(terms, yields)
    assert gap <= PARITY_ABS_TOLERANCE
    assert dirty_batch(terms, yields).shape == (40,)
