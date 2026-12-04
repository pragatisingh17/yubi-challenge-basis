# Problem 1 — High-Precision Bond Pricing Engine

Candidate Name: Pragati Singh
Institution & Roll Identifier: [College Name | Roll Number]
GitHub Repository Link: https://github.com/pragatisingh17/yubi-challenge-basis
Target Commit Hash: the commit that contains this file, reported to the coordinator

## 1. Problem Definition

Basis prices an Indian bond from its term sheet. The sheet names the coupon, day count, business-day rule, and calendar. The engine builds the contractual cashflows, discounts them, and reports clean price, dirty price, accrued interest, yield, duration, convexity, DV01, and the yield elasticity of price. Elasticity is (dP/dy)·(y/P). That is the reading of "price elasticity of demand" a pricing engine can defend: the price response to yield. A sovereign discount curve plus a Z-spread marks a corporate NCD. Every risk number is a derivative of the same price function.

## 2. Solution Approach with usecase

A user drops term sheets, the Mumbai holiday calendar, and a zero curve into data/sample and runs `make run`. The report prices each bond per 100 face and prints the dirty consideration on a stated notional, rounded once to one paisa. The Decimal kernel is the reference. The float64 kernel is rejected if dirty price moves by more than 1e-8 per 100. Yield discounting follows the coupon grid. The curve discounts to the payment date, so a 1 May 2026 Maharashtra Day coupon pays on 4 May. Implied YTM reprices the curve dirty price.

## 3. User Interface Design

There is no graphical interface. The contract is the JSON sample book and `out/risk_report.json`. The command prints dirty price, accrued interest, YTM, DV01, and the rupee consideration for each instrument.

## 4. System Architecture & Technical Approach

Dirty price is the sum of discounted contractual cashflows. ACT/ACT ICMA is the listed-NCD convention SEBI requires. G-secs use 30E/360 with the FIMMDA rule that the last day of February counts as the 30th. T-bills use ACT/365F and a money-market yield. ACT/360, 30/360 US, and 30E/360 are on the sheet as well.

A regular coupon is face times rate over frequency. A stub scales that by the day-count ratio of the stub to its quasi-period. Accrued interest is linear in the day count. On a coupon date, yield equal to coupon prices the bond at par. Between dates, dirty price equals face·(1+y/f)^(1−w), and clean price is dirty minus linear accrued.

The curve is log-linear in discount factor, flat in zero rate outside the pillars, clocked ACT/365F. Duration, convexity, DV01, and elasticity are analytic derivatives, and elasticity is checked by a central finite difference.

## 5. Invariants, Concurrency & Edge Conditions

Published dirty equals clean plus accrued. Accrued is zero on a coupon date and stays inside one coupon. The same inputs always produce the same output. A higher yield produces a lower price, including a negative yield. The sum of published present values equals dirty price. The batch kernel stays within 1e-8. The invoice rounds dirty proceeds once, half up, to one paisa.

The suite covers 29 February, a 31st under 30E/360, settlement on a coupon date, an odd first coupon, a two-year zero, a negative yield, and Modified Following on Saturday 31 January 2026, which must return to 30 January instead of rolling into February. Each call is a pure function of the sheet, the curve, and the settlement date.

## 6. Empirical Benchmarks & Performance Metrics

Baseline: Decimal present-value kernel, same prebuilt grid, 2,000 semi-annual bullets, 21 trials, CPython 3.11.9, Windows AMD64. Decimal p50 1190.769 ms, p95 1225.420 ms, 1,680 bonds/second. Batch p50 14.038 ms, p95 15.129 ms, 142,473 bonds/second, about 85 times the baseline. Parity on 200 bonds: 1.9e-13. Sample settlement is 16 March 2026 on an illustrative curve, not a live FBIL fix. NCD 7.26% of 2029: dirty 101.696923, YTM 7.6246%. G-sec 7.18% of 2032: dirty 102.481608. 91-day bill: dirty 98.476803.

## 7. Trade-Off Analysis & Scalability Limits

One schedule builder feeds both kernels, so a day-count correction cannot land in only one path. The fast path vectorizes the discount; it does not reimplement the calendar. Publication stops at 12 decimal places per 100 so the invoice identity holds for a 28-digit reader. The 42-digit intermediates stay inside the kernel.

At 10×, Decimal pricing is the limit: about 12 seconds for 20,000 bonds here, against about 0.14 seconds batched. Next step: compile each book once, and add pillar bumps only if risk is required by curve node rather than by yield.

## 8. AI Assistance Audit Log

An LLM coding assistant was used while writing the library. The first published price kept 42-digit Decimals. Subtracting dirty, clean, and accrued in the default 28-digit context left a residual near 1e-27, so the invoice identity failed although the algebra was right. Published prices now stop at 12 decimal places, the last cashflow absorbs the rounding residual, and `tests/test_invariants.py::test_dirty_equals_clean_plus_accrued` locks the identity.
