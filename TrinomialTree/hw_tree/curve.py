"""Zero-coupon curve and loaders for the EIOPA and ECB publications."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ZeroCurve:
    """Discount curve, linear in log discount factors between pillars.

    Log-linear interpolation means piecewise flat instantaneous forwards.
    Beyond the last pillar the last forward is extended flat.
    """

    maturities: np.ndarray
    log_discounts: np.ndarray

    def __post_init__(self):
        t = np.asarray(self.maturities, dtype=float)
        logs = np.asarray(self.log_discounts, dtype=float)
        if t.ndim != 1 or t.shape != logs.shape or t.size < 2:
            raise ValueError("need at least two pillars and matching shapes")
        if t[0] <= 0.0 or np.any(np.diff(t) <= 0.0):
            raise ValueError("pillars must be positive and strictly increasing")
        object.__setattr__(self, "maturities", t)
        object.__setattr__(self, "log_discounts", logs)

    @classmethod
    def from_zero_rates(cls, maturities, rates, compounding="annual"):
        t = np.asarray(maturities, dtype=float)
        r = np.asarray(rates, dtype=float)
        if compounding == "annual":
            return cls(t, -t * np.log1p(r))
        if compounding == "continuous":
            return cls(t, -t * r)
        raise ValueError(f"unknown compounding {compounding!r}")

    @classmethod
    def from_discount_factors(cls, maturities, discounts):
        return cls(np.asarray(maturities, dtype=float), np.log(discounts))

    def discount(self, t):
        t = np.asarray(t, dtype=float)
        grid = np.concatenate(([0.0], self.maturities))
        logs = np.concatenate(([0.0], self.log_discounts))
        last_forward = (logs[-2] - logs[-1]) / (grid[-1] - grid[-2])
        log_df = np.where(t > grid[-1], logs[-1] - last_forward * (t - grid[-1]), np.interp(t, grid, logs))
        out = np.exp(log_df)
        return float(out) if out.ndim == 0 else out

    def zero_rate(self, t, compounding="annual"):
        t = np.asarray(t, dtype=float)
        df = self.discount(t)
        if compounding == "annual":
            return df ** (-1.0 / t) - 1.0
        return -np.log(df) / t

    def shifted(self, shift: float | Callable[[np.ndarray], np.ndarray]) -> ZeroCurve:
        """Add `shift` to the continuously compounded zero rates.

        `shift` is either a parallel shift or a function of maturity
        (used for key-rate bumps).
        """
        s = shift(self.maturities) if callable(shift) else shift
        return ZeroCurve(self.maturities, self.log_discounts - s * self.maturities)


def key_rate_shift(key: float, keys, size: float) -> Callable[[np.ndarray], np.ndarray]:
    """Triangular bump of `size` peaking at `key`, zero at the neighbouring keys.

    The first and last keys extend flat to the short and long ends, so that
    the bumps sum to a parallel shift.
    """
    keys = np.asarray(sorted(keys), dtype=float)
    weights = (keys == key).astype(float)

    def shift(t):
        return size * np.interp(t, keys, weights)

    return shift


def load_eiopa(path: str | Path, sheet="RFR_spot_no_VA", currency="Euro") -> ZeroCurve:
    """Read one currency from the monthly EIOPA risk-free rate workbook.

    Rates are annually compounded zero rates for maturities 1..150 years.
    The column is found by its header so that small layout changes do not
    break the loader.
    """
    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    header = raw.head(15).astype(str).apply(lambda col: col.str.strip().str.lower()).to_numpy()
    hits = np.argwhere(header == currency.lower())
    if hits.size == 0:
        raise ValueError(f"column {currency!r} not found in sheet {sheet!r}")
    maturities = pd.to_numeric(raw.iloc[:, 1], errors="coerce")
    rates = pd.to_numeric(raw.iloc[:, hits[0][1]], errors="coerce")
    rows = maturities.notna() & rates.notna() & (maturities >= 1) & (maturities == maturities.round())
    return ZeroCurve.from_zero_rates(maturities[rows].to_numpy(), rates[rows].to_numpy())


def load_ecb_par_yields(path: str | Path) -> pd.Series:
    """ECB euro area AAA par yields (SDMX csv export), as decimals indexed by tenor in years."""
    raw = pd.read_csv(path)
    tenor = raw["DATA_TYPE_FM"].str.removeprefix("PY_")
    years = tenor.str[:-1].astype(float) / np.where(tenor.str[-1] == "M", 12.0, 1.0)
    return pd.Series(raw["OBS_VALUE"].to_numpy() / 100.0, index=years, name="par_yield").sort_index()
