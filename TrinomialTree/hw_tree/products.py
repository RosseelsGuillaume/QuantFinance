"""Pricers on the Hull-White tree.

Every pricer takes an optional `spread`, added to all node rates when
discounting. With spread = 0 it is the plain model price; solving for the
spread that matches a market price gives the option-adjusted spread.
"""

from __future__ import annotations

from typing import Callable, Mapping

import numpy as np

from .bootstrap import Bond
from .tree import HullWhiteTree


def _sign(kind: str, positive: str, negative: str) -> float:
    if kind == positive:
        return 1.0
    if kind == negative:
        return -1.0
    raise ValueError(f"kind must be {positive!r} or {negative!r}, got {kind!r}")


def backward_induction(
    tree: HullWhiteTree,
    last_step: int,
    cashflows: Mapping[int, float | np.ndarray],
    exercise: Mapping[int, Callable[[np.ndarray], np.ndarray]] | None = None,
    spread: float = 0.0,
) -> float:
    """Roll values back from `last_step` to today.

    At each step: roll back one step, apply the exercise rule to the value
    excluding that date's cash flow, then add the cash flow (expressed as a
    value at the node).
    """
    exercise = exercise or {}
    values = np.zeros(tree.width)
    for step in range(last_step, -1, -1):
        if step < last_step:
            values = tree.rollback(values, step, spread)
            if step in exercise:
                values = exercise[step](values)
        if step in cashflows:
            values = values + cashflows[step]
    return float(values[tree.j_max])


def fixed_rate_bond(
    tree: HullWhiteTree,
    coupon: float,
    maturity: float,
    frequency: int = 1,
    notional: float = 100.0,
    call_schedule: Mapping[float, float] | None = None,
    put_schedule: Mapping[float, float] | None = None,
    spread: float = 0.0,
) -> float:
    """Fixed-rate bullet bond, optionally callable by the issuer or putable by the holder.

    Schedules map exercise dates to exercise prices (ex-coupon): on an exercise
    date the holder gets that date's coupon plus the exercise price. The
    exercise decision is taken on spread-adjusted values, the usual OAS
    convention.
    """
    times, amounts = Bond(maturity, coupon, frequency, notional).cashflows()
    cashflows = {tree.step_of(t): amount for t, amount in zip(times, amounts)}
    last = tree.step_of(maturity)

    exercise = {tree.step_of(t): (lambda v, k=k: np.minimum(v, k)) for t, k in (call_schedule or {}).items()}
    for t, k in (put_schedule or {}).items():
        step = tree.step_of(t)
        if step in exercise:
            raise ValueError("call and put on the same date are not supported")
        exercise[step] = lambda v, k=k: np.maximum(v, k)
    return backward_induction(tree, last, cashflows, exercise, spread)


def cap_floor(
    tree: HullWhiteTree,
    strike: float,
    maturity: float,
    tenor: float,
    notional: float = 100.0,
    kind: str = "cap",
) -> float:
    """Cap or floor on a simple rate fixed at the start of each period, paid at its end.

    Each caplet is valued at its fixing node with N (1 - (1 + K tau) P(t, t + tau))^+.
    Periods start at t = 0, so the first caplet is already fixed.
    """
    sign = _sign(kind, "cap", "floor")
    period = tree.step_of(tenor)
    last = tree.step_of(maturity)
    cashflows = {
        reset: notional * np.maximum(sign * (1.0 - (1.0 + strike * tenor) * tree.zero_coupon(reset, reset + period)), 0.0)
        for reset in range(0, last, period)
    }
    return backward_induction(tree, last, cashflows)


def floating_rate_note(
    tree: HullWhiteTree,
    maturity: float,
    tenor: float,
    margin: float = 0.0,
    cap: float | None = None,
    floor: float | None = None,
    notional: float = 100.0,
    spread: float = 0.0,
) -> float:
    """FRN paying min(max(L + margin, floor), cap) on a simple rate L fixed in advance.

    The index L comes from the risk-free tree; `spread` only affects
    discounting, including between fixing and payment date.
    """
    period = tree.step_of(tenor)
    last = tree.step_of(maturity)
    cashflows = {}
    for reset in range(0, last, period):
        index = (1.0 / tree.zero_coupon(reset, reset + period) - 1.0) / tenor
        rate = np.clip(index + margin, -np.inf if floor is None else floor, np.inf if cap is None else cap)
        cashflows[reset] = notional * tenor * rate * tree.zero_coupon(reset, reset + period, spread)
    cashflows[last] = notional
    return backward_induction(tree, last, cashflows, spread=spread)


def zero_coupon_option(
    tree: HullWhiteTree,
    expiry: float,
    bond_maturity: float,
    strike: float,
    kind: str = "call",
    notional: float = 100.0,
) -> float:
    sign = _sign(kind, "call", "put")
    step = tree.step_of(expiry)
    payoff = notional * np.maximum(sign * (tree.zero_coupon(step, tree.step_of(bond_maturity)) - strike), 0.0)
    return backward_induction(tree, step, {step: payoff})


def _swap_at_nodes(tree, start_step, end, strike, frequency, sign):
    """Value at `start_step` of a unit-notional swap paying fixed (sign=1) or receiving fixed (sign=-1) until `end`."""
    start = start_step * tree.dt
    n = int(round((end - start) * frequency))
    coupon_bond = sum(
        (strike / frequency + (k == n)) * tree.zero_coupon(start_step, tree.step_of(start + k / frequency))
        for k in range(1, n + 1)
    )
    return sign * (1.0 - coupon_bond)


def swaption(
    tree: HullWhiteTree,
    expiry: float,
    swap_end: float,
    strike: float,
    frequency: int = 1,
    notional: float = 100.0,
    kind: str = "payer",
    bermudan: bool = False,
) -> float:
    """European or co-terminal Bermudan swaption.

    The Bermudan can be exercised on every fixed payment date from `expiry`
    to the last one before `swap_end`, into the swap running until `swap_end`
    (a 5y-into-5y Bermudan is exercisable at years 5, 6, 7, 8 and 9).
    """
    sign = _sign(kind, "payer", "receiver")
    first = tree.step_of(expiry)
    if not bermudan:
        payoff = notional * np.maximum(_swap_at_nodes(tree, first, swap_end, strike, frequency, sign), 0.0)
        return backward_induction(tree, first, {first: payoff})

    steps = [tree.step_of(t) for t in np.arange(expiry, swap_end - 1e-9, 1.0 / frequency)]
    swaps = {s: notional * _swap_at_nodes(tree, s, swap_end, strike, frequency, sign) for s in steps}
    exercise = {s: (lambda v, e=swaps[s]: np.maximum(v, e)) for s in steps[:-1]}
    return backward_induction(tree, steps[-1], {steps[-1]: np.maximum(swaps[steps[-1]], 0.0)}, exercise)
