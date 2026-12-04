from datetime import date

from basis.calendar import HolidayCalendar
from basis.term_sheet import BusinessDayConvention


def _mumbai() -> HolidayCalendar:
    return HolidayCalendar("mumbai", frozenset({date(2026, 5, 1), date(2026, 1, 26)}))


def test_modified_following_steps_back_when_the_forward_date_leaves_the_month():
    calendar = HolidayCalendar("none", frozenset())
    saturday = date(2026, 1, 31)
    assert calendar.adjust(saturday, BusinessDayConvention.FOLLOWING) == date(2026, 2, 2)
    assert calendar.adjust(saturday, BusinessDayConvention.MODIFIED_FOLLOWING) == date(2026, 1, 30)


def test_modified_following_stays_forward_inside_the_same_month():
    rolled = _mumbai().adjust(date(2026, 5, 1), BusinessDayConvention.MODIFIED_FOLLOWING)
    assert rolled == date(2026, 5, 4)


def test_preceding_and_unadjusted():
    calendar = _mumbai()
    assert calendar.adjust(date(2026, 1, 26), BusinessDayConvention.PRECEDING) == date(2026, 1, 23)
    assert calendar.adjust(date(2026, 1, 26), BusinessDayConvention.UNADJUSTED) == date(2026, 1, 26)


def test_weekends_are_closed_without_being_listed():
    calendar = HolidayCalendar("none", frozenset())
    assert calendar.is_business_day(date(2026, 3, 16))
    assert not calendar.is_business_day(date(2026, 3, 15))
