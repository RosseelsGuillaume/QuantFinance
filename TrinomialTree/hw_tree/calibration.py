"""Calibration of constant (a, sigma) to ATM swaption normal vols.

No market swaption quotes are available for this study, so quotes are
synthetic: an exact price from a known model, plus Gaussian noise on the
normal vol (the quoting unit in EUR). Two generators:

* `hw_quotes`: Hull-White itself. The model is well specified, so the fit
  must recover the true (a, sigma); used as a test of the optimiser.
* `surface_quotes`: a smooth, made-up but plausible EUR normal-vol surface.
  Hull-White cannot match an arbitrary surface, which gives realistic
  residuals and shows how the choice of instruments drives the parameters.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from . import closed_form as cf
from .curve import ZeroCurve


def coterminal(first_expiry: int, swap_end: int) -> list[tuple[int, int]]:
    """(expiry, tenor) of the European swaptions underlying a co-terminal Bermudan."""
    return [(t, swap_end - t) for t in range(first_expiry, swap_end)]


def grid(expiries=range(1, 11), tenors=range(1, 11)) -> list[tuple[int, int]]:
    return [(t, n) for t in expiries for n in tenors]


def eur_normal_vol(expiry, tenor):
    """Illustrative EUR ATM normal vol surface (decimal), not market data.

    Short expiries carry more vol, with a hump around 2-3y; long tenors are
    slightly lower. Levels are in the 65-95 bp range seen on EUR swaptions.
    """
    expiry, tenor = np.asarray(expiry, dtype=float), np.asarray(tenor, dtype=float)
    hump = 0.0012 * expiry * np.exp(1 - expiry / 2.5) / 2.5
    return 0.0068 + 0.0010 * np.exp(-expiry / 3) + hump - 0.0006 * (1 - np.exp(-tenor / 5))


def _quotes(curve, instruments, vols, noise_bp, seed):
    rng = np.random.default_rng(seed)
    vols = np.asarray(vols) + rng.normal(0.0, noise_bp * 1e-4, len(instruments))
    df = pd.DataFrame(instruments, columns=["expiry", "tenor"])
    df["strike"] = [cf.forward_swap_rate(curve, t, t + n) for t, n in instruments]
    df["normal_vol"] = vols
    df["price"] = [cf.bachelier_swaption(curve, v, t, t + n, k) for (t, n), v, k in zip(instruments, vols, df["strike"])]
    return df


def hw_quotes(curve: ZeroCurve, instruments, a, sigma, noise_bp=0.0, seed=None) -> pd.DataFrame:
    vols = [hw_normal_vol(curve, a, sigma, t, n) for t, n in instruments]
    return _quotes(curve, instruments, vols, noise_bp, seed)


def surface_quotes(curve: ZeroCurve, instruments, noise_bp=0.0, seed=None) -> pd.DataFrame:
    expiry, tenor = np.array(instruments, dtype=float).T
    return _quotes(curve, instruments, eur_normal_vol(expiry, tenor), noise_bp, seed)


def hw_normal_vol(curve, a, sigma, expiry, tenor) -> float:
    """ATM normal vol implied by a Hull-White swaption price."""
    strike = cf.forward_swap_rate(curve, expiry, expiry + tenor)
    return cf.atm_normal_vol(curve, cf.swaption(curve, a, sigma, expiry, expiry + tenor, strike), expiry, expiry + tenor)


def _vol_errors(curve, quotes, a, sigma):
    model = [hw_normal_vol(curve, a, sigma, t, n) for t, n in zip(quotes["expiry"], quotes["tenor"])]
    return np.asarray(model) - quotes["normal_vol"].to_numpy()


@dataclass
class Calibration:
    a: float
    sigma: float
    residuals_bp: pd.Series  # model - market normal vol, per instrument

    @property
    def rmse_bp(self) -> float:
        return float(np.sqrt(np.mean(self.residuals_bp**2)))


def calibrate(curve: ZeroCurve, quotes: pd.DataFrame, a: float | None = None, guess=(0.03, 0.01)) -> Calibration:
    """Least squares on normal-vol errors (equal weights).

    With `a` given only sigma is fitted, which is how desks usually work
    since a is poorly identified by a single strip of swaptions.
    """
    if a is None:
        fit = least_squares(lambda x: _vol_errors(curve, quotes, *x) * 1e4, guess,
                            bounds=([1e-3, 1e-4], [0.5, 0.05]), x_scale=[0.01, 0.001])
        a_hat, sigma_hat = fit.x
    else:
        fit = least_squares(lambda x: _vol_errors(curve, quotes, a, x[0]) * 1e4, [guess[1]],
                            bounds=([1e-4], [0.05]), x_scale=[0.001])
        a_hat, sigma_hat = a, fit.x[0]
    labels = [f"{t:g}x{n:g}" for t, n in zip(quotes["expiry"], quotes["tenor"])]
    residuals = pd.Series(_vol_errors(curve, quotes, a_hat, sigma_hat) * 1e4, index=labels, name="residual_bp")
    return Calibration(float(a_hat), float(sigma_hat), residuals)


def objective_map(curve, quotes, a_values, sigma_values) -> pd.DataFrame:
    """RMSE (bp of normal vol) on an (a, sigma) grid, to see how well each parameter is identified."""
    rmse = [[np.sqrt(np.mean(_vol_errors(curve, quotes, a, s) ** 2)) * 1e4 for a in a_values] for s in sigma_values]
    return pd.DataFrame(rmse, index=pd.Index(sigma_values, name="sigma"), columns=pd.Index(a_values, name="a"))
