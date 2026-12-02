"""From the raw chain to the calibration set: OTM, liquid, with enough vega."""

import numpy as np
import pandas as pd

from . import black_scholes as bs
from .arbitrage import drop_tradeable


def calibration_set(quotes: pd.DataFrame, forwards: pd.DataFrame, t_min=7 / 365, t_max=2.0, max_spread=0.25,
                    max_std_moneyness=2.0, min_vega_ratio=0.05) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(selected quotes with F, DF, k, IV and vega; funnel with the count left after each filter).

    Standardised moneyness is ln(K/F) / (σ_ATM √T): a fixed band in K/F would be too wide at short expiries
    and too narrow at long ones. σ_ATM is the expiry's implied vol interpolated at k = 0.
    """
    funnel = {"listed": len(quotes)}
    df = quotes.merge(forwards[["expiry", "F", "DF"]], on="expiry")

    def step(name, mask):
        nonlocal df
        df = df[mask].copy()
        funnel[name] = len(df)

    step("two-sided quote", (df["bid"] > 0) & (df["ask"] > 0))
    step(f"{t_min * 365:.0f} days ≤ T ≤ {t_max:g}y", df["T"].between(t_min, t_max))
    df["k"] = np.log(df["strike"] / df["F"])
    step("out of the money", np.where(df["type"] == "put", df["k"] < 0, df["k"] >= 0))
    step(f"spread ≤ {max_spread:.0%} of mid", (df["ask"] - df["bid"]) / df["mid"] <= max_spread)

    df["iv"] = pd.concat([pd.Series(bs.implied_vol(g["mid"], g["F"].iat[0], g["strike"], T, g["DF"].iat[0], kind),
                                    index=g.index) for (T, kind), g in df.groupby(["T", "type"])])
    step("implied vol exists", df["iv"].notna())

    df = df.sort_values(["T", "k"])
    df["iv_atm"] = df["T"].map({T: np.interp(0.0, g["k"], g["iv"]) for T, g in df.groupby("T")})
    df["std_moneyness"] = df["k"] / (df["iv_atm"] * np.sqrt(df["T"]))
    step(f"|standardised moneyness| ≤ {max_std_moneyness:g}", df["std_moneyness"].abs() <= max_std_moneyness)

    df["vega"] = bs.vega(df["F"], df["strike"], df["T"], df["DF"], df["iv"])
    atm_vega = bs.vega(df["F"], df["F"], df["T"], df["DF"], df["iv_atm"])
    step(f"vega ≥ {min_vega_ratio:.0%} of ATM vega", df["vega"] >= min_vega_ratio * atm_vega)
    step("no tradeable static arbitrage", df.index.isin(drop_tradeable(df).index))

    return df.sort_values(["T", "strike"]).reset_index(drop=True), pd.Series(funnel, name="quotes").to_frame()
