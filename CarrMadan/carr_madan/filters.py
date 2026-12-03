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
    sel = quotes.merge(forwards[["expiry", "F", "DF"]], on="expiry")
    funnel["expiry has a forward"] = len(sel)  # parity needs call/put pairs near the money

    def step(name, mask):
        nonlocal sel
        sel = sel[mask].copy()
        funnel[name] = len(sel)

    step("two-sided quote", (sel["bid"] > 0) & (sel["ask"] > 0))
    step(f"{t_min * 365:.0f} days ≤ T ≤ {t_max:g}y", sel["T"].between(t_min, t_max))
    sel["k"] = np.log(sel["strike"] / sel["F"])
    step("out of the money", np.where(sel["type"] == "put", sel["k"] < 0, sel["k"] >= 0))
    step(f"spread ≤ {max_spread:.0%} of mid", (sel["ask"] - sel["bid"]) / sel["mid"] <= max_spread)

    sel["iv"] = pd.concat([pd.Series(bs.implied_vol(g["mid"], g["F"].iat[0], g["strike"], T, g["DF"].iat[0], kind),
                                    index=g.index) for (T, kind), g in sel.groupby(["T", "type"])])
    step("implied vol exists", sel["iv"].notna())

    sel = sel.sort_values(["T", "k"])
    sel["iv_atm"] = sel["T"].map({T: np.interp(0.0, g["k"], g["iv"]) for T, g in sel.groupby("T")})
    sel["std_moneyness"] = sel["k"] / (sel["iv_atm"] * np.sqrt(sel["T"]))
    step(f"|standardised moneyness| ≤ {max_std_moneyness:g}", sel["std_moneyness"].abs() <= max_std_moneyness)

    sel["vega"] = bs.vega(sel["F"], sel["strike"], sel["T"], sel["DF"], sel["iv"])
    atm_vega = bs.vega(sel["F"], sel["F"], sel["T"], sel["DF"], sel["iv_atm"])
    step(f"vega ≥ {min_vega_ratio:.0%} of ATM vega", sel["vega"] >= min_vega_ratio * atm_vega)
    step("no tradeable static arbitrage", sel.index.isin(drop_tradeable(sel).index))

    return sel.sort_values(["T", "strike"]).reset_index(drop=True), pd.Series(funnel, name="quotes").to_frame()
