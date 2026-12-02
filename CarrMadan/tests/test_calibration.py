import numpy as np
import pytest

from carr_madan import calibration as cal
from carr_madan import filters, parity
from carr_madan.models import BlackScholes, Heston

SPOT = 100.0
EXPIRIES = [0.1, 0.25, 0.5, 1.0, 2.0]


@pytest.fixture(scope="module")
def heston_quotes(heston, make_chain):
    chain = make_chain(heston, EXPIRIES, spot=SPOT)
    data, funnel = filters.calibration_set(chain, parity.implied_forwards(chain, SPOT), t_min=0.05)
    return data, funnel


def test_funnel_only_removes_quotes(heston_quotes):
    data, funnel = heston_quotes
    counts = funnel["quotes"].to_numpy()
    assert (np.diff(counts) <= 0).all() and counts[-1] == len(data)


def test_selected_quotes_are_out_of_the_money_and_within_two_deviations(heston_quotes):
    data, _ = heston_quotes
    assert ((data["type"] == "put") == (data["k"] < 0)).all()
    assert (data["std_moneyness"].abs() <= 2).all()


def test_heston_parameters_are_recovered_from_heston_prices(heston, heston_quotes):
    data, _ = heston_quotes
    fit = cal.calibrate(Heston, data, [1.5, 0.03, 0.5, -0.4, 0.05])
    np.testing.assert_allclose(list(vars(fit.model).values()), list(vars(heston).values()), rtol=1e-4)
    assert fit.iv_rmse < 1e-6


def test_vega_weighted_error_approximates_the_iv_error(heston_quotes):
    # ΔP/vega is the first-order IV error: the gap with the true IV error is second order (volga), so relative
    # to the error it halves when the error halves
    data, _ = heston_quotes
    data = data.reset_index(drop=True)
    gaps = []
    for v0 in (0.034, 0.032):  # a model about 1, then 0.5 vol point off
        wrong = Heston(3.0, 0.05, 1.0, -0.7, v0)
        exact = cal._iv_check(wrong, data)[1]["model_iv"] - data["iv"]
        gaps.append(np.abs(cal.vol_errors(wrong, data) - exact).max() / np.abs(exact).max())
    assert gaps[0] < 0.1 and gaps[1] < 0.6 * gaps[0]


def test_black_scholes_per_expiry_recovers_a_flat_vol(make_chain):
    chain = make_chain(BlackScholes(0.25), EXPIRIES, spot=SPOT)
    data, _ = filters.calibration_set(chain, parity.implied_forwards(chain, SPOT), t_min=0.05)
    table = cal.calibrate_per_expiry(BlackScholes, data, [0.2])
    np.testing.assert_allclose(table["sigma"], 0.25, atol=1e-6)
