"""Static no-arbitrage checks on call prices, for market quotes and for model surfaces.

For one expiry, with strikes K₁ < K₂ < K₃:
* vertical spread:  0 ≤ C(K₁) − C(K₂) ≤ DF·(K₂ − K₁)   (C decreasing, slope ≥ −DF)
* butterfly:        w₁C(K₁) + w₃C(K₃) − C(K₂) ≥ 0, w₁ = (K₃−K₂)/(K₃−K₁), w₃ = 1 − w₁   (C convex in K)
Across expiries, at fixed forward moneyness k = ln(K/F):
* calendar:         the total implied variance w(k, T) = σ²T is non-decreasing in T.
A market violation is *tradeable* only if it survives buying at the ask and selling at the bid.
"""

import numpy as np
import pandas as pd

from . import black_scholes as bs
from .fft import prices


def as_calls(data: pd.DataFrame) -> pd.DataFrame:
    """OTM quotes turned into call prices by parity, C = P + DF(F − K); bid and ask move with the mid."""
    shift = np.where(data["type"] == "put", data["DF"] * (data["F"] - data["strike"]), 0.0)
    return data.assign(call=data["mid"] + shift, call_bid=data["bid"] + shift, call_ask=data["ask"] + shift)


def slice_violations(K, C, DF, bid=None, ask=None, tol=1e-10) -> pd.DataFrame:
    """One row per violated check between consecutive strikes, with its size in price units."""
    K, C = np.asarray(K, float), np.asarray(C, float)
    quoted = bid is not None
    bid, ask = (np.asarray(bid, float), np.asarray(ask, float)) if quoted else (C, C)
    down, cap = C[:-1] - C[1:], DF * np.diff(K)
    w1 = (K[2:] - K[1:-1]) / (K[2:] - K[:-2])
    fly = w1 * C[:-2] + (1 - w1) * C[2:] - C[1:-1]
    checks = [
        ("vertical: C increases", K[1:], -down, down < -tol, ask[:-1] < bid[1:]),
        ("vertical: slope below −DF", K[1:], down - cap, down > cap + tol, bid[:-1] - ask[1:] > cap),
        ("butterfly", K[1:-1], -fly, fly < -tol, w1 * ask[:-2] + (1 - w1) * ask[2:] - bid[1:-1] < 0),
    ]
    return pd.concat([pd.DataFrame({"check": name, "strike": strike[hit], "size": size[hit],
                                    "tradeable": quoted & trade[hit]})
                      for name, strike, size, hit, trade in checks], ignore_index=True)


def quote_violations(expiry_quotes: pd.DataFrame) -> pd.DataFrame:
    """Violations between the quotes of one expiry, sorted by strike."""
    calls = as_calls(expiry_quotes)
    return slice_violations(calls["strike"], calls["call"], calls["DF"].iat[0], calls["call_bid"], calls["call_ask"])


def market_violations(data: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([quote_violations(g).assign(expiry=expiry, T=T)
                      for (expiry, T), g in data.sort_values(["T", "strike"]).groupby(["expiry", "T"])],
                     ignore_index=True)


def calendar_violations(iv: pd.DataFrame, k_grid=np.linspace(-0.3, 0.3, 61), tol=1e-10) -> pd.DataFrame:
    """iv: columns T, k, iv. Total variance interpolated on k_grid within each expiry's range, then compared
    between consecutive expiries."""
    slices = {T: g.sort_values("k") for T, g in iv.groupby("T")}
    ts, rows = sorted(slices), []
    for t1, t2 in zip(ts, ts[1:]):
        a, b = slices[t1], slices[t2]
        ks = k_grid[(k_grid >= max(a.k.min(), b.k.min())) & (k_grid <= min(a.k.max(), b.k.max()))]
        w1 = np.interp(ks, a.k, a.iv) ** 2 * t1
        w2 = np.interp(ks, b.k, b.iv) ** 2 * t2
        rows += [(t1, t2, k, d) for k, d in zip(ks, w1 - w2) if d > tol]
    return pd.DataFrame(rows, columns=["T1", "T2", "k", "size"])


def model_slice(model, T, F, DF, k=np.linspace(-0.5, 0.5, 201), accuracy=1e-8, **grid):
    """Model calls on a k grid, their implied vols and the risk-neutral density q(K) = ∂²C/∂K² / DF.

    Implied vols are left out where the time value is below the FFT accuracy (a fraction `accuracy` of DF·F):
    there they would be the inverse of numerical noise.
    """
    K = F * np.exp(k)
    C = prices(model, T, F, DF, K, kind="call", **grid)
    meaningful = C - DF * np.maximum(F - K, 0) > accuracy * DF * F
    iv = np.where(meaningful, bs.implied_vol(np.where(meaningful, C, np.nan), F, K, T, DF), np.nan)
    density = np.gradient(np.gradient(C, K), K) / DF
    return pd.DataFrame({"k": k, "strike": K, "call": C, "iv": iv, "density": density})


def drop_tradeable(data: pd.DataFrame, window: int = 5, min_jump: float = 0.005) -> pd.DataFrame:
    """Remove bad quotes behind tradeable vertical or butterfly arbitrages.

    Violations are taken largest first. The suspect is, among the flagged strike and its two neighbours (a
    butterfly involves all three, a vertical spread the flagged strike and the one below), the quote whose
    implied vol is furthest from the median of its `window` neighbours; it is removed only if that gap exceeds
    `min_jump` (half a vol point). Smaller zigzags come from quotes updated at different times, not from wrong
    prices, and are left in place.
    """
    kept = []
    for _, g in data.sort_values(["T", "strike"]).groupby("T"):
        g = g.copy()
        while (culprit := _worst_outlier(g, window, min_jump)) is not None:
            g = g.drop(culprit)
        kept.append(g)
    return pd.concat(kept)


def _worst_outlier(g, window, min_jump):
    v = quote_violations(g)
    gap = (g["iv"] - g["iv"].rolling(window, center=True, min_periods=2).median()).abs()
    strikes = g["strike"].to_numpy()
    for strike in v.loc[v["tradeable"]].sort_values("size", ascending=False)["strike"]:
        pos = strikes.searchsorted(strike)
        suspects = gap.iloc[max(pos - 1, 0):pos + 2]
        if suspects.max() > min_jump:
            return suspects.idxmax()
    return None
