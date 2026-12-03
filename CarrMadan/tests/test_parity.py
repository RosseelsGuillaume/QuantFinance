import numpy as np
import pandas as pd

from carr_madan import parity

R, Q, SPOT = 0.04, 0.01, 100.0


def test_regression_recovers_discount_factor_and_forward(heston, make_chain):
    chain = make_chain(heston, [0.5, 1.0, 2.0], spot=SPOT, r=R, q=Q)
    table = parity.implied_forwards(chain, SPOT)
    assert (table["status"] == "parity").all()
    np.testing.assert_allclose(table["r"], R, atol=1e-6)
    np.testing.assert_allclose(table["q"], Q, atol=1e-6)
    np.testing.assert_allclose(table["F"], SPOT * np.exp((R - Q) * table["T"]), rtol=1e-8)


def test_short_expiry_takes_its_rate_from_the_others_and_keeps_its_forward(heston, make_chain):
    chain = make_chain(heston, [0.02, 0.5, 1.0], spot=SPOT, r=R, q=Q)
    # noise of one cent on the short expiry: invisible in prices, ±50bp on a 1-week rate
    rng = np.random.default_rng(0)
    short = chain["T"] == 0.02
    chain.loc[short, "mid"] += rng.normal(0, 0.01, short.sum())
    table = parity.implied_forwards(chain, SPOT).set_index("T")
    assert table.loc[0.02, "status"] == "DF interpolated"
    assert table.loc[0.02, "r"] == table.loc[0.5, "r"]  # flat extrapolation of the zero rate
    # the forward is still read from the pairs: off by the quote noise (cents), not by the rate error
    assert abs(table.loc[0.02, "F"] - SPOT * np.exp((R - Q) * 0.02)) < 0.05


def test_main_root_keeps_the_class_with_most_quotes():
    quotes = pd.DataFrame({"expiry": pd.Timestamp("2027-01-15"), "root": ["SPX"] * 3 + ["SPXW"] * 2,
                           "mid": 1.0, "strike": range(5)})
    assert set(parity.main_root(quotes)["root"]) == {"SPX"}


def test_spx_snapshot_gives_plausible_rates_and_dividends(spx):
    _, _, table = spx
    reliable = table[(table["status"] == "parity") & (table["T"] > 0.25)]
    assert len(reliable) >= 10
    assert reliable["r"].between(0.03, 0.07).all() and reliable["q"].between(0.0, 0.03).all()
