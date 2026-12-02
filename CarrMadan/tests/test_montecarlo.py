import numpy as np
import pytest

from carr_madan import fft
from common import montecarlo as mc

K = np.array([0.8, 1.0, 1.2])
N_PATHS = 200_000


def mc_otm(x, antithetic):
    S = np.exp(x)
    return np.array([mc.estimate(np.maximum(k - S, 0) if k < 1 else np.maximum(S - k, 0), antithetic) for k in K])


def test_black_scholes_paths_are_a_martingale():
    x = mc.black_scholes(0.3, 2.0, N_PATHS, np.random.default_rng(0))
    mean, se = mc.estimate(np.exp(x))
    assert abs(mean - 1) < 3 * se


def test_heston_qe_matches_carr_madan(heston):
    x = mc.heston_qe(**vars(heston), T=1.0, n_steps=100, n_paths=N_PATHS, rng=np.random.default_rng(1))
    est = mc_otm(x, False)
    assert (np.abs(est[:, 0] - fft.prices(heston, 1.0, 1.0, 1.0, K)) < 3 * est[:, 1]).all()


def test_bates_jumps_match_carr_madan(bates):
    x = mc.heston_qe(**vars(bates), T=1.0, n_steps=100, n_paths=N_PATHS, rng=np.random.default_rng(2))
    est = mc_otm(x, False)
    assert (np.abs(est[:, 0] - fft.prices(bates, 1.0, 1.0, 1.0, K)) < 3 * est[:, 1]).all()


def test_simulation_stays_finite_when_feller_fails(heston):
    # the QE scheme samples v exactly at 0 with positive probability instead of crossing it: no √(negative)
    assert heston.feller() < 1
    x = mc.heston_qe(**vars(heston), T=1.0, n_steps=50, n_paths=10_000, rng=np.random.default_rng(3))
    assert np.isfinite(x).all()


def test_antithetic_pairs_reduce_the_standard_error_of_the_atm_call(heston):
    plain = mc_otm(mc.heston_qe(**vars(heston), T=1.0, n_steps=50, n_paths=N_PATHS, rng=np.random.default_rng(4)), False)
    anti = mc_otm(mc.heston_qe(**vars(heston), T=1.0, n_steps=50, n_paths=N_PATHS, rng=np.random.default_rng(4), antithetic=True), True)
    assert anti[1, 1] < plain[1, 1]


def test_antithetic_draws_need_an_even_number_of_paths(heston):
    with pytest.raises(ValueError):
        mc.heston_qe(**vars(heston), T=1.0, n_steps=10, n_paths=1001, rng=np.random.default_rng(5), antithetic=True)


def test_antithetic_standard_error_is_computed_on_pairs():
    # perfectly anti-correlated pairs average to the mean exactly: zero standard error
    mean, se = mc.estimate(np.array([1.0, 2.0, 3.0, 3.0, 2.0, 1.0]), antithetic=True)
    assert mean == 2.0 and se == 0.0

