"""Log-linear discount factors. The curve clocks time on ACT/365F from its as-of date."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from basis.daycount import year_fraction
from basis.term_sheet import DayCount


@dataclass(frozen=True)
class Curve:
    as_of: date
    pillars: tuple[tuple[date, Decimal], ...]

    def __post_init__(self) -> None:
        if not self.pillars:
            raise ValueError("curve needs at least one pillar")
        ordered = tuple(sorted((day, Decimal(rate)) for day, rate in self.pillars))
        dates = [day for day, _ in ordered]
        if dates != sorted(set(dates)):
            raise ValueError("curve pillars must be unique dates")
        if any(day <= self.as_of for day in dates):
            raise ValueError("every pillar must be after the curve as-of date")
        if any(rate <= Decimal("-0.999999") for _, rate in ordered):
            raise ValueError("zero rate leaves no positive discount base")
        object.__setattr__(self, "pillars", ordered)

    def time(self, day: date) -> Decimal:
        if day < self.as_of:
            raise ValueError("cannot discount a date before the curve as-of")
        return year_fraction(DayCount.ACT_365F, self.as_of, day)

    def discount_factor(self, day: date, z_spread: Decimal = Decimal(0)) -> Decimal:
        t = self.time(day)
        base = self._df_at(t)
        spread = Decimal(z_spread)
        if spread == 0:
            return base
        return base / (Decimal(1) + spread) ** t

    def _df_at(self, t: Decimal) -> Decimal:
        knots = [(self.time(day), rate) for day, rate in self.pillars]
        if t == 0:
            return Decimal(1)
        if t <= knots[0][0] or len(knots) == 1:
            return _df_from_zero(knots[0][1], t)
        if t >= knots[-1][0]:
            return _df_from_zero(knots[-1][1], t)
        for (t1, z1), (t2, z2) in zip(knots, knots[1:]):
            if t1 <= t <= t2:
                df1 = _df_from_zero(z1, t1)
                df2 = _df_from_zero(z2, t2)
                if t == t1:
                    return df1
                if t == t2:
                    return df2
                weight = (t - t1) / (t2 - t1)
                log_df = df1.ln() + weight * (df2.ln() - df1.ln())
                return log_df.exp()
        raise RuntimeError("curve interpolation missed every segment")


def _df_from_zero(zero: Decimal, t: Decimal) -> Decimal:
    return (Decimal(1) + zero) ** (-t)


def curve_from_dict(raw: dict) -> Curve:
    pillars = tuple(
        (date.fromisoformat(item["date"]), Decimal(str(item["zero_rate"])))
        for item in raw["pillars"]
    )
    return Curve(as_of=date.fromisoformat(raw["as_of"]), pillars=pillars)


def load_curve(path) -> Curve:
    return curve_from_dict(json.loads(path.read_text(encoding="utf-8")))
