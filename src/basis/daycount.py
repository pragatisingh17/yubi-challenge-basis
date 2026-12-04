"""Day-count numerators. Coupon size and accrued interest share this one function."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from basis.term_sheet import DayCount


def actual_days(start: date, end: date) -> Decimal:
    return Decimal((end - start).days)


def _last_day_of_february(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def days_30_360_us(start: date, end: date) -> Decimal:
    """NASD 30/360 US. A 31st becomes 30, and a D2 of 31 is cut only when D1 is 30 or 31."""
    d1 = 30 if _last_day_of_february(start) else start.day
    d2 = end.day
    if _last_day_of_february(end) and _last_day_of_february(start):
        d2 = 30
    if d1 == 31:
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    counted = 360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)
    return Decimal(counted)


def days_30e_360(start: date, end: date, *, february_counts_as_30: bool) -> Decimal:
    """30E/360. Both the 31sts become 30. FIMMDA also treats the last day of February as the 30th."""
    d1 = start.day
    d2 = end.day
    if d1 == 31 or (february_counts_as_30 and _last_day_of_february(start)):
        d1 = 30
    if d2 == 31 or (february_counts_as_30 and _last_day_of_february(end)):
        d2 = 30
    counted = 360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)
    return Decimal(counted)


def day_count_days(convention: DayCount, start: date, end: date) -> Decimal:
    if end < start:
        raise ValueError("day-count end is before the start")
    if convention in (DayCount.ACT_ACT_ICMA, DayCount.ACT_365F, DayCount.ACT_360):
        return actual_days(start, end)
    if convention is DayCount.THIRTY_360_US:
        return days_30_360_us(start, end)
    if convention is DayCount.THIRTY_E_360:
        return days_30e_360(start, end, february_counts_as_30=False)
    if convention is DayCount.THIRTY_E_360_FIMMDA:
        return days_30e_360(start, end, february_counts_as_30=True)
    raise ValueError(f"unsupported day count: {convention}")


def year_fraction(convention: DayCount, start: date, end: date) -> Decimal:
    """Simple year fraction. ACT/ACT ICMA is a period ratio and is not handled here."""
    if convention is DayCount.ACT_ACT_ICMA:
        raise ValueError("ACT/ACT ICMA year fraction needs the enclosing coupon period")
    counted = day_count_days(convention, start, end)
    if convention is DayCount.ACT_365F:
        return counted / Decimal(365)
    if convention is DayCount.ACT_360:
        return counted / Decimal(360)
    return counted / Decimal(360)
