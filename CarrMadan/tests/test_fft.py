import numpy as np
import pytest

from carr_madan import black_scholes as bs
from carr_madan import fft
from carr_madan.models import BlackScholes

F, DF = 100.0, 0.97


@pytest.mark.parametrize("T", [0.05, 0.5, 2.0])
def test_black_scholes_prices_match_the_closed_form(T):
    K = np.linspace(70, 140, 15)
    np.testing.assert_allclose(fft.prices(BlackScholes(0.2), T, F, DF, K, kind="call"),
                               bs.price(F, K, T, DF, 0.2), atol=1e-6)  # spline between FFT nodes


def test_fft_grid_agrees_with_direct_quadrature(heston):
    k, c = fft.call_grid(heston, 1.0)
    for m in np.flatnonzero(np.abs(k) < 0.5)[::40]:
        assert abs(c[m] - fft.call_direct(heston, 1.0, k[m])) < 1e-10


def test_trapezoid_beats_simpson():
    # Re[e^{−ivk}ψ(v)] is even in v: the trapezoidal rule is exponentially accurate, Simpson inherits the error of 2η
    k, exact = None, None
    errors = {}
    for simpson in (False, True):
        k, c = fft.call_grid(BlackScholes(0.2), 1.0, N=2**14, eta=0.5, simpson=simpson)
        near = np.abs(k) < 1
        errors[simpson] = np.abs(c[near] - bs.price(1.0, np.exp(k[near]), 1.0, 1.0, 0.2)).max()
    assert errors[False] < 1e-8 < errors[True]


def test_otm_prices_are_puts_below_the_forward_and_calls_above(heston):
    K = np.array([80.0, 120.0])
    otm = fft.prices(heston, 1.0, F, DF, K)
    np.testing.assert_allclose(otm, [fft.prices(heston, 1.0, F, DF, K, kind="put")[0],
                                     fft.prices(heston, 1.0, F, DF, K, kind="call")[1]])


def test_damping_factor_does_not_change_the_price(heston):
    K = np.array([80.0, 100.0, 120.0])
    reference = fft.prices(heston, 1.0, F, DF, K, alpha=1.5)
    for alpha in (0.75, 1.0, 2.5):
        np.testing.assert_allclose(fft.prices(heston, 1.0, F, DF, K, alpha=alpha), reference, atol=1e-6)


def test_strikes_beyond_the_spline_window_are_refused(heston):
    with pytest.raises(ValueError):
        fft.prices(heston, 1.0, F, DF, [F * np.exp(2.5)])
