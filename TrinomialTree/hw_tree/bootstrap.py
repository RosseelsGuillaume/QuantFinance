"""Fixed-rate bonds, par rates and sequential bootstrap of a discount curve."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from .curve import ZeroCurve


@dataclass(frozen=True)
class Bond:
    """Bullet bond priced on a coupon date (clean price = dirty price).

    The schedule is built backwards from maturity, so a maturity that is not a
    multiple of the coupon period gives a short first coupon accrued pro rata.
    """

    maturity: float
    coupon: float
    frequency: int = 1
    notional: float = 100.0

    def cashflows(self):
        period = 1.0 / self.frequency
        times = self.maturity - period * np.arange(int(np.ceil(self.maturity * self.frequency - 1e-9)))[::-1]
        accrual = np.diff(times, prepend=0.0)
        amounts = self.notional * self.coupon * accrual
        amounts[-1] += self.notional
        return times, amounts

    def price(self, curve: ZeroCurve) -> float:
        times, amounts = self.cashflows()
        return float(amounts @ curve.discount(times))


def par_rate(curve: ZeroCurve, maturity: float, frequency: int = 1) -> float:
    times, _ = Bond(maturity, 0.0, frequency).cashflows()
    annuity = np.diff(times, prepend=0.0) @ curve.discount(times)
    return float((1.0 - curve.discount(maturity)) / annuity)


def bond_universe(curve: ZeroCurve, maturities, frequency=1, coupon_tick=0.00125) -> list[Bond]:
    """Bonds with coupons close to par, rounded to `coupon_tick` (1/8 % by default) as on a real market."""
    return [
        Bond(m, round(par_rate(curve, m, frequency) / coupon_tick) * coupon_tick, frequency)
        for m in sorted({float(m) for m in maturities})
    ]


def price_bonds(curve: ZeroCurve, bonds, noise=0.0, seed=None) -> np.ndarray:
    """Model prices, optionally with Gaussian noise (in price points) mimicking bid-ask and stale quotes."""
    prices = np.array([b.price(curve) for b in bonds])
    if noise > 0.0:
        prices += np.random.default_rng(seed).normal(0.0, noise, prices.size)
    return prices


def bootstrap(bonds, prices) -> ZeroCurve:
    """Strip discount factors bond by bond, in increasing maturity.

    For each bond the unknown is x = ln P(0, T). Cash flows between the last
    known pillar and T are discounted by log-linear interpolation towards x,
    the same convention as `ZeroCurve`, so the price is monotone in x and the
    root is unique. Exact when every cash flow falls on a pillar.
    """
    if len(bonds) != len(prices):
        raise ValueError("bonds and prices must have the same length")
    order = np.argsort([b.maturity for b in bonds])
    if np.any(np.diff([bonds[i].maturity for i in order]) <= 0.0):
        raise ValueError("bond maturities must be distinct")

    pillars, logs = [0.0], [0.0]
    for i in order:
        bond, target = bonds[i], float(prices[i])
        times, amounts = bond.cashflows()
        known = times <= pillars[-1] + 1e-12
        known_value = amounts[known] @ np.exp(np.interp(times[known], pillars, logs))
        weight = (times[~known] - pillars[-1]) / (bond.maturity - pillars[-1])
        new_amounts = amounts[~known]

        def error(x):
            return known_value + new_amounts @ np.exp(logs[-1] + weight * (x - logs[-1])) - target

        # forward rates between -50 % and +100 %: brentq raises if the price is outside
        span = bond.maturity - pillars[-1]
        pillars.append(bond.maturity)
        logs.append(brentq(error, logs[-1] - 1.0 * span, logs[-1] + 0.5 * span, xtol=1e-15))

    return ZeroCurve(np.array(pillars[1:]), np.array(logs[1:]))


def bootstrap_par_yields(par_yields, frequency: int = 1) -> ZeroCurve:
    """Bootstrap from par yields: a par bond is a bond priced at 100."""
    bonds = [Bond(t, c, frequency) for t, c in par_yields.items()]
    return bootstrap(bonds, np.full(len(bonds), 100.0))
