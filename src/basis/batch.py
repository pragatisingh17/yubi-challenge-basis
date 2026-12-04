"""Float64 batch pricer. It is accepted only when it matches the Decimal kernel."""

from __future__ import annotations

from decimal import Decimal

import numpy as np

from basis.price import DiscountTerms, present_value

PARITY_ABS_TOLERANCE = Decimal("1e-8")


def dirty_batch(terms: list[DiscountTerms], yields: list[Decimal]) -> np.ndarray:
    if len(terms) != len(yields):
        raise ValueError("each bond needs one yield")
    if not terms:
        return np.zeros(0, dtype=np.float64)
    width = max(len(item.amounts) for item in terms)
    amounts = np.zeros((len(terms), width), dtype=np.float64)
    taus = np.zeros((len(terms), width), dtype=np.float64)
    yields_arr = np.array([float(y) for y in yields], dtype=np.float64)
    freqs = np.array([item.frequency for item in terms], dtype=np.float64)
    money = np.array([item.money_market for item in terms], dtype=bool)
    for row, item in enumerate(terms):
        n = len(item.amounts)
        amounts[row, :n] = [float(amount) for amount in item.amounts]
        taus[row, :n] = [float(tau) for tau in item.taus]
    return _kernel(amounts, taus, yields_arr, freqs, money)


def _kernel(
    amounts: np.ndarray,
    taus: np.ndarray,
    yields: np.ndarray,
    freqs: np.ndarray,
    money: np.ndarray,
) -> np.ndarray:
    y = yields.reshape(-1, 1)
    f = freqs.reshape(-1, 1)
    compound = np.power(1.0 + y / f, -taus) 
    compound_price = np.sum(amounts * compound, axis=1)
    simple_growth = 1.0 + yields * taus[:, 0]
    simple_price = amounts[:, 0] / simple_growth
    return np.where(money, simple_price, compound_price).astype(np.float64)


def max_abs_parity_gap(terms: list[DiscountTerms], yields: list[Decimal]) -> Decimal:
    fast = dirty_batch(terms, yields)
    gap = Decimal(0)
    for index, item in enumerate(terms):
        exact, _ = present_value(item, yields[index])
        gap = max(gap, abs(exact - Decimal(repr(float(fast[index])))))
    return gap


def assert_parity(terms: list[DiscountTerms], yields: list[Decimal]) -> Decimal:
    gap = max_abs_parity_gap(terms, yields)
    if gap > PARITY_ABS_TOLERANCE:
        raise AssertionError(f"batch kernel drifted from Decimal by {gap}")
    return gap
