"""Hull-White closed forms (used to validate the tree and to calibrate) and the Bachelier swaption formula."""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

from .curve import ZeroCurve


def _payment_times(expiry, swap_end, frequency):
    return expiry + np.arange(1, int(round((swap_end - expiry) * frequency)) + 1) / frequency


def annuity(curve: ZeroCurve, expiry: float, swap_end: float, frequency: int = 1) -> float:
    return float(np.sum(curve.discount(_payment_times(expiry, swap_end, frequency))) / frequency)


def forward_swap_rate(curve: ZeroCurve, expiry: float, swap_end: float, frequency: int = 1) -> float:
    return float((curve.discount(expiry) - curve.discount(swap_end)) / annuity(curve, expiry, swap_end, frequency))


def zero_coupon_option(curve: ZeroCurve, a, sigma, expiry, bond_maturity, strike, kind="call") -> float:
    """European option on P(T, S), Hull-White:

        sigma_P = sigma / a (1 - e^{-a(S-T)}) sqrt((1 - e^{-2aT}) / 2a)
        h = ln(P(0,S) / (K P(0,T))) / sigma_P + sigma_P / 2
    """
    if kind not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    p_t, p_s = curve.discount(expiry), curve.discount(bond_maturity)
    if expiry <= 0.0:
        return max(p_s - strike * p_t, 0.0) if kind == "call" else max(strike * p_t - p_s, 0.0)
    sigma_p = sigma / a * -np.expm1(-a * (bond_maturity - expiry)) * np.sqrt(-np.expm1(-2 * a * expiry) / (2 * a))
    h = np.log(p_s / (strike * p_t)) / sigma_p + sigma_p / 2
    if kind == "call":
        return float(p_s * norm.cdf(h) - strike * p_t * norm.cdf(h - sigma_p))
    return float(strike * p_t * norm.cdf(sigma_p - h) - p_s * norm.cdf(-h))


def cap_floor(curve, a, sigma, strike, maturity, tenor, notional=100.0, kind="cap") -> float:
    """Sum of caplets, each a put on a zero-coupon bond: (1 + K tau) Put(T, T + tau, 1 / (1 + K tau))."""
    if kind not in ("cap", "floor"):
        raise ValueError(f"kind must be 'cap' or 'floor', got {kind!r}")
    option = "put" if kind == "cap" else "call"
    scale = 1.0 + strike * tenor
    resets = tenor * np.arange(int(round(maturity / tenor)))
    return notional * scale * sum(zero_coupon_option(curve, a, sigma, t, t + tenor, 1 / scale, option) for t in resets)


def swaption(curve, a, sigma, expiry, swap_end, strike, frequency=1, notional=100.0, kind="payer") -> float:
    """European swaption by Jamshidian's decomposition.

    A payer swaption is a put with strike 1 on the coupon bond sum c_i P(T, t_i).
    In Hull-White every P(T, t_i) = A_i exp(-B_i x) is decreasing in the same
    factor x, so with x* such that the bond is worth 1 the option splits into
    puts on zero-coupons with strikes K_i = A_i exp(-B_i x*).
    """
    if kind not in ("payer", "receiver"):
        raise ValueError(f"kind must be 'payer' or 'receiver', got {kind!r}")
    times = _payment_times(expiry, swap_end, frequency)
    amounts = np.full(times.size, strike / frequency)
    amounts[-1] += 1.0
    b = -np.expm1(-a * (times - expiry)) / a
    # the f(0, T) term of the textbook formula only shifts x*, the strikes K_i are unchanged
    log_a = np.log(curve.discount(times) / curve.discount(expiry)) - sigma**2 / (4 * a) * -np.expm1(-2 * a * expiry) * b**2

    def excess(x):
        return amounts @ np.exp(log_a - b * x) - 1.0

    # excess is decreasing in x; widen the bracket until it changes sign
    low, high = -0.1, 0.1
    while excess(low) < 0.0:
        low *= 2.0
    while excess(high) > 0.0:
        high *= 2.0
    strikes = np.exp(log_a - b * brentq(excess, low, high, xtol=1e-14))
    option = "put" if kind == "payer" else "call"
    return notional * sum(
        c * zero_coupon_option(curve, a, sigma, expiry, t, k, option) for c, t, k in zip(amounts, times, strikes)
    )


def bachelier_swaption(curve, normal_vol, expiry, swap_end, strike, frequency=1, notional=100.0, kind="payer") -> float:
    """Market (normal / Bachelier) swaption price, the EUR quoting convention."""
    if kind not in ("payer", "receiver"):
        raise ValueError(f"kind must be 'payer' or 'receiver', got {kind!r}")
    level = annuity(curve, expiry, swap_end, frequency)
    moneyness = forward_swap_rate(curve, expiry, swap_end, frequency) - strike
    if kind == "receiver":
        moneyness = -moneyness
    std = normal_vol * np.sqrt(expiry)
    d = moneyness / std
    return float(notional * level * (moneyness * norm.cdf(d) + std * norm.pdf(d)))


def atm_normal_vol(curve, price, expiry, swap_end, frequency=1, notional=100.0) -> float:
    """Invert the Bachelier formula at the money, where it is linear: price = N A sigma sqrt(T / 2 pi)."""
    return float(price / (notional * annuity(curve, expiry, swap_end, frequency) * np.sqrt(expiry / (2 * np.pi))))
