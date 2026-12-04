"""Business-day adjustment. Accrual dates stay on the term-sheet grid; payment dates move."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from basis.term_sheet import BusinessDayConvention


@dataclass(frozen=True)
class HolidayCalendar:
    name: str
    holidays: frozenset[date]

    def is_business_day(self, day: date) -> bool:
        return day.weekday() < 5 and day not in self.holidays

    def adjust(self, day: date, convention: BusinessDayConvention) -> date:
        if convention is BusinessDayConvention.UNADJUSTED:
            return day
        if convention is BusinessDayConvention.FOLLOWING:
            return self._following(day)
        if convention is BusinessDayConvention.PRECEDING:
            return self._preceding(day)
        if convention is BusinessDayConvention.MODIFIED_FOLLOWING:
            return self._modified_following(day)
        raise ValueError(f"unsupported business-day convention: {convention}")

    def _following(self, day: date) -> date:
        while not self.is_business_day(day):
            day += timedelta(days=1)
        return day

    def _preceding(self, day: date) -> date:
        while not self.is_business_day(day):
            day -= timedelta(days=1)
        return day

    def _modified_following(self, day: date) -> date:
        # If rolling forward would leave the month, step backward instead.
        if self.is_business_day(day):
            return day
        forward = self._following(day)
        if forward.month == day.month:
            return forward
        return self._preceding(day)


def empty_calendar() -> HolidayCalendar:
    return HolidayCalendar(name="none", holidays=frozenset())


def load_calendar(path: Path) -> HolidayCalendar:
    raw = json.loads(path.read_text(encoding="utf-8"))
    holidays = frozenset(date.fromisoformat(item["date"]) for item in raw["holidays"])
    return HolidayCalendar(name=raw.get("id", path.stem), holidays=holidays)
