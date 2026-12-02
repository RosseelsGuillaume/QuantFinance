import numpy as np
import pytest

from hw_tree.curve import ZeroCurve, key_rate_shift

KEYS = (2, 5, 10, 20, 30)


def test_eiopa_loader_reads_the_euro_column(eiopa):
    assert eiopa.maturities[0] == 1 and eiopa.maturities[-1] == 150
    # values read from the workbook, sheet RFR_spot_no_VA
    assert eiopa.zero_rate(1.0) == pytest.approx(0.03138, abs=1e-12)
    assert eiopa.zero_rate(4.0) == pytest.approx(0.03293, abs=1e-12)


def test_ecb_loader_reads_all_tenors_in_decimal(ecb_par):
    assert len(ecb_par) == 17
    assert ecb_par.index[0] == 0.25 and ecb_par.index[-1] == 30
    assert ecb_par[10.0] == pytest.approx(0.033363663906)


def test_curve_reprices_its_pillars():
    t, r = np.array([1.0, 2.0, 5.0]), np.array([0.02, 0.025, 0.03])
    curve = ZeroCurve.from_zero_rates(t, r)
    np.testing.assert_allclose(curve.discount(t), (1 + r) ** -t, rtol=1e-14)


def test_interpolation_is_log_linear_and_extrapolation_flat_forward():
    curve = ZeroCurve.from_zero_rates([1.0, 3.0], [0.02, 0.03], "continuous")
    assert np.log(curve.discount(2.0)) == pytest.approx(np.log(curve.discount([1.0, 3.0])).mean())
    forward = np.log(curve.discount(1.0) / curve.discount(3.0)) / 2
    assert curve.discount(5.0) == pytest.approx(curve.discount(3.0) * np.exp(-2 * forward))


def test_invalid_pillars_are_rejected():
    with pytest.raises(ValueError):
        ZeroCurve(np.array([2.0, 1.0]), np.array([0.0, 0.0]))


def test_parallel_shift_moves_continuous_zero_rates(eiopa):
    t = np.array([1.0, 7.0, 40.0])
    shifted = eiopa.shifted(0.01)
    np.testing.assert_allclose(shifted.zero_rate(t, "continuous") - eiopa.zero_rate(t, "continuous"), 0.01)


def test_key_rate_bumps_add_up_to_a_parallel_shift():
    t = np.linspace(0.5, 60, 200)
    total = sum(key_rate_shift(k, KEYS, 1.0)(t) for k in KEYS)
    np.testing.assert_allclose(total, 1.0)
    assert key_rate_shift(10, KEYS, 1.0)(np.array([5.0, 7.5, 10.0, 15.0, 20.0])) == pytest.approx([0, 0.5, 1, 0.5, 0])
