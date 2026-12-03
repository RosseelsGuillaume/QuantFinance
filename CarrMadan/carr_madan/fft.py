"""Carr-Madan (1999): call prices on a whole log-strike grid from one FFT of the characteristic function.

With X = ln(S_T/F) and k = ln(K/F), the normalised call c(k) = E[(e^X − e^k)⁺] is not integrable in k
(it tends to 1 as k → −∞), so Carr and Madan damp it: e^{αk} c(k) has the Fourier transform

    ψ(v) = φ(v − (α + 1)i) / (α² + α − v² + i(2α + 1)v),     c(k) = e^{−αk}/π ∫₀^∞ Re[e^{−ivk} ψ(v)] dv.

The call is then C(K) = DF · F · c(ln K/F).
"""

import numpy as np
from scipy.integrate import quad
from scipy.interpolate import CubicSpline


def call_grid(model, T, alpha=1.5, N=4096, eta=0.25, simpson=False):
    """(k, c(k)) on the FFT grid k_m = −b + λm, with λη = 2π/N and b = Nλ/2.

    The trapezoidal rule is the default: Re[e^{−ivk}ψ(v)] is even in v, so the Euler-Maclaurin corrections at
    v = 0 vanish and the error falls exponentially with η. Simpson's weights (the paper's choice) equal
    (4·trapezoid(η) − trapezoid(2η))/3, so they inherit the error of the coarser step 2η, divided by 3.
    """
    lam = 2 * np.pi / (N * eta)
    b = N * lam / 2
    v = eta * np.arange(N)
    k = -b + lam * np.arange(N)
    psi = _damped_transform(model, T, v, alpha)
    if simpson:
        weights = eta / 3 * (3 + (-1.0) ** (np.arange(N) + 1))
        weights[0] = eta / 3
    else:
        weights = np.full(N, eta)
        weights[0] = eta / 2
    integral = np.fft.fft(np.exp(1j * b * v) * psi * weights)
    return k, np.exp(-alpha * k) / np.pi * integral.real


def call_direct(model, T, k, alpha=1.5):
    """The same integral by adaptive quadrature at a single k: slow, but free of grid effects."""
    def integrand(v):
        return (np.exp(-1j * v * k) * _damped_transform(model, T, v, alpha)).real
    value, _ = quad(integrand, 0, np.inf, limit=500, epsabs=1e-13, epsrel=1e-10)
    return np.exp(-alpha * k) / np.pi * value


def _damped_transform(model, T, v, alpha):
    """ψ(v), the Fourier transform of the damped call e^{αk} c(k)."""
    return model.cf(v - (alpha + 1) * 1j, T) / (alpha**2 + alpha - v**2 + 1j * (2 * alpha + 1) * v)


def prices(model, T, F, DF, K, kind="otm", width=2.0, **grid):
    """Prices at strikes K, from a cubic spline through the FFT grid on |k| ≤ width.

    kind: 'call', 'put' or 'otm' (puts below the forward, calls above), puts by parity.
    """
    k, c = call_grid(model, T, **grid)
    keep = np.abs(k) <= width
    log_k = np.log(np.asarray(K, float) / F)
    if np.abs(log_k).max() > width:
        raise ValueError(f"strikes beyond |ln K/F| = {width} are outside the spline window")
    call = DF * F * CubicSpline(k[keep], c[keep])(log_k)
    put = call - DF * (F - np.asarray(K, float))
    if kind == "call":
        return call
    if kind == "put":
        return put
    return np.where(log_k < 0, put, call)
