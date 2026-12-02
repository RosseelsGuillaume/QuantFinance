"""Monte Carlo of the log-return X_T = ln(S_T / F_T) under the T-forward measure, with antithetic variates.

Heston uses Andersen's (2008) quadratic-exponential (QE) scheme: the variance step matches the first two
moments of the exact (non-central chi-square) transition, and stays non-negative even when the Feller
condition fails, which is the usual case on equity indices. Bates adds compound Poisson log-normal jumps.
"""

import numpy as np

PSI_SWITCH = 1.5  # Andersen's threshold between the quadratic and the exponential branch


def heston_qe(kappa, theta, xi, rho, v0, T, n_steps, n_paths, rng, antithetic=False,
              lam=0.0, mu_j=0.0, sigma_j=0.0):
    """Terminal X_T on n_paths paths. With antithetic=True the second half mirrors the first half's draws."""
    half = _half(n_paths, antithetic)
    dt = T / n_steps
    decay = np.exp(-kappa * dt)
    # log-price step of Andersen (central discretisation, γ1 = γ2 = 1/2) driven by the variance at both ends
    k0 = -rho * kappa * theta * dt / xi
    k1 = 0.5 * dt * (kappa * rho / xi - 0.5) - rho / xi
    k2 = 0.5 * dt * (kappa * rho / xi - 0.5) + rho / xi
    k3 = 0.5 * dt * (1 - rho**2)
    jump_drift = -lam * (np.exp(mu_j + 0.5 * sigma_j**2) - 1) * dt  # compensator: keeps E[e^X] = 1

    def normals():
        z = rng.standard_normal(half)
        return np.concatenate([z, -z]) if antithetic else z

    def uniforms():
        u = rng.random(half)
        return np.concatenate([u, 1 - u]) if antithetic else u

    v = np.full(n_paths, float(v0))
    x = np.zeros(n_paths)
    for _ in range(n_steps):
        z_v, u, z_x = normals(), uniforms(), normals()
        m = theta + (v - theta) * decay
        s2 = v * xi**2 * decay * (1 - decay) / kappa + theta * xi**2 * (1 - decay) ** 2 / (2 * kappa)
        psi = s2 / m**2
        v_next = np.empty(n_paths)
        quad = psi <= PSI_SWITCH
        b2 = 2 / psi[quad] - 1 + np.sqrt(2 / psi[quad]) * np.sqrt(2 / psi[quad] - 1)
        v_next[quad] = m[quad] / (1 + b2) * (np.sqrt(b2) + z_v[quad]) ** 2
        p = (psi[~quad] - 1) / (psi[~quad] + 1)
        beta = (1 - p) / m[~quad]
        u_exp = u[~quad]
        v_next[~quad] = np.where(u_exp <= p, 0.0, np.log((1 - p) / np.maximum(1 - u_exp, 1e-300)) / beta)
        x += k0 + k1 * v + k2 * v_next + np.sqrt(k3 * (v + v_next)) * z_x + jump_drift
        if lam > 0:
            counts = rng.poisson(lam * dt, half)
            counts = np.concatenate([counts, counts]) if antithetic else counts
            z_j = normals()
            x += counts * mu_j + np.sqrt(counts) * sigma_j * z_j
        v = v_next
    return x


def black_scholes(sigma, T, n_paths, rng, antithetic=False):
    """Exact terminal X_T = −σ²T/2 + σ√T Z."""
    half = _half(n_paths, antithetic)
    z = rng.standard_normal(half)
    z = np.concatenate([z, -z]) if antithetic else z
    return -0.5 * sigma**2 * T + sigma * np.sqrt(T) * z


def estimate(payoffs, antithetic=False):
    """(mean, standard error). Antithetic pairs are averaged first: they are not independent draws."""
    payoffs = np.asarray(payoffs, float)
    if antithetic:
        half = len(payoffs) // 2
        payoffs = (payoffs[:half] + payoffs[half:2 * half]) / 2
    return payoffs.mean(), payoffs.std(ddof=1) / np.sqrt(len(payoffs))



def _half(n_paths, antithetic):
    if antithetic and n_paths % 2:
        raise ValueError("antithetic variates need an even number of paths")
    return n_paths // 2 if antithetic else n_paths
