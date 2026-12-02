# Tests

```bash
uv run pytest CarrMadan/tests           # 43 tests, about 10 seconds
uv run pytest CarrMadan/tests -k fft -v # a subset, verbose
```

## Why test a pricing model

A Fourier pricer rarely fails loudly. A wrong sign in a characteristic function, a missing `u`, a variance where a
volatility should be: the FFT still returns smooth, plausible prices, a few percent off. The previous version of this
project had exactly such errors in Heston and Bates, and it ran without complaint. So the tests check
**properties a correct implementation must satisfy**, each one chosen to fail on a realistic mistake.

| Kind | Idea | Example |
|---|---|---|
| **Exact identity** | must hold to machine precision whatever the parameters | φ(−i) = 1 (S/F is a martingale) |
| **Independent benchmark** | same number by two unrelated methods | FFT vs adaptive quadrature; FFT vs Monte Carlo |
| **Limit case** | the model must reduce to a simpler one with a closed form | Heston with ξ → 0 is Black-Scholes; Bates with constant variance is Merton |
| **Published value** | reference result from the literature | Heston price of Fang & Oosterlee (2008) |
| **Round trip** | generate data with known inputs, check they come back | calibration recovers the Heston parameters |
| **Negative test** | a known defect must be detected | a mispriced strike is flagged as a tradeable butterfly |

Tolerances come from the method: `1e-12` for identities, `1e-6` of the forward where a cubic spline sits between
the FFT grid and the strike, three standard errors for Monte Carlo, the noise level for data-driven checks.

The synthetic tests (`conftest.py::make_chain`) price a full chain of calls and puts with a Heston model close to the
SPX calibration (κ = 3, θ = 0.05, ξ = 1, ρ = −0.7, v₀ = 0.03, Feller ratio 0.3), so they exercise the same regime
as the real data. One test runs on the frozen SPX snapshot.

## `test_black_scholes.py`: the reference everything is quoted against

| Test | Why | How |
|---|---|---|
| `call_minus_put_is_the_discounted_forward_payoff` | parity is the identity the whole parity module relies on | C − P = DF(F − K) to 1e-12 on five strikes |
| `implied_vol_inverts_the_price` | every calibration error is reported in vol | price → vol → price for vols from 10 % to 80 %, calls and puts |
| `vega_is_the_derivative_in_vol` | vega is the weight of the calibration objective | analytic vega vs central difference, relative 1e-7 |
| `prices_outside_the_arbitrage_bounds_have_no_vol` | the solver must not invent a vol for an impossible price | below intrinsic or above DF·F gives NaN |
| `unknown_option_type_is_rejected` | a typo in "put" must not price a call | ValueError |

## `test_models.py`: the characteristic functions

| Test | Why | How |
|---|---|---|
| `characteristic_functions_are_martingales` | φ(0) = 1 says φ is a probability law; φ(−i) = E[S_T/F] = 1 says the drift is right. A wrong compensator in Bates or a wrong sign in Heston's C breaks it | both values to 1e-12, three models, T from one week to five years |
| `heston_matches_the_published_reference_price` | an external benchmark: catches errors that keep the martingale property (the old D term, for instance) | Fang & Oosterlee (2008): S = K = 100, T = 1, κ = 1.5768, θ = 0.0398, ξ = 0.5751, ρ = −0.5711, v₀ = 0.0175 → 5.785155450, within 1e-7 (the reference has 10 digits; FFT and quadrature agree to 1e-14 at 5.785155434) |
| `heston_without_vol_of_vol_is_black_scholes` | with ξ → 0 and v₀ = θ the variance is constant | ξ = 1e-3, ρ = 0: Black-Scholes prices with σ² = θ within 1e-5. With ρ ≠ 0 the gap is O(ρξ) (a skew), so ρ = 0 isolates the O(ξ²) limit |
| `bates_without_jumps_is_heston` | the jump factor must be exactly 1 when λ = 0 | characteristic functions equal to 1e-14 |
| `bates_with_constant_variance_is_merton` | an independent closed form for the jump part: conditional on n jumps, ln S_T is Gaussian, so the call is a Poisson mixture of Black prices | Merton series (40 terms) vs FFT, within 1e-4. It would have caught the old σ_J-instead-of-σ_J² error |
| `feller_ratio` | the ratio printed in the notebook | 2κθ/ξ² = 1 on a boundary case; below 1 for the SPX-like parameters |

## `test_fft.py`: the Carr-Madan pricer

| Test | Why | How |
|---|---|---|
| `black_scholes_prices_match_the_closed_form` | end-to-end check of the FFT, the grid, the spline and the scaling DF·F | 15 strikes, T = 0.05, 0.5, 2, within 1e-6 (the spline between FFT nodes at one week) |
| `fft_grid_agrees_with_direct_quadrature` | separates the FFT discretisation from the characteristic function | Heston, FFT grid points vs `scipy.integrate.quad` of the same integrand, within 1e-10 |
| `trapezoid_beats_simpson` | the documented choice of weights | at η = 0.5 the trapezoidal error is below 1e-8 and Simpson's above |
| `otm_prices_are_puts_below_the_forward_and_calls_above` | calibration compares OTM quotes to OTM model prices | `kind="otm"` equals the put below F and the call above |
| `damping_factor_does_not_change_the_price` | α is a numerical device; the price must not depend on it | α = 0.75, 1, 2.5 vs 1.5, within 1e-6 |
| `strikes_beyond_the_spline_window_are_refused` | silent extrapolation of a spline is a classic source of wrong wing prices | ln K/F = 2.5 raises ValueError |

