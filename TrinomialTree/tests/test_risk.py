import numpy as np
import pytest

from hw_tree import products as p
from hw_tree.bootstrap import Bond
from hw_tree.risk import effective_risk, key_rate_durations, solve_spread, z_spread
from hw_tree.tree import HullWhiteTree

from .conftest import A, SIGMA

SCHEDULE = {t: 100.0 for t in range(3, 10)}


def bond_price(curve, **kwargs):
    return p.fixed_rate_bond(HullWhiteTree(curve, A, SIGMA, 10, 1 / 24), 0.03, 10, **kwargs)


def test_oas_equals_z_spread_without_option(eiopa, tree):
    market = 98.0
    oas = solve_spread(lambda s: p.fixed_rate_bond(tree, 0.03, 10, spread=s), market)
    assert oas == pytest.approx(z_spread(eiopa, Bond(10, 0.03), market), abs=1e-10)


def test_oas_is_zero_at_the_model_price(tree):
    model = p.fixed_rate_bond(tree, 0.03, 10, call_schedule=SCHEDULE)
    assert solve_spread(lambda s: p.fixed_rate_bond(tree, 0.03, 10, call_schedule=SCHEDULE, spread=s), model) \
        == pytest.approx(0.0, abs=1e-10)


def test_option_cost_sign(eiopa, tree):
    # same market price for both: Z-spread - OAS is what the option is worth in spread terms
    market = 99.0
    z = z_spread(eiopa, Bond(10, 0.03), market)
    callable_oas = solve_spread(lambda s: p.fixed_rate_bond(tree, 0.03, 10, call_schedule=SCHEDULE, spread=s), market)
    putable_oas = solve_spread(lambda s: p.fixed_rate_bond(tree, 0.03, 10, put_schedule=SCHEDULE, spread=s), market)
    assert z - callable_oas > 0  # investor is short the call
    assert z - putable_oas < 0  # investor is long the put


def test_zero_coupon_duration_is_its_maturity(eiopa):
    _, duration, convexity = effective_risk(lambda c: c.discount(7.0), eiopa, bump=1e-4)
    assert duration == pytest.approx(7.0, rel=1e-7)
    assert convexity == pytest.approx(49.0, rel=1e-4)


def test_callable_has_shorter_duration_and_negative_convexity(eiopa):
    _, d_straight, c_straight = effective_risk(bond_price, eiopa, 0.005)
    _, d_call, c_call = effective_risk(lambda c: bond_price(c, call_schedule=SCHEDULE), eiopa, 0.005)
    assert d_call < d_straight and c_straight > 0 > c_call


def test_key_rate_durations_add_up_to_effective_duration(eiopa):
    krd = key_rate_durations(bond_price, eiopa)
    _, duration, _ = effective_risk(bond_price, eiopa, 0.001)
    assert krd.sum() == pytest.approx(duration, rel=1e-4)
    assert krd[30] == pytest.approx(0.0, abs=1e-12)  # no cash flow beyond 20y
    assert np.argmax(krd.to_numpy()) == 2  # a 10y bullet is mostly 10y risk
