from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from carr_madan import fft, parity, snapshot
from carr_madan.models import Bates, Heston

DATA = Path(__file__).parents[1] / "data"


@pytest.fixture(scope="session")
def heston():
    return Heston(kappa=3.0, theta=0.05, xi=1.0, rho=-0.7, v0=0.03)  # close to the SPX calibration


@pytest.fixture(scope="session")
def bates():
    return Bates(3.0, 0.05, 1.0, -0.7, 0.03, lam=0.2, mu_j=-0.1, sigma_j=0.1)


@pytest.fixture(scope="session")
def make_chain():
    return _synthetic_chain


def _synthetic_chain(model, expiries, spot=100.0, r=0.04, q=0.01, half_spread=0.002, strikes=None):
    """Quotes priced by `model` (calls and puts at every strike), in the layout of market_data.tidy."""
    rows = []
    strikes = np.arange(60.0, 141.0, 2.5) if strikes is None else strikes
    for T in expiries:
        F, DF = spot * np.exp((r - q) * T), np.exp(-r * T)
        for kind in ("call", "put"):
            mid = fft.prices(model, T, F, DF, strikes, kind=kind)
            rows.append(pd.DataFrame({
                "expiry": pd.Timestamp("2026-12-02") + pd.Timedelta(days=round(365 * T)), "T": T, "type": kind,
                "strike": strikes, "mid": mid, "bid": mid * (1 - half_spread), "ask": mid * (1 + half_spread),
                "volume": 10, "open_interest": 100, "root": "SYN"}))
    return pd.concat(rows, ignore_index=True)


@pytest.fixture(scope="session")
def spx():
    quotes, spot, _ = snapshot.load(DATA, "spx_20261202")
    quotes = parity.main_root(quotes)
    return quotes, spot, parity.implied_forwards(quotes[quotes["T"] > 7 / 365], spot)
