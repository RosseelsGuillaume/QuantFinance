import numpy as np
import pytest

from hw_tree.bootstrap import Bond, bond_universe, bootstrap, bootstrap_par_yields, par_rate, price_bonds


def test_short_bond_has_a_single_pro_rata_coupon():
    times, amounts = Bond(0.25, 0.04).cashflows()
    assert times == pytest.approx([0.25]) and amounts == pytest.approx([101.0])


def test_long_bond_schedule_runs_backwards_from_maturity():
    times, amounts = Bond(2.5, 0.04).cashflows()
    assert times == pytest.approx([0.5, 1.5, 2.5])
    assert amounts == pytest.approx([2.0, 4.0, 104.0])


def test_par_rate_gives_a_price_of_100(eiopa):
    for maturity in (1, 7, 30):
        assert Bond(maturity, par_rate(eiopa, maturity)).price(eiopa) == pytest.approx(100.0, abs=1e-10)


def test_dense_universe_recovers_the_curve_exactly(eiopa):
    bonds = bond_universe(eiopa, range(1, 51))
    curve = bootstrap(bonds, price_bonds(eiopa, bonds))
    t = np.arange(1, 51)
    np.testing.assert_allclose(curve.discount(t), eiopa.discount(t), rtol=1e-12)


def test_sparse_universe_is_exact_at_pillars_and_close_in_between(eiopa):
    pillars = [1, 2, 3, 5, 7, 10, 15, 20, 25, 30, 40, 50]
    bonds = bond_universe(eiopa, pillars)
    curve = bootstrap(bonds, price_bonds(eiopa, bonds))
    np.testing.assert_allclose([b.price(curve) for b in bonds], price_bonds(eiopa, bonds), atol=1e-9)
    t = np.arange(0.25, 50.01, 0.25)
    gap_bp = np.abs(curve.zero_rate(t) - eiopa.zero_rate(t)) * 1e4
    assert gap_bp.max() < 5.0  # interpolation error only


def test_ecb_par_yields_are_repriced_at_par(ecb_par):
    curve = bootstrap_par_yields(ecb_par)
    for t, c in ecb_par.items():
        assert Bond(t, c).price(curve) == pytest.approx(100.0, abs=1e-10)


def test_noisy_prices_are_still_fitted_exactly(eiopa):
    bonds = bond_universe(eiopa, range(1, 31))
    noisy = price_bonds(eiopa, bonds, noise=0.02, seed=1)
    curve = bootstrap(bonds, noisy)
    np.testing.assert_allclose([b.price(curve) for b in bonds], noisy, atol=1e-9)


def test_bootstrap_rejects_duplicate_maturities():
    with pytest.raises(ValueError):
        bootstrap([Bond(1, 0.02), Bond(1, 0.03)], [100.0, 101.0])
