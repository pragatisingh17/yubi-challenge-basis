# Basis

Author: Pragati Singh

Basis prices a bond as the sum of its discounted contractual cashflows. Modified duration, convexity, DV01, and yield elasticity are derivatives of that same price.

## Architecture

A term sheet names the coupon, day-count, business-day rule, and calendar. The schedule builder expands it into accrual periods. Payment dates move with the business-day rule. Accrual dates stay on the term-sheet grid.

Two discount clocks share those cashflows:

- The yield kernel discounts on the coupon-period grid. A regular coupon is face times rate over frequency. Accrued interest is linear in the day-count fraction of the current period. On a coupon date, a bond priced at its own coupon is par. Between coupon dates the closed form is face times (1 + y/f) raised to the remaining period fraction, and clean price is dirty minus linear accrued.
- The curve kernel is log-linear in discount factor, clocked ACT/365F, plus a Z-spread. It discounts to the payment date, so a coupon dated 1 May 2026 (Maharashtra Day) accrues to 1 May and pays on 4 May.

The Decimal kernel is the reference. The NumPy float64 kernel prices a book and is rejected when dirty price differs by more than 1e-8 per 100 face. Published figures are stored at 12 decimal places so the identity dirty = clean + accrued survives a 28-digit consumer. The rupee invoice rounds the dirty consideration once, half up, to one paisa.

Day counts: ACT/ACT ICMA (listed NCDs), 30E/360 FIMMDA (G-secs, last day of February counts as the 30th), ACT/365F (T-bills and the curve), ACT/360, 30/360 US, and 30E/360. Business days: Following, Modified Following, Preceding, Unadjusted. The sample calendar is the NSE equity holiday list for Mumbai in 2026.

## Run

Graded command:

```
make run
```

That builds the Python 3.12 image, prices `data/sample`, and prints the risk report. The pricing container exits well inside 3 minutes. The same command then starts the desk at http://localhost:8080. Stop the desk with `docker rm -f basis-ui`.

## Host the desk

Render runs the same image and starts `python -m basis.web`. The image command used by `make run` is unchanged.

1. Sign in at https://render.com and connect the GitHub account `pragatisingh17`.
2. New → Blueprint, and select `pragatisingh17/yubi-challenge-basis`.
3. Apply `render.yaml`. Render builds the Dockerfile and opens a public URL.

The free service sleeps when idle. The first open after that takes about a minute.

Local equivalent, from this directory:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m pip install --no-deps .
.venv\Scripts\python -m basis
```

Tests:

```
python -m pytest
```

## Sample result

Settlement 16 March 2026. Curve zeros are illustrative, not a live FBIL fix. Notional INR 10,00,000.

| Instrument | Dirty / 100 | Accrued / 100 | YTM | DV01 / 100 | Consideration (INR) |
|---|---:|---:|---:|---:|---:|
| NCD-726-2029 | 101.696923 | 2.707459 | 7.6246% | 0.02721 | 10,16,969.23 |
| GSEC-718-2032 | 102.481608 | 1.216611 | 6.9099% | 0.04772 | 10,24,816.08 |
| NCD-STUB-2029 | 101.206309 | 1.215470 | 7.9721% | 0.02888 | 10,12,063.09 |
| TBILL-91D | 98.476803 | 0 | 6.2040% | 0.00242 | 9,84,768.03 |

## Benchmark

Baseline: Decimal kernel on the same prebuilt grid, 2,000 semi-annual bullets, 21 trials, CPython 3.11.9, Windows AMD64.

| Kernel | p50 | p95 | Bonds / second |
|---|---:|---:|---:|
| Decimal | 1190.769 ms | 1225.420 ms | 1,680 |
| float64 batch | 14.038 ms | 15.129 ms | 142,473 |

The batch path is about 85 times the baseline on this machine. Parity gap on 200 bonds: 1.9e-13.