## `test_parity.py`: discount factors and forwards

| Test | Why | How |
|---|---|---|
| `regression_recovers_discount_factor_and_forward` | round trip on noise-free quotes | Heston chain with r = 4 %, q = 1 %: r and q recovered within 1e-6, F within 1e-8 |
| `short_expiry_takes_its_rate_from_the_others_and_keeps_its_forward` | the interpolation rule of the notebook | one cent of noise on a one-week expiry: flagged "DF interpolated", rate equal to the next expiry's (flat extrapolation), forward within 5 cents |
| `main_root_keeps_the_class_with_most_quotes` | SPX and SPXW must not be mixed on one expiry | the class with more quotes is the one kept |
| `spx_snapshot_gives_plausible_rates_and_dividends` | the real data path | on the frozen snapshot, at least 10 expiries beyond three months pass the regression, with r in [3 %, 7 %] and q in [0, 3 %] |

## `test_calibration.py`: filters and calibration

| Test | Why | How |
|---|---|---|
| `funnel_only_removes_quotes` | the funnel table must be readable top to bottom | counts never increase, and the last equals the size of the set |
| `selected_quotes_are_out_of_the_money_and_within_two_deviations` | the two key filters | every put has k < 0, every call k ≥ 0, every \|standardised moneyness\| ≤ 2 |
| `heston_parameters_are_recovered_from_heston_prices` | round trip: the optimiser, the objective and the pricer together | five parameters within 1e-4 relative from a distant starting point, IV RMSE below 1e-6 |
| `vega_weighted_error_approximates_the_iv_error` | the calibration objective is a first-order approximation; its error must be second order | for a model 1 vol point off, the gap with the true IV error is under 10 % of it; for 0.5 point, the relative gap shrinks by at least 40 % |
| `black_scholes_per_expiry_recovers_a_flat_vol` | the per-expiry loop | a flat 25 % surface gives σ = 25 % on every expiry |

## `test_arbitrage.py`: static arbitrage

| Test | Why | How |
|---|---|---|
| `black_scholes_prices_are_free_of_static_arbitrage` | no false positives | no violation on a Black-Scholes slice |
| `a_mispriced_strike_breaks_convexity_and_is_tradeable` | the detector finds real arbitrage | a call one dollar too expensive: butterfly violations, all tradeable through a 5-cent spread, the largest centred on that strike |
| `violation_within_the_spread_is_not_tradeable` | the tradeable flag uses bid and ask | a body 3 cents above its wings with a 5-cent half-spread: violation on mids, not tradeable |
| `calls_cheaper_than_their_slope_allows_break_the_vertical_bound` | the upper vertical bound | a slope of −2 is flagged "slope below −DF" |
| `drop_tradeable_removes_the_bad_quote_and_nothing_else` | the cleaning step must be surgical | one quote bumped by a dollar in a Heston chain: exactly that quote is dropped |
| `total_variance_decreasing_in_maturity_is_a_calendar_arbitrage` | the calendar check | 30 % at 6 months and 20 % at one year: violated at all 5 strikes |
| `model_density_is_a_probability` | Breeden-Litzenberger on a model slice | Heston density non-negative and integrating to 1 within 1 % on ln K/F ∈ [−1.5, 1] |

## `test_montecarlo.py`: the simulation engine

| Test | Why | How |
|---|---|---|
| `black_scholes_paths_are_a_martingale` | the simplest check of the drift | E[S_T/F] = 1 within three standard errors, 200,000 paths |
| `heston_qe_matches_carr_madan` | independent benchmark of both the QE scheme and the characteristic function | three OTM options, 100 steps, 200,000 paths, within three standard errors |
| `bates_jumps_match_carr_madan` | same for the jumps and their compensator | same test on Bates |
| `simulation_stays_finite_when_feller_fails` | the reason for the QE scheme: an Euler scheme would take √ of a negative variance | Feller ratio 0.3, all paths finite |
| `antithetic_pairs_reduce_the_standard_error_of_the_atm_call` | antithetic variates must help where the payoff is closest to linear | same seed and paths count, smaller standard error for the ATM call |
| `antithetic_draws_need_an_even_number_of_paths` | an odd count would silently drop a path or misalign arrays | 1,001 antithetic paths raise ValueError |
| `antithetic_standard_error_is_computed_on_pairs` | the classic mistake is to treat the 2n antithetic draws as independent | perfectly anti-correlated pairs give a standard error of exactly 0 |

## `test_market_data.py`: the Yahoo loader

| Test | Why | How |
|---|---|---|
| `yahoo_columns_are_tidied` | the only network-dependent code, tested without the network | a two-row Yahoo-like frame: option class parsed from the contract symbol, T = 1/365 one day before 16:00 New York, mid NaN when the bid is missing |
