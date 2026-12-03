import numpy as np
import pandas as pd

from carr_madan import arbitrage as arb
from carr_madan import black_scholes as bs
from carr_madan import filters, parity

F, T, DF = 100.0, 0.5, 0.98
K = np.arange(80.0, 121.0, 2.5)


def test_black_scholes_prices_are_free_of_static_arbitrage():
    assert arb.slice_violations(K, bs.price(F, K, T, DF, 0.2), DF).empty


def test_a_mispriced_strike_breaks_convexity_and_is_tradeable():
    C = bs.price(F, K, T, DF, 0.2)
    C[8] += 1.0  # one call one dollar too expensive: selling it against its wings locks in a profit
    spread = np.full(len(K), 0.05)
    v = arb.slice_violations(K, C, DF, bid=C - spread, ask=C + spread)
    assert set(v["check"]) == {"butterfly"} and v["tradeable"].all()
    assert v.loc[v["size"].idxmax(), "strike"] == K[8]


def test_violation_within_the_spread_is_not_tradeable():
    C = bs.price(F, K, T, DF, 0.2)
    C[8] += 0.5 * (C[7] + C[9]) - C[8] + 0.03  # body 3 cents above its wings: inside a 5-cent half-spread
    v = arb.slice_violations(K, C, DF, bid=C - 0.05, ask=C + 0.05)
    assert not v.empty and not v["tradeable"].any()


def test_calls_cheaper_than_their_slope_allows_break_the_vertical_bound():
    C = np.array([30.0, 20.0, 15.0])  # C drops by 10 over 5 of strike: slope −2 < −DF
    v = arb.slice_violations([70.0, 75.0, 80.0], C, DF)
    assert "vertical: slope below −DF" in set(v["check"])


def test_drop_tradeable_removes_the_bad_quote_and_nothing_else(heston, make_chain):
    chain = make_chain(heston, [0.5], spot=F)
    data, _ = filters.calibration_set(chain, parity.implied_forwards(chain, F), t_min=0.05)
    bad = data.index[len(data) // 3]
    data.loc[bad, ["mid", "bid", "ask"]] += 1.0
    data.loc[bad, "iv"] = bs.implied_vol(data.loc[bad, "mid"], data.loc[bad, "F"], data.loc[bad, "strike"], 0.5,
                                         data.loc[bad, "DF"], data.loc[bad, "type"])
    clean = arb.drop_tradeable(data)
    assert set(data.index) - set(clean.index) == {bad}


def test_total_variance_decreasing_in_maturity_is_a_calendar_arbitrage():
    k = np.linspace(-0.2, 0.2, 5)
    iv = pd.DataFrame({"T": np.repeat([0.5, 1.0], 5), "k": np.tile(k, 2), "iv": [0.30] * 5 + [0.20] * 5})
    v = arb.calendar_violations(iv, k_grid=k)
    assert len(v) == 5  # w(0.5) = 0.045 > w(1.0) = 0.040 at every k


def test_model_density_is_a_probability(heston):
    s = arb.model_slice(heston, 1.0, F, DF, k=np.linspace(-1.5, 1.0, 801))
    assert s["density"].min() > -1e-10
    assert abs(np.trapezoid(s["density"], s["strike"]) - 1) < 1e-2  # mass outside the k window is small
