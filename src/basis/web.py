"""Local pricing desk. The page calls the same price function as the batch run."""

from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from basis.calendar import empty_calendar, load_calendar
from basis.cli import _flow, _money, sample_dir
from basis.curve import load_curve
from basis.engine import price_bond
from basis.term_sheet import term_sheet_from_dict


class Desk:
    def __init__(self, root: Path | None = None) -> None:
        root = root or sample_dir()
        book = json.loads((root / "book.json").read_text(encoding="utf-8"))
        self.book = book
        self.curve = load_curve(root / book["curve"])
        mumbai = load_calendar(root / book["calendar"])
        self.calendars = {"mumbai": mumbai, "none": empty_calendar()}

    def sample(self) -> dict:
        return {
            "settlement": self.book["settlement"],
            "notional": self.book["notional"],
            "curve_as_of": self.curve.as_of.isoformat(),
            "bonds": self.book["bonds"],
        }

    def quote(self, payload: dict) -> dict:
        sheet = term_sheet_from_dict(payload["sheet"])
        calendar = self.calendars.get(sheet.calendar)
        if calendar is None:
            raise ValueError(f"no calendar named {sheet.calendar}")
        settlement = date.fromisoformat(payload.get("settlement") or self.book["settlement"])
        notional = Decimal(str(payload.get("notional") or self.book["notional"]))
        if payload.get("use_curve", True):
            result = price_bond(sheet, settlement, calendar, curve=self.curve)
        else:
            if payload.get("yield") in (None, ""):
                raise ValueError("enter a yield, or mark the bond from the curve")
            result = price_bond(sheet, settlement, calendar, yield_=Decimal(str(payload["yield"])))
        if result.dirty - result.clean - result.accrued != 0:
            raise RuntimeError("dirty price identity failed")
        return {
            "instrument_id": result.instrument_id,
            "settlement": result.settlement.isoformat(),
            "marked_from": result.marked_from,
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
            "notional_inr": _money(notional),
            "cashflows": [_flow(flow) for flow in result.cashflows],
        }


def build_handler(desk: Desk, page: bytes):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/", "/index.html"):
                self._send(200, page, "text/html; charset=utf-8")
                return
            if self.path == "/api/sample":
                self._send(200, json.dumps(desk.sample()).encode(), "application/json")
                return
            self._send(404, b"not found", "text/plain")

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/price":
                self._send(404, b"not found", "text/plain")
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
                quoted = desk.quote(body)
            except Exception as exc:  # noqa: BLE001 — the desk shows the reason
                payload = json.dumps({"error": str(exc)}).encode()
                self._send(400, payload, "application/json")
                return
            self._send(200, json.dumps(quoted).encode(), "application/json")

        def log_message(self, fmt: str, *args) -> None:
            return

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main() -> None:
    page_path = Path(__file__).resolve().parent / "static" / "index.html"
    page = page_path.read_bytes()
    desk = Desk()
    port = int(os.environ.get("PORT") or os.environ.get("BASIS_PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), build_handler(desk, page))
    print(f"Basis desk http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
