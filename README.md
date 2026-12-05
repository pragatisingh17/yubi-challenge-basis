# Basis

Pragati Singh · VIT Bhopal University · 23BAI11161

Basis is a high-precision bond pricing engine for Problem 1 of the Yubi Engineering Campus Challenge. A bond enters as a term sheet. The engine builds the contractual cashflows, discounts them, and reports the price and its risks. Dirty price is the sum of those discounted cashflows. Modified duration, Macaulay duration, convexity, DV01, and yield elasticity are derivatives of that same price.

## Run

The graded command is:

```
make run
```

It builds the Python 3.12 image from the pinned lockfile, prices `data/sample`, and prints the risk report. That container exits well inside the three-minute limit. The same command then starts the desk at http://localhost:8080. Stop the desk with `docker rm -f basis-ui`.

On this machine, without `make`, the equivalent is:

```
docker build -t yubi-challenge-basis:latest .
docker run --rm yubi-challenge-basis:latest
docker rm -f basis-ui
docker run -d --name basis-ui -p 8080:8080 yubi-challenge-basis:latest python -m basis.web
```

Tests:

```
python -m pytest
```

A local run without Docker, from this directory:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m pip install --no-deps .
.venv\Scripts\python -m basis
```

## What a price means

The user supplies a term sheet, a settlement date, and either a yield or the sample discount curve.

1. The schedule rolls the coupon dates from the maturity, or from an explicit first coupon when the sheet has an odd front stub.
2. Accrual dates stay on that grid. Payment dates move under Following, Modified Following, Preceding, or Unadjusted, using the Mumbai holiday calendar when the sheet asks for it.
3. A regular coupon is face times the annual rate divided by the frequency. A stub coupon is that amount scaled by the day-count length of the stub over its quasi-period.
4. Accrued interest is the coupon times the elapsed day-count fraction. It is zero on a coupon date and never larger than the current coupon.
5. The yield kernel discounts on the coupon-period grid. On a coupon date, a bond priced at its own coupon is par. Between coupon dates, dirty price at that yield is face times (1 + y/f) raised to the fraction of the period still remaining. Clean price is dirty minus linear accrued.
6. The curve kernel converts annual zero rates to discount factors, interpolates log-linearly, and holds the end rate flat outside the pillars. Time on the curve is ACT/365F to the payment date. A Z-spread on the sheet is a constant spread over that curve.
7. Yield to maturity is the yield that reprices the curve’s dirty price. DV01 is the price decline for a one basis-point rise in that yield, per 100 face. Elasticity is (dP/dy) · (y/P), checked against a central finite difference of the same function.

The rupee invoice rounds the dirty consideration once, half up, to one paisa. Clean and accrued are not rounded separately, because that is how a paisa appears or disappears.

## Conventions

| Instrument in the sample | Day count | Yield | Business day |
|---|---|---|---|
| Listed NCD | ACT/ACT ICMA | Compound, coupon frequency | Modified Following, Mumbai |
| G-sec | 30E/360 FIMMDA, February month-end counts as the 30th | Compound | Modified Following, Mumbai |
| Odd-first NCD | ACT/ACT ICMA, stub over the quasi-period | Compound | Unadjusted |
| 91-day T-bill | ACT/365F | Money market, one cashflow | Unadjusted |

Also implemented, and selected by the term sheet rather than by a global switch: ACT/360, 30/360 US, and 30E/360.

The sample calendar is the NSE equity holiday list for Mumbai in 2026. Weekends are closed by the calendar. Years without a published list close on weekends only.

## Repository

```
yubi-challenge-basis/
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── Makefile
├── pyproject.toml
├── requirements.lock
├── render.yaml
├── src/basis/
│   ├── term_sheet.py    # the bond is a sheet
│   ├── daycount.py
│   ├── calendar.py
│   ├── schedule.py
│   ├── curve.py
│   ├── price.py         # one present-value function
│   ├── risk.py          # derivatives of that function
│   ├── batch.py         # float64 kernel, parity-gated
│   ├── engine.py
│   └── web.py           # the desk
├── data/sample/
├── benches/bench.py
└── tests/
```

## Invariants the tests lock

- Dirty price equals clean price plus accrued interest.
- The sum of discounted cashflows equals dirty price.
- The same inputs always produce the same result.
- A higher yield produces a lower price, including a negative yield.
- On a coupon date, accrued interest is zero and a par bond prices at par.
- The batch kernel stays within 1e-8 per 100 face of the Decimal kernel.
- Edge cases in the suite, not only in this page: 29 February, a 31st under 30E/360, settlement on a coupon date, an odd first coupon, a two-year zero, and Modified Following on Saturday 31 January 2026, which must step back to 30 January.

## Sample book

Settlement 16 March 2026. Notional INR 10,00,000. The zero curve is illustrative. It is not a live FBIL fix.

| Instrument | Dirty / 100 | Accrued / 100 | Yield | DV01 / 100 | Consideration (INR) |
|---|---:|---:|---:|---:|---:|
| NCD-726-2029 | 101.696923 | 2.707459 | 7.6246% | 0.02721 | 10,16,969.23 |
| GSEC-718-2032 | 102.481608 | 1.216611 | 6.9099% | 0.04772 | 10,24,816.08 |
| NCD-STUB-2029 | 101.206309 | 1.215470 | 7.9721% | 0.02888 | 10,12,063.09 |
| TBILL-91D | 98.476803 | 0 | 6.2040% | 0.00242 | 9,84,768.03 |

The May 2026 coupon of NCD-726-2029 accrues to 1 May and pays on 4 May, because 1 May is Maharashtra Day and the sheet uses Modified Following.

## Benchmark

Baseline: Decimal present-value kernel on the same prebuilt grid, 2,000 semi-annual bullets, 21 trials, CPython 3.11.9, Windows AMD64.

| Kernel | p50 | p95 | Bonds / second |
|---|---:|---:|---:|
| Decimal | 1190.769 ms | 1225.420 ms | 1,680 |
| float64 batch | 14.038 ms | 15.129 ms | 142,473 |

The batch path is about 85 times the baseline. The parity gap on 200 bonds was 1.9e-13. At ten times this book the Decimal kernel is the limit, about 12 seconds for 20,000 bonds, against about 0.14 seconds batched. The schedule is built once and shared, so a day-count fix cannot drift between the two kernels.

## Host the desk

Render sets `PORT` and the image starts the desk. `make run` does not set `PORT`, so the graded container still prices the book and exits.

1. Sign in at https://render.com with the GitHub account `pragatisingh17`.
2. New, then Blueprint, and select `pragatisingh17/yubi-challenge-basis`.
3. Apply `render.yaml`.

The free instance sleeps when idle. The first open after that takes about a minute.
