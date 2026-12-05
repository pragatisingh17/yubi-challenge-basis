# Problem 1 — High-Precision Bond Pricing Engine

Candidate Name: Pragati Singh
Institution & Roll Identifier: VIT Bhopal University | 23BAI11161
GitHub Repository Link: https://github.com/pragatisingh17/yubi-challenge-basis
Target Commit Hash: the commit that contains this file, reported to the coordinator

## 1. Problem Definition

A bond is a term sheet, not a stored price. Basis expands it into contractual cashflows under a stated day-count and Mumbai holiday calendar, discounts them, and reports clean price, dirty price, accrued interest, yield, duration, convexity, DV01, and yield elasticity. Elasticity is (dP/dy)·(y/P), the price response to yield. A corporate NCD is the discount curve plus a Z-spread. Every risk figure is a derivative of that dirty price.

## 2. Solution Approach with usecase

The user puts term sheets, the holiday calendar, and zero-rate pillars in `data/sample` and runs `make run`. The command builds a pinned Python 3.12 image, prices the book per 100 face, and prints the dirty consideration, rounded once to one paisa.

Two kernels share one schedule. The reference uses `decimal.Decimal`. The float64 kernel is rejected if dirty price moves by more than 1e-8 per 100 face. Yield discounting follows the coupon grid, so a par bond is exact on a coupon date. The curve discounts to the payment date. The 1 May 2026 coupon accrues to 1 May and pays on 4 May. Implied yield reprices the curve dirty price.

## 3. User Interface Design

The desk is one page. A sample bond fills the coupon, frequency, day count, business-day rule, calendar, dates, Z-spread, settlement, and notional. The user marks from the curve or types a yield. The ticket shows dirty, clean, and accrued price, yield, duration, DV01, elasticity, the rupee consideration, and each cashflow. The page calls the library.

## 4. System Architecture & Technical Approach

Dirty price is the sum of discounted contractual cashflows. Listed NCDs use ACT/ACT ICMA. G-secs use 30E/360, and the last day of February counts as the 30th. A single-cashflow bill uses ACT/365F and a money-market yield. ACT/360, 30/360 US, and plain 30E/360 sit on the sheet.

A regular coupon is face times rate over frequency. A stub scales it by the stub’s day-count length over the quasi-period. Accrued interest is linear in that fraction and is zero on a coupon date. Between dates, at a yield equal to the coupon, dirty price is face·(1+y/f)^(1−w). Clean price is dirty minus linear accrued. The curve is log-linear in discount factor, flat in the end zero rate outside the pillars. Duration, convexity, DV01, and elasticity are analytic derivatives. Elasticity is checked by a central finite difference. DV01 is the price decline per basis point, per 100 face.

## 5. Invariants, Concurrency & Edge Conditions

Published dirty equals clean plus accrued. Accrued stays inside one coupon. A higher yield produces a lower price, including a negative yield. Present values sum to dirty price. The batch kernel stays within 1e-8. The invoice rounds dirty proceeds once, half up, to one paisa. Publication at 12 decimal places keeps that identity for a 28-digit reader.

The suite covers 29 February, a 31st under 30E/360, settlement on a coupon date, an odd first coupon, a two-year zero, a negative yield, and Modified Following on Saturday 31 January 2026, which must return to 30 January. Each call is a pure function of the sheet, the curve, and the settlement. Prices are computed, not looked up.

## 6. Empirical Benchmarks & Performance Metrics

Baseline: Decimal kernel, same prebuilt grid, 2,000 semi-annual bullets, 21 trials, CPython 3.11.9, Windows AMD64. Decimal p50 1190.769 ms, p95 1225.420 ms, 1,680 bonds/second. Batch p50 14.038 ms, p95 15.129 ms, 142,473 bonds/second, about 85 times the baseline. Parity on 200 bonds was 1.9e-13. In Docker the sample book finished in about 30 seconds.

Settlement 16 March 2026, illustrative curve, notional INR 10,00,000. NCD 7.26% of 2029, 85 bp Z-spread: dirty 101.696923, yield 7.6246%, consideration 10,16,969.23. G-sec 7.18% of 2032: dirty 102.481608. Odd-first NCD: dirty 101.206309. Ninety-one-day bill: dirty 98.476803, accrued zero.

## 7. Trade-Off Analysis & Scalability Limits

One schedule feeds both kernels, so a convention fix cannot land in only one path. The fast path vectorizes the discount. Yield risk is analytic. Pillar risk would be a later measure, not a second price.

At 10×, Decimal pricing takes about 12 seconds for 20,000 bonds here, against about 0.14 seconds batched. Compile the book once and keep the float64 kernel behind the parity gate.

## 8. AI Assistance Audit Log

An LLM coding assistant was used while writing the library. The first published price kept 42-digit Decimals. Subtracting dirty, clean, and accrued in the default 28-digit context left a residual near 1e-27, so the invoice identity failed although the algebra was right. Prices are now published at 12 decimal places, the last cashflow absorbs the residual, and `tests/test_invariants.py::test_dirty_equals_clean_plus_accrued` locks the identity.
