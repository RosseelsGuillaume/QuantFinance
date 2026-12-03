"""Least-squares calibration on vega-weighted price errors.

A small price error ΔP is a vol error Δσ ≈ ΔP / vega, so minimising Σ (ΔP_i / vega_i)² is, to first order,
minimising the implied-vol RMSE, without inverting Black-Scholes inside the optimiser. The market vega is
computed once. The true IV RMSE is reported after one inversion of the final prices.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from . import black_scholes as bs
from . import fft


def model_prices(model, data: pd.DataFrame, **grid) -> np.ndarray:
    """OTM prices of every quote in `data`, one FFT per expiry."""
    out = np.empty(len(data))
    for T, g in data.groupby("T"):
        rows = data.index.get_indexer(g.index)
        out[rows] = fft.prices(model, T, g["F"].iat[0], g["DF"].iat[0], g["strike"].to_numpy(), **grid)
    return out


def vol_errors(model, data: pd.DataFrame, **grid) -> np.ndarray:
    """First-order IV errors (model − market) / vega, in vol units."""
    return (model_prices(model, data, **grid) - data["mid"].to_numpy()) / data["vega"].to_numpy()


@dataclass
class Fit:
    model: object
    approx_rmse: float      # RMSE of the vega-weighted errors, what the optimiser minimised
    iv_rmse: float          # RMSE of the true IV errors, after inverting the model prices
    quotes: pd.DataFrame    # the data with model price and model IV per quote
    evaluations: int


def calibrate(model_type, data: pd.DataFrame, x0, **grid) -> Fit:
    data = data.reset_index(drop=True)
    lower, upper = np.array(model_type.bounds).T
    result = least_squares(lambda x: vol_errors(model_type(*x), data, **grid), x0, bounds=(lower, upper),
                           x_scale="jac", xtol=1e-10, ftol=1e-10)
    model = model_type(*map(float, result.x))
    return Fit(model, float(np.sqrt(np.mean(result.fun**2))), *iv_check(model, data, **grid), result.nfev)


def calibrate_per_expiry(model_type, data: pd.DataFrame, x0, **grid) -> pd.DataFrame:
    """One fit per expiry (Black-Scholes: the term structure of a single vol)."""
    rows = []
    for (expiry, T), g in data.groupby(["expiry", "T"]):
        fit = calibrate(model_type, g, x0, **grid)
        rows.append({"expiry": expiry, "T": T, **vars(fit.model), "iv_rmse": fit.iv_rmse})
    return pd.DataFrame(rows)


def iv_check(model, data, **grid):
    """(true IV RMSE, data with the model price and implied vol of every quote)."""
    quotes = data.assign(model_price=model_prices(model, data, **grid))
    quotes["model_iv"] = np.nan
    for (T, kind), g in quotes.groupby(["T", "type"]):
        quotes.loc[g.index, "model_iv"] = bs.implied_vol(g["model_price"], g["F"].iat[0], g["strike"], T,
                                                         g["DF"].iat[0], kind)
    errors = quotes["model_iv"] - quotes["iv"]
    return float(np.sqrt(np.nanmean(errors**2))), quotes
