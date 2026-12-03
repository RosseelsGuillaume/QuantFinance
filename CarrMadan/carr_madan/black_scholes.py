"""Black (1976) on the forward: prices, vega and implied vol. Everything else is quoted against these."""

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm


def price(F, K, T, df, vol, kind="call"):
    """DF · E[(F e^X − K)⁺] with X ~ N(−vol²T/2, vol²T); puts when kind == 'put'."""
    F, K, vol, sign = np.asarray(F, float), np.asarray(K, float), np.asarray(vol, float), _sign(kind)
    std = vol * np.sqrt(T)
    d1 = np.log(F / K) / std + std / 2
    return df * sign * (F * norm.cdf(sign * d1) - K * norm.cdf(sign * (d1 - std)))


def vega(F, K, T, df, vol):
    """∂price/∂vol, the same for calls and puts."""
    std = np.asarray(vol, float) * np.sqrt(T)
    d1 = np.log(F / np.asarray(K, float)) / std + std / 2
    return df * F * norm.pdf(d1) * np.sqrt(T)


def implied_vol(target, F, K, T, df, kind="call"):
    """Vol matching `target`, elementwise; NaN outside the no-arbitrage bounds."""
    target, K = np.broadcast_arrays(np.asarray(target, float), np.asarray(K, float))
    sign = _sign(kind)
    intrinsic = df * np.maximum(sign * (F - K), 0.0)
    upper = df * (np.full(K.shape, F) if sign > 0 else K)
    out = np.full(target.shape, np.nan)
    for i in np.ndindex(target.shape):
        if intrinsic[i] < target[i] < upper[i]:
            out[i] = brentq(lambda v: price(F, K[i], T, df, v, kind) - target[i], 1e-6, 10.0, xtol=1e-12)
    return out


def _sign(kind):
    if kind not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    return 1.0 if kind == "call" else -1.0
