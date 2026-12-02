"""Option chains from Yahoo Finance (yfinance), flattened into one DataFrame."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NEW_YORK = ZoneInfo("America/New_York")
COLUMNS = ["expiry", "T", "type", "strike", "bid", "ask", "mid", "volume", "open_interest", "root"]


def option_chain(ticker: str, max_expiries: int | None = None) -> tuple[pd.DataFrame, float, datetime]:
    """All listed expiries of `ticker`: (quotes, spot, snapshot time in UTC).

    T is in years, ACT/365, from the snapshot to 16:00 New York on the expiry date. `root` separates
    the option classes Yahoo mixes under one ticker (SPX monthly AM-settled vs SPXW weeklies).
    """
    import yfinance as yf  # imported here so the rest of the repo does not need it

    asset = yf.Ticker(ticker)
    now = datetime.now(timezone.utc)
    spot = float(asset.history(period="1d")["Close"].iloc[-1])
    frames = []
    for expiry in asset.options[:max_expiries]:
        chain = asset.option_chain(expiry)
        for kind, quotes in (("call", chain.calls), ("put", chain.puts)):
            frames.append(quotes.assign(type=kind, expiry=pd.Timestamp(expiry)))
    raw = pd.concat(frames, ignore_index=True)
    return tidy(raw, now), spot, now


def tidy(raw: pd.DataFrame, now: datetime) -> pd.DataFrame:
    """Yahoo columns -> COLUMNS. Split out so it can be tested without the network."""
    close = raw["expiry"].dt.tz_localize(NEW_YORK) + pd.Timedelta(hours=16)
    out = pd.DataFrame({
        "expiry": raw["expiry"],
        "T": (close - pd.Timestamp(now)).dt.total_seconds() / (365 * 86400),
        "type": raw["type"],
        "strike": raw["strike"].astype(float),
        "bid": raw["bid"].fillna(0.0),
        "ask": raw["ask"].fillna(0.0),
        "volume": raw["volume"].fillna(0).astype(int),
        "open_interest": raw["openInterest"].fillna(0).astype(int),
        # contract symbol = root + YYMMDD + C/P + 8-digit strike
        "root": raw["contractSymbol"].str[:-15],
    })
    out["mid"] = np.where((out.bid > 0) & (out.ask > 0), (out.bid + out.ask) / 2, np.nan)
    return out[COLUMNS].loc[out["T"] > 0].reset_index(drop=True)
