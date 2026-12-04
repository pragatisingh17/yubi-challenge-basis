"""Latency of the Decimal kernel against the float64 batch kernel on the same terms."""

from __future__ import annotations

import platform
import time
from datetime import date
from decimal import Decimal

from basis.batch import assert_parity, dirty_batch
from basis.calendar import empty_calendar
from basis.engine import prepare_terms
from basis.price import present_value
from basis.term_sheet import BusinessDayConvention, DayCount, TermSheet, YieldConvention


def _percentiles(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    def pick(q: float) -> float:
        index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
        return ordered[index]
    return {"p50_ms": pick(0.50) * 1000, "p95_ms": pick(0.95) * 1000}


def synthetic_book(n: int = 2000) -> tuple[list, list[Decimal]]:
    calendar = empty_calendar()
    settlement = date(2026, 6, 16)
    terms = []
    yields: list[Decimal] = []
    for index in range(n):
        year = 2028 + (index % 15)
        coupon_bps = 400 + (index % 80) * 5
        sheet = TermSheet(
            instrument_id=f"SYN-{index}",
            face=Decimal("100"),
            coupon_rate=Decimal(coupon_bps) / Decimal(10000),
            frequency=2,
            day_count=DayCount.ACT_ACT_ICMA,
            business_day=BusinessDayConvention.UNADJUSTED,
            dated=date(2026, 3, 16),
            maturity=date(year, 3, 16),
            yield_convention=YieldConvention.COMPOUND,
            calendar="none",
        )
        _, compiled = prepare_terms(sheet, settlement, calendar)
        terms.append(compiled)
        yields.append(Decimal("0.065") + Decimal(index % 40) / Decimal(10000))
    return terms, yields


def run_benchmark(n_bonds: int = 2000, trials: int = 21) -> dict:
    terms, yields = synthetic_book(n_bonds)
    parity_gap = assert_parity(terms[:200], yields[:200])
    decimal_times: list[float] = []
    batch_times: list[float] = []
    for _ in range(trials):
        start = time.perf_counter()
        for item, y in zip(terms, yields):
            present_value(item, y)
        decimal_times.append(time.perf_counter() - start)
        start = time.perf_counter()
        dirty_batch(terms, yields)
        batch_times.append(time.perf_counter() - start)
    decimal_stats = _percentiles(decimal_times)
    batch_stats = _percentiles(batch_times)
    batch_p50_s = batch_stats["p50_ms"] / 1000
    return {
        "baseline": "Decimal present-value kernel on the same prebuilt cashflow grid",
        "n_bonds": n_bonds,
        "trials": trials,
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "machine": platform.machine(),
        "system": platform.system(),
        "parity_max_abs_diff_on_200": format(parity_gap, "f"),
        "decimal_p50_ms": round(decimal_stats["p50_ms"], 3),
        "decimal_p95_ms": round(decimal_stats["p95_ms"], 3),
        "batch_p50_ms": round(batch_stats["p50_ms"], 3),
        "batch_p95_ms": round(batch_stats["p95_ms"], 3),
        "batch_bonds_per_second": round(n_bonds / batch_p50_s) if batch_p50_s else None,
        "decimal_bonds_per_second": round(n_bonds / (decimal_stats["p50_ms"] / 1000)),
    }
