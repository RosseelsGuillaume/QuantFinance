import numpy as np
import pandas as pd

from common.market_data import tidy


def test_yahoo_columns_are_tidied():
    raw = pd.DataFrame({"contractSymbol": ["SPXW261218C07400000", "SPX261218P07000000"],
                        "expiry": pd.Timestamp("2026-12-18"), "type": ["call", "put"], "strike": [7400, 7000],
                        "bid": [10.0, np.nan], "ask": [11.0, 5.0], "volume": [3, np.nan], "openInterest": [5, 1]})
    out = tidy(raw, pd.Timestamp("2026-12-17 21:00", tz="UTC"))  # 16:00 New York the day before expiry
    assert list(out["root"]) == ["SPXW", "SPX"]
    np.testing.assert_allclose(out["T"], 1 / 365)
    assert out["mid"].iloc[0] == 10.5 and np.isnan(out["mid"].iloc[1])
