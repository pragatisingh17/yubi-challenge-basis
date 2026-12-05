# Basis

Problem 1 — High-Precision Bond Pricing Engine

Pragati Singh · VIT Bhopal University · 23BAI11161

Basis prices a bond from its term sheet. It builds the contractual cashflows, discounts them, and reports clean price, dirty price, accrued interest, yield, duration, convexity, DV01, and yield elasticity. Risk figures are derivatives of that dirty price.

Live demo: https://yubi-challenge-basis.onrender.com

Repository: https://github.com/pragatisingh17/yubi-challenge-basis

## Run

The graded command is:

```
make run
```

It does four things:

1. `docker build` from `requirements.lock` and `Dockerfile` (Python 3.12).
2. `docker run --rm` prices `data/sample` and prints the report. This container exits inside three minutes.
3. Starts the desk in a second container, `basis-ui`.
4. Prints `Desk http://localhost:8080`.

Stop the desk with `docker rm -f basis-ui`.

Tests:

```
make test
```

Without Make, from this directory:

```
docker build -t yubi-challenge-basis:latest .
docker run --rm yubi-challenge-basis:latest
docker rm -f basis-ui
docker run -d --name basis-ui -p 8080:8080 yubi-challenge-basis:latest python -m basis.web
```

Without Docker:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m pip install --no-deps .
.venv\Scripts\python -m basis
.venv\Scripts\python -m basis.web
```

`python -m basis` prints the sample report. `python -m basis.web` serves the desk on port 8080, or on `PORT` when a host sets it. Render uses that and serves https://yubi-challenge-basis.onrender.com.

## Architecture

```
term sheet + holiday calendar
        │
        ▼
  build_schedule          one accrual grid, payment dates adjusted
        │
        ├─ yield path: discount_terms → present_value (Decimal)
        │
        └─ curve path: dirty_from_curve → imply_yield
                │
                ▼
         risk_from_yield   duration, convexity, DV01, elasticity
                │
                ▼
          PricingResult    published price, cashflows, INR consideration
```

The float64 batch kernel (`dirty_batch`) reads the same `DiscountTerms`. It is accepted only when dirty price stays within 1e-8 per 100 face of the Decimal result.

Execution flow for one bond:

1. `term_sheet_from_dict` validates the sheet.
2. `build_schedule` rolls coupon dates and applies the business-day rule.
3. `accrued_interest` is the current coupon times the elapsed day-count fraction.
4. A typed yield is discounted on the coupon-period grid by `present_value`.
5. A curve mark converts annual zeros to discount factors, interpolates log-linearly, and adds the sheet Z-spread. Time is ACT/365F to the payment date. `imply_yield` then finds the yield that reprices that dirty price.
6. `risk_from_yield` differentiates the same price function.
7. `price_bond` publishes the result at 12 decimal places. The rupee consideration rounds the dirty proceeds once, half up, to one paisa.

On a coupon date, yield equal to the coupon gives dirty price equal to face. Between coupon dates, dirty price at that yield is face × (1 + y/f)^(1−w). Clean price is dirty minus linear accrued.

## Functions

| Module | Function | Role |
|---|---|---|
| `term_sheet.py` | `TermSheet`, `term_sheet_from_dict` | Coupon, dates, day count, business day, yield convention, Z-spread |
| `daycount.py` | `day_count_days`, `year_fraction` | ACT/ACT ICMA, ACT/365F, ACT/360, 30/360 US, 30E/360, 30E/360 FIMMDA |
| `calendar.py` | `HolidayCalendar.adjust`, `load_calendar` | Following, Modified Following, Preceding, Unadjusted |
| `schedule.py` | `build_schedule`, `add_months` | Accrual periods, stub coupons, payment dates |
| `curve.py` | `Curve.discount_factor`, `load_curve` | Log-linear discount factors, flat end zero |
| `price.py` | `accrued_interest`, `present_value`, `dirty_from_curve`, `imply_yield` | One present-value function |
| `risk.py` | `risk_from_yield` | Modified duration, Macaulay duration, convexity, DV01, elasticity |
| `batch.py` | `dirty_batch`, `assert_parity` | float64 kernel and the 1e-8 gate |
| `engine.py` | `price_bond` | Public entry point |
| `cli.py` | `build_report` | Sample book, parity gate, benchmark |
| `web.py` | `Desk.quote` | Desk API used by the page |
| `benchmark.py` | `run_benchmark` | p50, p95, bonds per second |

`price_bond(sheet, settlement, curve=None, yield_=None, holidays=None, notional=Decimal("100"))` returns a `PricingResult`.

## Sample

Settlement 16 March 2026. Notional INR 10,00,000. The zero curve in `data/sample/curve.json` is illustrative.

| Instrument | Dirty / 100 | Yield | Consideration (INR) |
|---|---:|---:|---:|
| NCD-726-2029 | 101.696923 | 7.6246% | 10,16,969.23 |
| GSEC-718-2032 | 102.481608 | 6.9099% | 10,24,816.08 |
| NCD-STUB-2029 | 101.206309 | 7.9721% | 10,12,063.09 |
| TBILL-91D | 98.476803 | 6.2040% | 9,84,768.03 |

## Benchmark

CPython 3.11.9, Windows AMD64, 2,000 semi-annual bullets, 21 trials. Same prebuilt grid for both kernels.

| Kernel | p50 | p95 | Bonds / second |
|---|---:|---:|---:|
| Decimal | 1190.769 ms | 1225.420 ms | 1,680 |
| float64 batch | 14.038 ms | 15.129 ms | 142,473 |

## Layout

```
yubi-challenge-basis/
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── Makefile
├── requirements.lock
├── src/basis/
├── data/sample/
├── benches/bench.py
└── tests/
```
