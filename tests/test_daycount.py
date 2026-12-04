from datetime import date
from decimal import Decimal

import pytest

from basis.daycount import day_count_days, year_fraction
from basis.term_sheet import DayCount


def test_act_365f_is_actual_over_365_in_a_non_leap_span():
    counted = year_fraction(DayCount.ACT_365F, date(2026, 1, 15), date(2026, 3, 15))
    assert counted == Decimal(59) / Decimal(365)


def test_act_360_uses_actual_days():
    counted = year_fraction(DayCount.ACT_360, date(2026, 1, 15), date(2026, 3, 15))
    assert counted == Decimal(59) / Decimal(360)


def test_30e_cuts_both_31sts_and_us_cuts_the_end_only_when_the_start_is_30():
    start, end = date(2026, 1, 1), date(2026, 1, 31)
    assert day_count_days(DayCount.THIRTY_E_360, start, end) == Decimal(29)
    assert day_count_days(DayCount.THIRTY_360_US, start, end) == Decimal(30)
    both = (date(2026, 1, 31), date(2026, 3, 31))
    assert day_count_days(DayCount.THIRTY_E_360, *both) == Decimal(60)
    assert day_count_days(DayCount.THIRTY_360_US, *both) == Decimal(60)


def test_fimmda_counts_the_last_day_of_february_as_the_30th():
    leap = (date(2028, 2, 29), date(2028, 8, 29))
    assert day_count_days(DayCount.THIRTY_E_360_FIMMDA, *leap) == Decimal(179)
    assert day_count_days(DayCount.THIRTY_E_360, *leap) == Decimal(180)
    non_leap = (date(2026, 1, 31), date(2026, 2, 28))
    assert day_count_days(DayCount.THIRTY_E_360_FIMMDA, *non_leap) == Decimal(30)
    assert day_count_days(DayCount.THIRTY_E_360, *non_leap) == Decimal(28)


def test_leap_day_actual_count_includes_29_february():
    assert day_count_days(DayCount.ACT_ACT_ICMA, date(2028, 2, 28), date(2028, 3, 1)) == Decimal(2)


def test_act_act_icma_refuses_a_bare_year_fraction():
    with pytest.raises(ValueError):
        year_fraction(DayCount.ACT_ACT_ICMA, date(2026, 1, 15), date(2026, 7, 15))
