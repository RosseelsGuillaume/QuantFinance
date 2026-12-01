"""Hull-White one-factor trinomial tree, fitted exactly to the initial curve.

    dr = (theta(t) - a r) dt + sigma dW

Construction follows Hull & White (1994):

1. Build the tree of the centred process R* (dR* = -a R* dt + sigma dW,
   R*(0) = 0) with spacing dR = sqrt(3 V). Branching is standard for
   |j| < j_max and bends back towards the centre at the edges, which caps the
   width of the tree at 2 j_max + 1.
2. Shift each time slice by alpha_i so that the tree reprices P(0, t_{i+1}).
   With Arrow-Debreu prices Q_ij the shift is explicit, no root search:

       alpha_i = [ln sum_j Q_ij exp(-j dR dt) - ln P(0, t_{i+1})] / dt

Every slice is stored on the full width 2 j_max + 1 so the code stays
vectorised; nodes not reached yet carry a zero Arrow-Debreu price.
`R_ij` is the continuously compounded rate over [t_i, t_{i+1}].
"""

from __future__ import annotations

import numpy as np

from .curve import ZeroCurve

# j_max = smallest integer above 0.184 / (a dt): keeps all branching probabilities positive
J_MAX_FACTOR = 0.184
GRID_TOL = 1e-9


class HullWhiteTree:
    """Tree fitted to `curve`, with mean reversion `a`, normal vol `sigma` (0.01 = 100 bp),
    built up to `horizon` years in steps of `dt` years."""

    def __init__(self, curve: ZeroCurve, a: float, sigma: float, horizon: float, dt: float):
        if min(a, sigma, horizon, dt) <= 0.0:
            raise ValueError("a, sigma, horizon and dt must be positive")
        n_steps = int(round(horizon / dt))
        if abs(n_steps * dt - horizon) > GRID_TOL:
            raise ValueError("horizon must be a multiple of dt")

        self.curve, self.a, self.sigma, self.dt = curve, a, sigma, dt
        self.n_steps = n_steps
        self.times = dt * np.arange(n_steps + 1)
        self._zc_cache = {}
        self._build_geometry()
        self._fit_to_curve()

    def _build_geometry(self):
        a, dt = self.a, self.dt
        m = np.expm1(-a * dt)  # exact E[dR*] / R*
        variance = self.sigma**2 * -np.expm1(-2.0 * a * dt) / (2.0 * a)
        self.dr = np.sqrt(3.0 * variance)
        self.j_max = int(np.floor(J_MAX_FACTOR / -m)) + 1
        self.j = np.arange(-self.j_max, self.j_max + 1)
        self.width = self.j.size

        # index of the middle child: j itself, except at the edges where branching bends inwards
        mid = self.j + self.j_max
        mid[0] += 1
        mid[-1] -= 1
        self._mid, self._up, self._down = mid, mid + 1, mid - 1

        jm = self.j * m
        p_up = 1 / 6 + (jm**2 + jm) / 2
        p_mid = 2 / 3 - jm**2
        p_down = 1 / 6 + (jm**2 - jm) / 2
        top, bot = jm[-1], jm[0]  # edge branching: (j, j-1, j-2) at the top, (j+2, j+1, j) at the bottom
        p_up[-1], p_mid[-1], p_down[-1] = 7 / 6 + (top**2 + 3 * top) / 2, -1 / 3 - top**2 - 2 * top, 1 / 6 + (top**2 + top) / 2
        p_up[0], p_mid[0], p_down[0] = 1 / 6 + (bot**2 - bot) / 2, -1 / 3 - bot**2 + 2 * bot, 7 / 6 + (bot**2 - 3 * bot) / 2
        if min(p_up.min(), p_mid.min(), p_down.min()) < -1e-12:
            raise RuntimeError("negative branching probability")
        self.p_up, self.p_mid, self.p_down = p_up, p_mid, p_down

    def _fit_to_curve(self):
        dt, width = self.dt, self.width
        market = np.asarray(self.curve.discount(self.times))
        shape = np.exp(-self.j * self.dr * dt)

        self.alphas = np.empty(self.n_steps)
        self._node_discounts = np.empty((self.n_steps, width))
        # Q[i] / P(0, t_i) is the distribution of the short rate under the t_i-forward measure
        self.arrow_debreu = np.zeros((self.n_steps + 1, width))
        q = np.zeros(width)
        q[self.j_max] = 1.0
        self.arrow_debreu[0] = q
        for i in range(self.n_steps):
            self.alphas[i] = (np.log(q @ shape) - np.log(market[i + 1])) / dt
            self._node_discounts[i] = np.exp(-(self.alphas[i] + self.j * self.dr) * dt)
            flow = q * self._node_discounts[i]
            q = (
                np.bincount(self._up, self.p_up * flow, minlength=width)
                + np.bincount(self._mid, self.p_mid * flow, minlength=width)
                + np.bincount(self._down, self.p_down * flow, minlength=width)
            )
            self.arrow_debreu[i + 1] = q

    def short_rates(self, step: int) -> np.ndarray:
        return self.alphas[step] + self.j * self.dr

    def reached(self, step: int) -> np.ndarray:
        """Mask of the nodes that exist at `step` (the tree is narrower before j_max)."""
        return np.abs(self.j) <= min(step, self.j_max)

    def rollback(self, values: np.ndarray, step: int, spread: float = 0.0) -> np.ndarray:
        """Discounted expectation at `step` of values known at `step + 1`.

        `spread` is added to every node rate, which is how the OAS enters.
        """
        expectation = self.p_up * values[self._up] + self.p_mid * values[self._mid] + self.p_down * values[self._down]
        discount = self._node_discounts[step]
        if spread:
            discount = discount * np.exp(-spread * self.dt)
        return discount * expectation

    def zero_coupon(self, step: int, maturity_step: int, spread: float = 0.0) -> np.ndarray:
        """P(t_step, t_maturity) at every node of `step`.

        Cached (read-only) without spread only: an OAS search tries many spreads.
        """
        if not 0 <= step <= maturity_step <= self.n_steps:
            raise ValueError("need 0 <= step <= maturity_step <= n_steps")
        key = (step, maturity_step)
        if spread or key not in self._zc_cache:
            values = np.ones(self.width)
            for s in range(maturity_step - 1, step - 1, -1):
                values = self.rollback(values, s, spread)
            if spread:
                return values
            values.setflags(write=False)
            self._zc_cache[key] = values
        return self._zc_cache[key]

    def step_of(self, t: float) -> int:
        step = int(round(t / self.dt))
        if abs(step * self.dt - t) > GRID_TOL or not 0 <= step <= self.n_steps:
            raise ValueError(f"t = {t} is not on the tree grid (dt = {self.dt})")
        return step
