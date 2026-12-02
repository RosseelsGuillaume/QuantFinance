import numpy as np
import pytest
from scipy.stats import poisson

from carr_madan import black_scholes as bs
from carr_madan import fft
from carr_madan.models import Bates, BlackScholes, Heston

K = np.array([70.0, 85.0, 100.0, 115.0, 130.0])


def test_characteristic_functions_are_martingales(heston, bates):
    # φ(0) = 1 (a probability law) and φ(−i) = E[S_T/F] = 1 (no drift once rates are in F)
    for model in (BlackScholes(0.2), heston, bates):
        for T in (0.02, 1.0, 5.0):
            np.testing.assert_allclose(model.cf(np.array([0.0, -1j]), T), [1.0, 1.0], atol=1e-12)


def test_heston_matches_the_published_reference_price():
    # Fang & Oosterlee (2008), Heston test case: S = K = 100, T = 1, r = q = 0 -> 5.785155450 (10 digits)
    model = Heston(kappa=1.5768, theta=0.0398, xi=0.5751, rho=-0.5711, v0=0.0175)
    assert abs(fft.prices(model, 1.0, 100.0, 1.0, [100.0], kind="call")[0] - 5.785155450) < 1e-7


def test_heston_without_vol_of_vol_is_black_scholes():
    # with ξ → 0 and v0 = θ the variance stays at θ: Black-Scholes with σ² = θ. With ρ ≠ 0 the gap is O(ρξ)
    # (a skew), with ρ = 0 it is O(ξ²)
    model = Heston(kappa=1.0, theta=0.04, xi=1e-3, rho=0.0, v0=0.04)
    np.testing.assert_allclose(fft.prices(model, 1.0, 100.0, 0.98, K, kind="call"),
                               bs.price(100.0, K, 1.0, 0.98, 0.2), atol=1e-5)


def test_bates_without_jumps_is_heston(heston):
    no_jumps = Bates(*vars(heston).values(), lam=0.0, mu_j=-0.1, sigma_j=0.1)
    u = np.linspace(0, 50, 101)
    np.testing.assert_allclose(no_jumps.cf(u, 1.0), heston.cf(u, 1.0), atol=1e-14)


def test_bates_with_constant_variance_is_merton():
    # Merton (1976): conditional on n jumps, ln S_T is Gaussian, so the call is a Poisson mixture of Black prices
    lam, mu, delta, sigma, T, F, DF = 0.5, -0.1, 0.15, 0.2, 1.0, 100.0, 0.98
    model = Bates(kappa=1.0, theta=sigma**2, xi=1e-3, rho=0.0, v0=sigma**2, lam=lam, mu_j=mu, sigma_j=delta)
    kappa_j = np.exp(mu + delta**2 / 2) - 1
    n = np.arange(40)
    forwards = F * np.exp(-lam * kappa_j * T + n * (mu + delta**2 / 2))
    vols = np.sqrt(sigma**2 + n * delta**2 / T)
    merton = [poisson.pmf(n, lam * T) @ bs.price(forwards, k, T, DF, vols) for k in K]
    np.testing.assert_allclose(fft.prices(model, T, F, DF, K, kind="call"), merton, atol=1e-4)


def test_feller_ratio(heston):
    assert Heston(2.0, 0.04, 0.4, -0.5, 0.04).feller() == pytest.approx(1.0)
    assert heston.feller() < 1  # equity-index calibrations break the Feller condition
