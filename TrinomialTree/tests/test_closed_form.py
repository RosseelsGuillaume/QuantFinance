import pytest

from hw_tree import closed_form as cf

from .conftest import A, SIGMA


def test_zero_coupon_put_call_parity(eiopa):
    strike = 0.85
    call = cf.zero_coupon_option(eiopa, A, SIGMA, 5, 10, strike, "call")
    put = cf.zero_coupon_option(eiopa, A, SIGMA, 5, 10, strike, "put")
    assert call - put == pytest.approx(eiopa.discount(10) - strike * eiopa.discount(5), abs=1e-14)


@pytest.mark.parametrize("pricer", ["hw", "bachelier"])
def test_payer_minus_receiver_is_a_forward_swap(eiopa, pricer):
    strike = 0.025
    if pricer == "hw":
        payer = cf.swaption(eiopa, A, SIGMA, 5, 10, strike)
        receiver = cf.swaption(eiopa, A, SIGMA, 5, 10, strike, kind="receiver")
    else:
        payer = cf.bachelier_swaption(eiopa, 0.008, 5, 10, strike)
        receiver = cf.bachelier_swaption(eiopa, 0.008, 5, 10, strike, kind="receiver")
    swap = 100 * cf.annuity(eiopa, 5, 10) * (cf.forward_swap_rate(eiopa, 5, 10) - strike)
    assert payer - receiver == pytest.approx(swap, abs=1e-10)


def test_swaption_tends_to_intrinsic_value_without_vol(eiopa):
    strike = 0.02
    intrinsic = 100 * cf.annuity(eiopa, 5, 10) * (cf.forward_swap_rate(eiopa, 5, 10) - strike)
    assert cf.swaption(eiopa, A, 1e-6, 5, 10, strike) == pytest.approx(intrinsic, rel=1e-8)


def test_jamshidian_survives_extreme_parameters(eiopa):
    # a wide x* range used to fall outside the old fixed [-1, 1] bracket
    price = cf.swaption(eiopa, 0.5, 0.05, 1, 30, 0.10, kind="receiver")
    assert price > 0


def test_atm_normal_vol_inverts_bachelier(eiopa):
    strike = cf.forward_swap_rate(eiopa, 3, 10)
    price = cf.bachelier_swaption(eiopa, 0.0085, 3, 10, strike)
    assert cf.atm_normal_vol(eiopa, price, 3, 10) == pytest.approx(0.0085, rel=1e-14)
