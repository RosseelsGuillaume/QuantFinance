import numpy as np
import pytest

from hw_tree import closed_form as cf
from hw_tree import products as p
from hw_tree.bootstrap import Bond
from hw_tree.tree import HullWhiteTree

from .conftest import A, SIGMA

SCHEDULE = {t: 100.0 for t in range(3, 10)}


def test_straight_bond_is_discounted_cash_flows_whatever_the_vol(eiopa, tree):
    expected = Bond(10, 0.03).price(eiopa)
    low_vol = HullWhiteTree(eiopa, A, 0.002, 10, 1 / 24)
    assert p.fixed_rate_bond(tree, 0.03, 10) == pytest.approx(expected, rel=1e-12)
    assert p.fixed_rate_bond(low_vol, 0.03, 10) == pytest.approx(expected, rel=1e-12)


def test_broken_period_bond_uses_the_same_schedule_as_the_curve_pricer(eiopa, tree):
    # 2.5y annual bond: short first coupon, used to raise a KeyError
    assert p.fixed_rate_bond(tree, 0.03, 2.5) == pytest.approx(Bond(2.5, 0.03).price(eiopa), rel=1e-12)


def test_cached_zero_coupons_cannot_be_modified(tree):
    with pytest.raises(ValueError):
        tree.zero_coupon(0, 12)[0] = 1.0


def test_embedded_options_order_the_prices(tree):
    straight = p.fixed_rate_bond(tree, 0.03, 10)
    assert p.fixed_rate_bond(tree, 0.03, 10, call_schedule=SCHEDULE) < straight
    assert p.fixed_rate_bond(tree, 0.03, 10, put_schedule=SCHEDULE) > straight


def test_cap_minus_floor_is_a_payer_swap(eiopa, tree):
    strike, tenor = 0.03, 0.25
    swap = sum(eiopa.discount(t) - (1 + strike * tenor) * eiopa.discount(t + tenor) for t in np.arange(0, 10, tenor))
    parity = p.cap_floor(tree, strike, 10, tenor) - p.cap_floor(tree, strike, 10, tenor, kind="floor")
    assert parity == pytest.approx(100 * swap, abs=1e-10)


def test_frn_without_margin_prices_at_par(tree):
    assert p.floating_rate_note(tree, 10, 0.25) == pytest.approx(100.0, abs=1e-10)


def test_capped_frn_is_frn_minus_cap(tree):
    margin, cap = 0.005, 0.035
    capped = p.floating_rate_note(tree, 10, 0.25, margin, cap=cap)
    plain = p.floating_rate_note(tree, 10, 0.25, margin)
    assert capped == pytest.approx(plain - p.cap_floor(tree, cap - margin, 10, 0.25), abs=1e-10)


@pytest.mark.parametrize("product", ["zc_option", "cap", "swaption"])
def test_tree_converges_to_closed_form(eiopa, tree, fine_tree, product):
    zc_strike = eiopa.discount(10) / eiopa.discount(5)
    swap_strike = cf.forward_swap_rate(eiopa, 5, 10)
    tree_price, exact = {
        "zc_option": (lambda t: p.zero_coupon_option(t, 5, 10, zc_strike),
                      100 * cf.zero_coupon_option(eiopa, A, SIGMA, 5, 10, zc_strike)),
        "cap": (lambda t: p.cap_floor(t, 0.03, 10, 0.25), cf.cap_floor(eiopa, A, SIGMA, 0.03, 10, 0.25)),
        "swaption": (lambda t: p.swaption(t, 5, 10, swap_strike), cf.swaption(eiopa, A, SIGMA, 5, 10, swap_strike)),
    }[product]
    # the error is not monotone in dt (strike position between nodes), so only bounds are tested
    assert abs(tree_price(tree) / exact - 1) < 2e-3
    assert abs(tree_price(fine_tree) / exact - 1) < 5e-4


def test_bermudan_is_worth_more_than_each_european(eiopa, tree):
    strike = cf.forward_swap_rate(eiopa, 5, 10)
    bermudan = p.swaption(tree, 5, 10, strike, bermudan=True)
    europeans = [p.swaption(tree, t, 10, strike) for t in range(5, 10)]
    assert bermudan > max(europeans)


def test_unknown_kind_is_rejected(tree):
    with pytest.raises(ValueError):
        p.cap_floor(tree, 0.03, 5, 0.25, kind="caplet")
    with pytest.raises(ValueError):
        p.swaption(tree, 1, 5, 0.03, kind="payeur")
