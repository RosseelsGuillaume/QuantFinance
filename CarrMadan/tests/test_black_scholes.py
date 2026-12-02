import numpy as np
import pytest

from carr_madan import black_scholes as bs

F, T, DF = 100.0, 0.75, 0.97
K = np.array([60.0, 90.0, 100.0, 110.0, 160.0])


def test_call_minus_put_is_the_discounted_forward_payoff():
    gap = bs.price(F, K, T, DF, 0.25, "call") - bs.price(F, K, T, DF, 0.25, "put")
    np.testing.assert_allclose(gap, DF * (F - K), atol=1e-12)


def test_implied_vol_inverts_the_price():
    vols = np.array([0.1, 0.2, 0.3, 0.5, 0.8])
    for kind in ("call", "put"):
        np.testing.assert_allclose(bs.implied_vol(bs.price(F, K, T, DF, vols, kind), F, K, T, DF, kind), vols,
                                   atol=1e-10)


def test_vega_is_the_derivative_in_vol():
    h = 1e-6
    bump = (bs.price(F, K, T, DF, 0.2 + h) - bs.price(F, K, T, DF, 0.2 - h)) / (2 * h)
    np.testing.assert_allclose(bs.vega(F, K, T, DF, 0.2), bump, rtol=1e-7)


def test_prices_outside_the_arbitrage_bounds_have_no_vol():
    below_intrinsic = DF * (F - 90.0) - 0.01
    above_forward = DF * F + 0.01
    assert np.isnan(bs.implied_vol([below_intrinsic, above_forward], F, 90.0, T, DF)).all()


def test_unknown_option_type_is_rejected():
    with pytest.raises(ValueError):
        bs.price(F, 100.0, T, DF, 0.2, "straddle")
