import numpy as np
import pytest

from hw_tree.tree import HullWhiteTree

from .conftest import A, SIGMA


def test_tree_reprices_the_initial_curve(tree, eiopa):
    for t in (0.5, 1, 5, 10):
        assert tree.zero_coupon(0, tree.step_of(t))[tree.j_max] == pytest.approx(eiopa.discount(t), rel=1e-13)
    np.testing.assert_allclose(tree.arrow_debreu.sum(axis=1), eiopa.discount(tree.times), rtol=1e-13)


def test_branching_probabilities_are_valid(tree):
    probabilities = np.vstack((tree.p_up, tree.p_mid, tree.p_down))
    assert probabilities.min() >= 0.0
    np.testing.assert_allclose(probabilities.sum(axis=0), 1.0, atol=1e-14)


def test_branching_matches_the_ou_moments(tree):
    # children of node j sit at k-1, k, k+1 (k = j except at the edges)
    moves = np.vstack((tree._up, tree._mid, tree._down)) - tree.j_max - tree.j
    probabilities = np.vstack((tree.p_up, tree.p_mid, tree.p_down))
    mean = (probabilities * moves).sum(axis=0) * tree.dr
    second = (probabilities * moves**2).sum(axis=0) * tree.dr**2
    m = np.expm1(-A * tree.dt)
    v = SIGMA**2 * -np.expm1(-2 * A * tree.dt) / (2 * A)
    np.testing.assert_allclose(mean, tree.j * tree.dr * m, atol=1e-15)
    np.testing.assert_allclose(second - mean**2, v, rtol=1e-10)


def test_width_is_capped_by_mean_reversion(tree):
    assert tree.j_max == int(np.floor(0.184 / (A * tree.dt))) + 1
    late = tree.arrow_debreu[-1]
    assert (late > 0).sum() == tree.width


def test_unreached_nodes_carry_no_probability(tree):
    for step in (1, 5, tree.j_max - 1):
        assert np.all(tree.arrow_debreu[step][~tree.reached(step)] == 0.0)


def test_a_spread_scales_discount_factors(tree, eiopa):
    s = 0.01
    assert tree.zero_coupon(0, tree.step_of(7), s)[tree.j_max] == pytest.approx(eiopa.discount(7) * np.exp(-7 * s))


def test_off_grid_dates_are_rejected(tree):
    with pytest.raises(ValueError):
        tree.step_of(1 / 7)


def test_invalid_parameters_are_rejected(eiopa):
    with pytest.raises(ValueError):
        HullWhiteTree(eiopa, -0.01, SIGMA, 5, 0.1)
    with pytest.raises(ValueError):
        HullWhiteTree(eiopa, A, SIGMA, 5, 0.3)
