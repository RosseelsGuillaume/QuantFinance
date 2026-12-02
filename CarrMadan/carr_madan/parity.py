"""Discount factor, forward and dividend yield implied by put-call parity, expiry by expiry.

Parity for European options: C(K) − P(K) = DF·F − DF·K. Across strikes this is a straight line in K with
slope −DF and intercept DF·F, so a regression on call/put pairs gives both without any rate curve.
"""

import numpy as np
import pandas as pd


def main_root(quotes: pd.DataFrame) -> pd.DataFrame:
    """Keep, for each expiry, the option class with the most two-sided quotes (SPX vs SPXW on monthlies)."""
    counts = quotes[quotes["mid"].notna()].groupby(["expiry", "root"]).size()
    best = counts.groupby(level="expiry").idxmax().map(lambda key: key[1])
    return quotes[quotes["root"] == quotes["expiry"].map(best)].reset_index(drop=True)


def pairs(quotes: pd.DataFrame, spot: float, band: float = 0.1) -> pd.DataFrame:
    """Call and put mids at the same strike, within ±band·√T of spot in log-moneyness (the liquid pairs)."""
    two_sided = quotes[quotes["mid"].notna()]
    wide = two_sided.pivot_table(index=["expiry", "T", "strike"], columns="type", values="mid").dropna()
    wide = wide.reset_index()
    near = np.abs(np.log(wide["strike"] / spot)) <= band * np.sqrt(np.maximum(wide["T"], 1 / 12))
    return wide[near].reset_index(drop=True)


def implied_forwards(quotes: pd.DataFrame, spot: float, min_pairs: int = 5, max_r_se: float = 0.0025,
                     band: float = 0.1) -> pd.DataFrame:
    """One row per expiry: DF, F, r, q, the number of pairs, the regression R² and the standard error of r.

    The rate is poorly identified at short expiries: an error δ on the slope DF is an error δ/T on r. An expiry
    with fewer than `min_pairs` pairs or a standard error of r above `max_r_se` keeps its market forward but
    takes its DF from the zero rate interpolated (linearly in T, flat outside) between the expiries that
    passed. `status` says which: 'parity' or 'DF interpolated'.
    """
    rows, liquid = [], pairs(quotes, spot, band)
    for (expiry, T), grp in liquid.groupby(["expiry", "T"]):
        n = len(grp)
        row = {"expiry": expiry, "T": T, "pairs": n, "DF": np.nan, "F": np.nan, "r2": np.nan, "r_se": np.inf}
        if n > 2:
            strike, gap = grp["strike"].to_numpy(), (grp["call"] - grp["put"]).to_numpy()
            slope, intercept = np.polyfit(strike, gap, 1)
            resid = gap - intercept - slope * strike
            slope_se = np.sqrt(resid @ resid / (n - 2) / np.sum((strike - strike.mean()) ** 2))
            row.update(DF=-slope, F=-intercept / slope, r2=1 - resid.var() / gap.var(),
                       r_se=slope_se / (-slope * T))
        rows.append(row)
    table = pd.DataFrame(rows)
    ok = (table["pairs"] >= min_pairs) & (table["r_se"] <= max_r_se)
    if not ok.any():
        raise ValueError("no expiry has a reliable parity regression to interpolate the discount factor from")
    table["status"] = np.where(ok, "parity", "DF interpolated")
    zero = -np.log(table.loc[ok, "DF"]) / table.loc[ok, "T"]
    table["r"] = np.where(ok, -np.log(table["DF"]) / table["T"], np.interp(table["T"], table.loc[ok, "T"], zero))
    table["DF"] = np.exp(-table["r"] * table["T"])
    # with DF fixed, each pair gives F = K + (C − P)/DF; the median is robust to a stale quote
    pr = liquid.merge(table[["expiry", "DF"]], on="expiry")
    table["F"] = np.where(ok, table["F"], table["expiry"].map(
        (pr["strike"] + (pr["call"] - pr["put"]) / pr["DF"]).groupby(pr["expiry"]).median()))
    table["q"] = table["r"] - np.log(table["F"] / spot) / table["T"]
    return table[["expiry", "T", "pairs", "r2", "r_se", "status", "DF", "F", "r", "q"]]
