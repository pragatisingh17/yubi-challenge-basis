"""A bond is a term sheet. The sheet names the conventions; it does not contain a price."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


class DayCount(str, Enum):
    ACT_ACT_ICMA = "ACT/ACT ICMA"
    ACT_365F = "ACT/365F"
    ACT_360 = "ACT/360"
    THIRTY_360_US = "30/360 US"
    THIRTY_E_360 = "30E/360"
    THIRTY_E_360_FIMMDA = "30E/360 FIMMDA"


class BusinessDayConvention(str, Enum):
    FOLLOWING = "following"
    MODIFIED_FOLLOWING = "modified_following"
    PRECEDING = "preceding"
    UNADJUSTED = "unadjusted"


class YieldConvention(str, Enum):
    COMPOUND = "compound"
    MONEY_MARKET = "money_market"


_FREQUENCIES = {1, 2, 4, 12}


@dataclass(frozen=True)
class TermSheet:
    instrument_id: str
    face: Decimal
    coupon_rate: Decimal
    frequency: int
    day_count: DayCount
    business_day: BusinessDayConvention
    dated: date
    maturity: date
    yield_convention: YieldConvention = YieldConvention.COMPOUND
    calendar: str = "mumbai"
    first_coupon: date | None = None
    redemption: Decimal | None = None
    z_spread: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        face = Decimal(self.face)
        rate = Decimal(self.coupon_rate)
        spread = Decimal(self.z_spread)
        redemption = face if self.redemption is None else Decimal(self.redemption)
        object.__setattr__(self, "face", face)
        object.__setattr__(self, "coupon_rate", rate)
        object.__setattr__(self, "z_spread", spread)
        object.__setattr__(self, "redemption", redemption)
        if self.frequency not in _FREQUENCIES:
            raise ValueError(f"{self.instrument_id}: frequency must be 1, 2, 4, or 12")
        if face <= 0 or redemption <= 0:
            raise ValueError(f"{self.instrument_id}: face and redemption must be positive")
        if rate < 0:
            raise ValueError(f"{self.instrument_id}: coupon rate cannot be negative")
        if self.maturity <= self.dated:
            raise ValueError(f"{self.instrument_id}: maturity must be after the dated date")
        if self.first_coupon is not None:
            if not self.dated < self.first_coupon < self.maturity:
                raise ValueError(f"{self.instrument_id}: first coupon must sit between dated and maturity")
        if self.yield_convention is YieldConvention.MONEY_MARKET and self.day_count is DayCount.ACT_ACT_ICMA:
            raise ValueError("money-market yield needs an explicit year fraction, not ACT/ACT ICMA")
        if rate == 0 and self.yield_convention is YieldConvention.COMPOUND and self.frequency != 1:
            raise ValueError("zero-coupon compound instruments use frequency 1")


def parse_day_count(value: str) -> DayCount:
    for item in DayCount:
        if item.value == value:
            return item
    raise ValueError(f"unknown day count: {value}")


def parse_business_day(value: str) -> BusinessDayConvention:
    for item in BusinessDayConvention:
        if item.value == value:
            return item
    raise ValueError(f"unknown business-day convention: {value}")


def parse_yield_convention(value: str) -> YieldConvention:
    for item in YieldConvention:
        if item.value == value:
            return item
    raise ValueError(f"unknown yield convention: {value}")


def term_sheet_from_dict(raw: dict) -> TermSheet:
    first = raw.get("first_coupon")
    redemption = raw.get("redemption")
    return TermSheet(
        instrument_id=raw["instrument_id"],
        face=Decimal(str(raw.get("face", "100"))),
        coupon_rate=Decimal(str(raw["coupon_rate"])),
        frequency=int(raw["frequency"]),
        day_count=parse_day_count(raw["day_count"]),
        business_day=parse_business_day(raw["business_day"]),
        dated=date.fromisoformat(raw["dated"]),
        maturity=date.fromisoformat(raw["maturity"]),
        yield_convention=parse_yield_convention(raw.get("yield_convention", "compound")),
        calendar=raw.get("calendar", "mumbai"),
        first_coupon=date.fromisoformat(first) if first else None,
        redemption=Decimal(str(redemption)) if redemption is not None else None,
        z_spread=Decimal(str(raw.get("z_spread", "0"))),
    )
