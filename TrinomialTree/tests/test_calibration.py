import numpy as np
import pytest

from hw_tree import calibration as cal

from .conftest import A, SIGMA


def test_coterminal_set_of_a_5y_into_5y_bermudan():
    assert cal.coterminal(5, 10) == [(5, 5), (6, 4), (7, 3), (8, 2), (9, 1)]


def test_exact_quotes_recover_the_parameters(eiopa):
    quotes = cal.hw_quotes(eiopa, cal.grid(range(1, 11, 3), range(1, 11, 3)), A, SIGMA)
    fit = cal.calibrate(eiopa, quotes, guess=(0.08, 0.005))
    assert fit.a == pytest.approx(A, rel=1e-5)
    assert fit.sigma == pytest.approx(SIGMA, rel=1e-5)
    assert fit.rmse_bp < 1e-6


def test_noisy_quotes_recover_the_parameters_approximately(eiopa):
    quotes = cal.hw_quotes(eiopa, cal.grid(), A, SIGMA, noise_bp=1.0, seed=7)
    fit = cal.calibrate(eiopa, quotes)
    assert fit.a == pytest.approx(A, abs=0.005)
    assert fit.sigma == pytest.approx(SIGMA, rel=0.03)
    assert fit.rmse_bp == pytest.approx(1.0, rel=0.3)  # residuals are the noise


def test_fixed_a_fits_sigma_only(eiopa):
    quotes = cal.hw_quotes(eiopa, cal.coterminal(5, 10), A, SIGMA)
    fit = cal.calibrate(eiopa, quotes, a=A)
    assert fit.a == A
    assert fit.sigma == pytest.approx(SIGMA, rel=1e-6)


def test_synthetic_surface_has_realistic_levels():
    vols = cal.eur_normal_vol(*np.array(cal.grid(), dtype=float).T) * 1e4
    assert 60 < vols.min() and vols.max() < 100


def test_quotes_are_consistent_with_their_vols(eiopa):
    quotes = cal.surface_quotes(eiopa, cal.coterminal(5, 10), noise_bp=2.0, seed=3)
    from hw_tree.closed_form import atm_normal_vol
    implied = [atm_normal_vol(eiopa, q.price, q.expiry, q.expiry + q.tenor) for q in quotes.itertuples()]
    np.testing.assert_allclose(implied, quotes["normal_vol"], rtol=1e-12)
