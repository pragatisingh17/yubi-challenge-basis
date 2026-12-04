"""Price the sample book, check the invoice identity, and record kernel latency."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from basis.batch import max_abs_parity_gap
from basis.benchmark import run_benchmark
from basis.calendar import HolidayCalendar, empty_calendar, load_calendar
from basis.curve import load_curve
from basis.engine import prepare_terms, price_bond
from basis.term_sheet import term_sheet_from_dict


def sample_dir() -> Path:
    candidate = Path.cwd() / "data" / "sample"
    if candidate.exists():
        return candidate
    return Path(__file__).resolve().parents[2] / "data" / "sample"


def _money(value: Decimal) -> str:
    return format(value, "f")


def _flow(flow) -> dict:
    return {
        "payment_date": flow.payment_date.isoformat(),
        "accrual_start": flow.accrual_start.isoformat(),
        "accrual_end": flow.accrual_end.isoformat(),
        "amount": _money(flow.amount),
        "discount_factor": _money(flow.discount_factor),
        "present_value": _money(flow.present_value),
    }


def build_report(root: Path | None = None) -> dict:
    root = root or sample_dir()
    book = json.loads((root / "book.json").read_text(encoding="utf-8"))
    settlement = date.fromisoformat(book["settlement"])
    notional = Decimal(str(book["notional"]))
    curve = load_curve(root / book["curve"])
    mumbai = load_calendar(root / book["calendar"])
    calendars = {"mumbai": mumbai, "none": empty_calendar()}
    rows = []
    parity_terms = []
    parity_yields = []
    for raw in book["bonds"]:
        sheet = term_sheet_from_dict(raw)
        calendar = calendars.get(sheet.calendar)
        if calendar is None:
            raise ValueError(f"no calendar loaded for {sheet.calendar}")
        result = price_bond(sheet, settlement, calendar, curve=curve)
        gap = result.dirty - result.clean - result.accrued
        if gap != 0:
            raise RuntimeError(f"{sheet.instrument_id}: dirty price identity failed by {gap}")
        periods, terms = prepare_terms(sheet, settlement, calendar)
        del periods
        parity_terms.append(terms)
        parity_yields.append(result.ytm)
        rows.append(
            {
                "instrument_id": result.instrument_id,
                "marked_from": result.marked_from,
                "day_count": sheet.day_count.value,
                "yield_convention": sheet.yield_convention.value,
                "dirty_per_100": _money(result.dirty),
                "clean_per_100": _money(result.clean),
                "accrued_per_100": _money(result.accrued),
                "ytm": _money(result.ytm),
                "modified_duration": _money(result.modified_duration),
                "macaulay_duration": _money(result.macaulay_duration),
                "convexity": _money(result.convexity),
                "dv01_per_100": _money(result.dv01),
                "elasticity": _money(result.elasticity),
                "consideration_inr": _money(result.consideration(notional)),
                "cashflows": [_flow(flow) for flow in result.cashflows],
            }
        )
    parity = max_abs_parity_gap(parity_terms, parity_yields)
    if parity > Decimal("1e-8"):
        raise RuntimeError(f"batch parity failed by {parity}")
    return {
        "engine": "basis",
        "author": "Pragati Singh",
        "settlement": settlement.isoformat(),
        "curve_as_of": curve.as_of.isoformat(),
        "notional_inr": _money(notional),
        "invoice_rule": "Consideration rounds the dirty proceeds once, half up, to one paisa.",
        "bonds": rows,
        "batch_parity_max_abs_diff": _money(parity),
        "benchmark": run_benchmark(),
    }


def main() -> None:
    report = build_report()
    out = Path.cwd() / "out"
    out.mkdir(exist_ok=True)
    destination = out / "risk_report.json"
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"settlement {report['settlement']}")
    for bond in report["bonds"]:
        print(
            f"{bond['instrument_id']:16} dirty {Decimal(bond['dirty_per_100']):12.6f}"
            f"  accrued {Decimal(bond['accrued_per_100']):10.6f}"
            f"  ytm {Decimal(bond['ytm']):9.6f}"
            f"  dv01 {Decimal(bond['dv01_per_100']):8.5f}"
            f"  inr {bond['consideration_inr']}"
        )
    bench = report["benchmark"]
    print(
        f"parity {report['batch_parity_max_abs_diff']}"
        f"  decimal p50 {bench['decimal_p50_ms']} ms"
        f"  batch p50 {bench['batch_p50_ms']} ms"
        f"  batch {bench['batch_bonds_per_second']} bonds/s"
    )
    print(f"wrote {destination}")
