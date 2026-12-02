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


def as_calls(data: pd.DataFrame) -> pd.DataFrame:
    """OTM quotes turned into call prices by parity, C = P + DF(F − K); bid and ask move with the mid."""
    shift = np.where(data["type"] == "put", data["DF"] * (data["F"] - data["strike"]), 0.0)
    return data.assign(call=data["mid"] + shift, call_bid=data["bid"] + shift, call_ask=data["ask"] + shift)


def slice_violations(K, C, DF, bid=None, ask=None, tol=1e-10) -> pd.DataFrame:
    """One row per violated check between consecutive strikes, with its size in price units."""
    K, C = np.asarray(K, float), np.asarray(C, float)
    rows = []
    for i in range(len(K) - 1):
        down, cap = C[i] - C[i + 1], DF * (K[i + 1] - K[i])
        if down < -tol:
            rows.append(("vertical: C increases", K[i + 1], -down,
                         bid is not None and ask[i] < bid[i + 1]))
        if down > cap + tol:
            rows.append(("vertical: slope below −DF", K[i + 1], down - cap,
                         bid is not None and bid[i] - ask[i + 1] > cap))
    for i in range(len(K) - 2):
        w1 = (K[i + 2] - K[i + 1]) / (K[i + 2] - K[i])
        fly = w1 * C[i] + (1 - w1) * C[i + 2] - C[i + 1]
        if fly < -tol:
            rows.append(("butterfly", K[i + 1], -fly,
                         bid is not None and w1 * ask[i] + (1 - w1) * ask[i + 2] - bid[i + 1] < 0))
    return pd.DataFrame(rows, columns=["check", "strike", "size", "tradeable"])


def market_violations(data: pd.DataFrame) -> pd.DataFrame:
    calls, out = as_calls(data).sort_values(["T", "strike"]), []
    for (expiry, T), g in calls.groupby(["expiry", "T"]):
        v = slice_violations(g["strike"], g["call"], g["DF"].iat[0], g["call_bid"].to_numpy(), g["call_ask"].to_numpy())
        out.append(v.assign(expiry=expiry, T=T))
    return pd.concat(out, ignore_index=True)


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


def model_slice(model, T, F, DF, k=np.linspace(-0.5, 0.5, 201), **grid):
    """Model calls on a k grid, their implied vols and the risk-neutral density q(K) = ∂²C/∂K² / DF."""
    from .fft import prices  # local import: fft does not depend on this module
    K = F * np.exp(k)
    C = prices(model, T, F, DF, K, kind="call", **grid)
    density = np.gradient(np.gradient(C, K), K) / DF
    return pd.DataFrame({"k": k, "strike": K, "call": C, "iv": bs.implied_vol(C, F, K, T, DF), "density": density})


def drop_tradeable(data: pd.DataFrame, window: int = 5, min_jump: float = 0.005) -> pd.DataFrame:
    """Remove bad quotes behind tradeable vertical or butterfly arbitrages.

    Violations are taken largest first. The suspect is, among the three strikes involved, the quote whose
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
    calls = as_calls(g)
    v = slice_violations(calls["strike"], calls["call"], g["DF"].iat[0], calls["call_bid"].to_numpy(),
                         calls["call_ask"].to_numpy())
    gap = (g["iv"] - g["iv"].rolling(window, center=True, min_periods=2).median()).abs()
    strikes = g["strike"].to_numpy()
    for strike in v.loc[v["tradeable"]].sort_values("size", ascending=False)["strike"]:
        pos = strikes.searchsorted(strike)
        suspects = gap.iloc[max(pos - 1, 0):pos + 2]
        if suspects.max() > min_jump:
            return suspects.idxmax()
    return None
