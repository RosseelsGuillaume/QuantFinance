"""Frozen option-chain snapshots: the quotes in parquet, spot and timestamp in a small json beside them."""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from common.market_data import option_chain


def save(ticker: str, folder: str | Path, name: str) -> Path:
    """Fetch the live chain of `ticker` from Yahoo Finance and freeze it as <name>.parquet + <name>.json."""
    quotes, spot, now = option_chain(ticker)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    quotes.to_parquet(folder / f"{name}.parquet")
    (folder / f"{name}.json").write_text(json.dumps({"ticker": ticker, "spot": spot, "snapshot_utc": now.isoformat()}))
    return folder / f"{name}.parquet"


def load(folder: str | Path, name: str) -> tuple[pd.DataFrame, float, datetime]:
    folder = Path(folder)
    meta = json.loads((folder / f"{name}.json").read_text())
    return pd.read_parquet(folder / f"{name}.parquet"), meta["spot"], datetime.fromisoformat(meta["snapshot_utc"])
