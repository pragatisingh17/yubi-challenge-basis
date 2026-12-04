"""Expand a term sheet into accrual periods and the cashflow each period pays."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from basis.calendar import HolidayCalendar
from basis.daycount import day_count_days
from basis.term_sheet import TermSheet


@dataclass(frozen=True)
class Period:
    accrual_start: date
    accrual_end: date
    payment_date: date
    coupon: Decimal
    principal: Decimal
    regular: bool

    @property
    def amount(self) -> Decimal:
        return self.coupon + self.principal


def add_months(day: date, months: int) -> date:
    """Month shift that keeps an end-of-month date on the end of the destination month."""
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last = calendar.monthrange(year, month)[1]
    origin_last = calendar.monthrange(day.year, day.month)[1]
    if day.day == origin_last:
        result_day = last
    else:
        result_day = min(day.day, last)
    return date(year, month, result_day)


def _accrual_ends(sheet: TermSheet) -> list[date]:
    step = 12 // sheet.frequency
    if sheet.first_coupon is not None:
        ends = [sheet.first_coupon]
        rolled = sheet.first_coupon
        while True:
            nxt = add_months(rolled, step)
            if nxt >= sheet.maturity:
                break
            ends.append(nxt)
            rolled = nxt
        if ends[-1] != sheet.maturity:
            ends.append(sheet.maturity)
        return ends

    ends: list[date] = []
    rolled = sheet.maturity
    while rolled > sheet.dated:
        ends.append(rolled)
        rolled = add_months(rolled, -step)
    ends.reverse()
    return ends


def _coupon_amount(sheet: TermSheet, start: date, end: date) -> tuple[Decimal, bool]:
    step = 12 // sheet.frequency
    quasi_start = add_months(end, -step)
    full = sheet.face * sheet.coupon_rate / Decimal(sheet.frequency)
    whole = day_count_days(sheet.day_count, quasi_start, end)
    if whole <= 0:
        raise ValueError(f"{sheet.instrument_id}: coupon period has no days")
    if start == quasi_start:
        return full, True
    stub = day_count_days(sheet.day_count, start, end)
    return full * stub / whole, False


def build_schedule(sheet: TermSheet, holidays: HolidayCalendar) -> tuple[Period, ...]:
    ends = _accrual_ends(sheet)
    if not ends:
        raise ValueError(f"{sheet.instrument_id}: schedule is empty")
    periods: list[Period] = []
    start = sheet.dated
    for index, end in enumerate(ends):
        if end <= start:
            raise ValueError(f"{sheet.instrument_id}: accrual dates do not advance")
        coupon, regular = _coupon_amount(sheet, start, end)
        principal = sheet.redemption if index == len(ends) - 1 else Decimal(0)
        periods.append(
            Period(
                accrual_start=start,
                accrual_end=end,
                payment_date=holidays.adjust(end, sheet.business_day),
                coupon=coupon,
                principal=principal,
                regular=regular,
            )
        )
        start = end
    return tuple(periods)
