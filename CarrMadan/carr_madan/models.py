"""Characteristic functions of X = ln(S_T / F_T) under the T-forward measure.

Working with the log-return over the forward removes rates and dividends from the models: they enter only
through F and DF, which come from put-call parity. Every model must satisfy E[e^X] = φ(−i) = 1 (S/F is a
martingale), which the tests check.
"""

from dataclasses import astuple, dataclass, fields

import numpy as np


@dataclass(frozen=True)
class BlackScholes:
    sigma: float

    bounds = ((1e-3, 3.0),)

    def cf(self, u, T):
        return np.exp(-0.5 * self.sigma**2 * T * (1j * u + u**2))


@dataclass(frozen=True)
class Heston:
    """dS/S = √v dW₁,  dv = κ(θ − v)dt + ξ√v dW₂,  d⟨W₁, W₂⟩ = ρ dt."""

    kappa: float  # mean reversion speed of the variance
    theta: float  # long-run variance
    xi: float     # vol of variance
    rho: float    # spot-variance correlation
    v0: float     # current variance

    bounds = ((1e-2, 20.0), (1e-4, 1.0), (1e-2, 5.0), (-0.999, 0.999), (1e-4, 1.0))

    def cf(self, u, T):
        # "little trap" form of Albrecher et al. (2007): g uses −d, so the log never crosses its branch cut
        kappa, theta, xi, rho, v0 = self.kappa, self.theta, self.xi, self.rho, self.v0
        beta = kappa - 1j * rho * xi * u
        d = np.sqrt(beta**2 + xi**2 * (1j * u + u**2))
        g = (beta - d) / (beta + d)
        decay = np.exp(-d * T)
        C = kappa * theta / xi**2 * ((beta - d) * T - 2 * np.log((1 - g * decay) / (1 - g)))
        D = (beta - d) / xi**2 * (1 - decay) / (1 - g * decay)
        return np.exp(C + D * v0)

    def feller(self):
        """2κθ/ξ²: above 1 the variance never reaches 0. Index calibrations are usually below."""
        return 2 * self.kappa * self.theta / self.xi**2


@dataclass(frozen=True)
class Bates(Heston):
    """Heston plus compound Poisson jumps in ln S, intensity λ, jump size ~ N(μ_J, σ_J²)."""

    lam: float = 0.0
    mu_j: float = 0.0
    sigma_j: float = 0.0

    bounds = Heston.bounds + ((0.0, 5.0), (-0.5, 0.2), (1e-3, 0.5))

    def cf(self, u, T):
        jump_cf = np.exp(1j * u * self.mu_j - 0.5 * self.sigma_j**2 * u**2)
        compensator = np.exp(self.mu_j + 0.5 * self.sigma_j**2) - 1  # keeps E[e^X] = 1
        return super().cf(u, T) * np.exp(self.lam * T * (jump_cf - 1 - 1j * u * compensator))


def names(model_type) -> list[str]:
    return [f.name for f in fields(model_type)]


def to_array(model) -> np.ndarray:
    return np.array(astuple(model))
