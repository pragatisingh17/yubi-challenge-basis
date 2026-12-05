# Problem 1 — High-Precision Bond Pricing Engine

Candidate Name: Pragati Singh
Institution & Roll Identifier: VIT Bhopal University | 23BAI11161
GitHub Repository Link: https://github.com/pragatisingh17/yubi-challenge-basis
Target Commit Hash: the SHA of this commit, sent to the coordinator

## 1. Problem Definition

- A bond is a term sheet. The price is computed from its cashflows, not read from a table.
- Inputs are coupon, frequency, day count, business-day rule, holiday calendar, dates, settlement, and a yield or a discount curve plus a Z-spread.
- Outputs are clean price, dirty price, accrued interest, yield, duration, convexity, DV01, and yield elasticity.
- Elasticity is (dP/dy)·(y/P). Every risk figure is a derivative of that dirty price.

## 2. Solution Approach with usecase

- The user puts term sheets, the Mumbai calendar, and zero pillars in `data/sample` and runs `make run`.
- The image builds from the pinned lockfile, prices the book per 100 face, prints the INR consideration, and exits inside three minutes. The same command starts the desk at http://localhost:8080.
- Live desk: https://yubi-challenge-basis.onrender.com. The user loads a sample bond or edits the sheet, marks from the curve or types a yield, and reads the ticket.
- Request path: `term_sheet_from_dict` → `build_schedule` → `present_value` or `dirty_from_curve` → `imply_yield` → `risk_from_yield` → `price_bond`.
- Trade-off: one schedule feeds a Decimal kernel and a float64 batch kernel. The batch price is rejected above 1e-8 per 100 face, so a day-count fix cannot land in only one path.

## 3. User Interface Design

- One page. Sample buttons fill coupon, frequency, day count, business-day rule, calendar, dates, Z-spread, settlement, and notional.
- The ticket shows dirty, clean, and accrued price, yield, duration, DV01, elasticity, the rupee consideration, and each cashflow.
- The page calls `Desk.quote`, which calls `price_bond`. The browser has no second formula.

## 4. System Architecture & Technical Approach

- `TermSheet` is the contract. `Period` is one accrual window and its payment date. `DiscountTerms` is the shared discount grid. `Curve` stores pillar discount factors.
- `build_schedule` rolls dates with `add_months`. Payment dates use Following, Modified Following, Preceding, or Unadjusted.
- A regular coupon is face × rate / frequency. A stub scales it by day-count(stub) / day-count(quasi-period). Accrued interest is linear and is zero on a coupon date.
- On a coupon date, yield = coupon implies dirty = face. Between dates, dirty = face·(1+y/f)^(1−w). Clean = dirty − accrued.
- The curve maps annual zeros to discount factors, interpolates log-linearly, and holds the end zero flat. Curve time is ACT/365F to the payment date. Implied yield reprices that dirty price. DV01 is the decline for +1 bp per 100 face.
- Reference math is `decimal.Decimal` at precision 42. The batch path is NumPy float64. Figures publish at 12 decimal places. Day counts are ACT/ACT ICMA, ACT/365F, ACT/360, 30/360 US, 30E/360, and 30E/360 FIMMDA. The invoice rounds dirty proceeds once, half up, to one paisa.

## 5. Invariants, Concurrency & Edge Conditions

- Dirty equals clean plus accrued. Cashflows sum to dirty. Accrued stays inside one coupon. A higher yield gives a lower price, including a negative yield. The batch kernel stays within 1e-8.
- Each call is a pure function of the sheet, the curve, and the settlement.
- Tests cover 29 February, a 31st under 30E/360, settlement on a coupon date, an odd first coupon, a two-year zero, and Modified Following on Saturday 31 January 2026, which returns 30 January.

## 6. Empirical Benchmarks & Performance Metrics

- Baseline: Decimal kernel, same prebuilt grid, 2,000 semi-annual bullets, 21 trials, CPython 3.11.9, Windows AMD64.
- Decimal: p50 1190.769 ms, p95 1225.420 ms, 1,680 bonds/second. Batch: p50 14.038 ms, p95 15.129 ms, 142,473 bonds/second, about 85×. Parity on 200 bonds was 1.9e-13. The Docker sample run is about 30 seconds.
- Settlement 16 March 2026, illustrative curve, notional INR 10,00,000. NCD 7.26% 2029, 85 bp: dirty 101.696923, yield 7.6246%, INR 10,16,969.23. G-sec 7.18% 2032: dirty 102.481608. Odd-first NCD: dirty 101.206309. 91-day bill: dirty 98.476803, accrued 0.

## 7. Trade-Off Analysis & Scalability Limits

- Yield risk is analytic. The shared schedule costs memory and stops the two kernels from drifting.
- At 10×, Decimal pricing is about 12 seconds for 20,000 bonds. The batch kernel is about 0.14 seconds. Keep float64 behind the parity gate and use Decimal only when a bond fails it.

## 8. AI Assistance Audit Log

- An LLM coding assistant was used while writing the library.
- The first price kept 42-digit Decimals. Dirty minus clean minus accrued in the default 28-digit context left a residual near 1e-27, so the identity failed although the algebra was right.
- Prices now publish at 12 decimal places, the last cashflow absorbs the residual, and `tests/test_invariants.py::test_dirty_equals_clean_plus_accrued` locks it.
