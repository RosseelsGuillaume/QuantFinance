"""Spreads and curve sensitivities.

The functions take a pricing function rather than a product so that any
pricer can be plugged in: `price(curve) -> float` for curve bumps,
`price(spread) -> float` for spreads. Curve bumps rebuild the tree on the
bumped curve, with a and sigma unchanged.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .bootstrap import Bond
from .curve import ZeroCurve, key_rate_shift


def solve_spread(price: Callable[[float], float], target: float, low=-0.05, high=0.05) -> float:
    """Spread s with price(s) = target; price is decreasing in s."""
    return brentq(lambda s: price(s) - target, low, high, xtol=1e-12)


def z_spread(curve: ZeroCurve, bond: Bond, target: float) -> float:
    """Constant continuous spread over the zero curve that reprices the bond's cash flows, option ignored."""
    times, amounts = bond.cashflows()
    discounts = curve.discount(times)
    return solve_spread(lambda s: amounts @ (discounts * np.exp(-s * times)), target)


def effective_risk(price: Callable[[ZeroCurve], float], curve: ZeroCurve, bump: float = 0.0025):
    """Price, effective duration and effective convexity from parallel bumps of +/- `bump`."""
    base, up, down = price(curve), price(curve.shifted(bump)), price(curve.shifted(-bump))
    return base, (down - up) / (2 * base * bump), (down + up - 2 * base) / (base * bump**2)


def key_rate_durations(price: Callable[[ZeroCurve], float], curve: ZeroCurve,
                       keys=(2, 5, 10, 20, 30), bump: float = 0.0010) -> pd.Series:
    """Duration to triangular bumps of the zero curve centred on each key rate.

    The bumps add up to a parallel shift, so the key-rate durations add up to
    the effective duration (up to second-order terms).
    """
    base = price(curve)
    krd = {}
    for key in keys:
        up = price(curve.shifted(key_rate_shift(key, keys, bump)))
        down = price(curve.shifted(key_rate_shift(key, keys, -bump)))
        krd[key] = (down - up) / (2 * base * bump)
    return pd.Series(krd, name="key_rate_duration")
