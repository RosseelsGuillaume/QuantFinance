# Carr-Madan on the S&P 500 surface

Pricing by Fourier transform (Carr & Madan, 1999) and calibration of Black-Scholes, Heston and Bates to one
snapshot of the S&P 500 option chain. Rates and dividends are implied by put-call parity, the calibration set is
filtered for liquidity and cleaned of quotes that create arbitrage, and the calibrated models are checked against
the no-arbitrage conditions and against an independent Monte Carlo simulation.

This is a proof of concept on free, delayed data (Yahoo Finance). Each approximation is stated where it is made,
and collected in [Limitations](#limitations-and-extensions).

Contents: [A. Results](#a-results) · [B. Technical background](#b-technical-background) ·
[C. Code organisation](#c-code-organisation) · [Limitations](#limitations-and-extensions)

---

## A. Results

Market data: every listed ^SPX option on 2 December 2026, 15:56 UTC (10:56 New York), spot 7,390.13, frozen in
`data/spx_20261202.parquet`. Every figure is reproduced by `notebook.ipynb` (about six minutes). The interactive
charts live in the notebook; the PNGs below (`figures/<name>.png`, one per key of the notebook's `figs` dict) are
exported separately.

### Key numbers

| Check | Result |
|---|---|
| Expiries whose DF comes from their own parity regression | 19 of 46 (all below two months are interpolated) |
| Implied rate / dividend yield beyond two months | mostly 4.8 %–5.2 % (4.7 %–5.5 %) / 0.5 %–1.4 %, about 1 % |
| Calibration set | 5,779 OTM quotes on 42 expiries (of 21,158 listed); 70 bad quotes removed |
| FFT accuracy, default grid (N = 4096, η = 0.25) | 1.4e-8 (T = 0.05) and 1.4e-9 (T = 1) of the forward, against direct quadrature |
| Cost: one FFT (4,096 strikes) vs adaptive quadrature | one FFT ≈ 1.5 to 2 strikes by quadrature (1.4–2 ms) |
| IV RMSE: Black-Scholes per expiry / Heston / Bates | 2.9–5.6 / 0.41 / 0.34 vol points |
| Heston parameters | κ = 3.33, θ = 0.0545, ξ = 1.15, ρ = −0.73, v₀ = 0.0279 (Feller ratio 0.27) |
| Bates jumps | not identified: λ on its upper bound (5 a year), σ_J on its lower bound (0.1 %) |
| Monte Carlo (QE, 200,000 paths) vs Carr-Madan | all OTM prices within 2.1 standard errors |
| Variance reduction of antithetic variates on OTM options | 1.0 to 1.5 |

### 1. Rates and dividends from the options themselves

![parity](figures/parity_rates.png)

Put-call parity, `C − P = DF·(F − K)`, is a straight line in the strike; its slope and intercept give the discount
factor and the forward of each expiry without any rate curve or dividend forecast. Beyond two months the implied
rate is mostly 4.8 %–5.2 % (extremes 4.7 % and 5.5 %) and the dividend yield 0.5 %–1.4 %, about 1 % up to two years. Below two months the rate is not identified (an error δ on the
slope is δ/T on the rate) and the DF is interpolated, but the forward is still read from the expiry's own pairs.
The table in the notebook records, for every expiry, the number of pairs, the R², the standard error of the rate
and whether the DF was interpolated: 27 of 46 expiries (59 %) were, 23 short ones and 4 end-of-quarter expiries
with bad quotes.

### 2. The Carr-Madan method: two numerical lessons

![grid](figures/fft_grid.png)

* **The trapezoidal rule beats Simpson's** (the paper's recommendation). The integrand is even in the Fourier
  variable, so the trapezoidal error falls exponentially with the step (8e-5, 6e-9, 1e-15 at η = 1, 0.5, 0.25);
  Simpson's weights inherit the error of the step 2η, divided by 3.
* **N and η trade off.** η controls aliasing (copies of the price curve every 2π/η in log-strike), `2π/(Nη)` the
  strike step that the spline must bridge. Only a larger N improves both. The damping α is harmless anywhere in
  [1, 10]; α = 0.1 gives a 9 % error.

### 3. Calibration: Heston fits the surface to 0.4 vol point, except the shortest smiles

![fit](figures/smiles_fit.png)
![residuals](figures/residuals.png)

Heston, with one parameter set for 42 expiries, fits the surface with an RMSE of 0.41 vol point, against 3 to 5.6
points for a flat smile per expiry. The errors concentrate at the shortest expiries (0.4 to 1 point), whose smiles
are more curved than the model allows: one (κ, ξ) cannot give a steep, curved one-week smile and a flat two-year
one. Four random starting points reach the same minimum.

Bates improves the RMSE to 0.34, but its jumps are not identified: λ sits on its upper bound and σ_J on its lower
one (tiny jumps), and λ
stays there when the 2-day expiries and wings out to 3.5 standard deviations are added (σ_J rises to 2–3 %). The
surface asks for frequent small jumps adding short-term kurtosis, not for rare crashes.

### 4. No-arbitrage checks

![density](figures/density.png)

On the market mids, about 1,900 butterfly violations disappear within the bid-ask spread. 70 quotes create
arbitrages that survive the spread and are more than half a vol point out of line: they are data errors (a put
quoted 648 between neighbours at 446) and are dropped before calibration. About 170 small "tradeable" violations
remain, from non-synchronous Yahoo quotes; there is no calendar violation. On the model surfaces, violations can
only be numerical: on the 42 calibration expiries of both models, none with the default grid (tolerance 1e-8 of
DF·F, the FFT accuracy), about 500 with a coarse Fourier step (η = 2) and over 3,000 strike and 1,400 calendar
violations with a short Fourier range (N = 512, η = 0.05).

### 5. Monte Carlo check

![mc](figures/mc.png)

Andersen's QE scheme with 200,000 paths reprices the OTM options of the calibrated Heston and Bates models within
2.1 standard errors of Carr-Madan, although the Feller condition fails. The discretisation bias of an ATM call is
within one standard error from 25 steps on. Antithetic variates reduce the variance by only 1.0 to 1.5 on these
convex payoffs.

### 6. Sensitivities

![parameters](figures/parameters.png)

v₀ and θ set the short and long vol levels, ρ the skew, ξ the curvature, κ how fast the smile flattens with
maturity. The Heston delta (spot bumped, variance fixed) exceeds the Black-Scholes delta at each strike's implied
vol by up to 0.14 near the money: moving the spot moves the smile with it.

---

## B. Technical background

### Notation

`S` spot, `F = F(0, T)` forward to the expiry `T`, `DF = P(0, T)` discount factor, `K` strike, `k = ln(K/F)`
log-moneyness, `X = ln(S_T/F)` log-return over the forward. All models are written for X under the T-forward
measure, where `S_T/F` is a martingale: `E[e^X] = 1`. Rates and dividends then enter only through F and DF:

$$C(K) = DF \cdot E[(S_T - K)^+] = DF \cdot F \cdot c(k), \qquad c(k) = E[(e^X - e^k)^+]$$

### Put-call parity

`C − P = DF·(S_T − K)` in expectation, so `C(K) − P(K) = DF·(F − K)` for every strike. Across strikes this is a line
with slope `−DF` and intercept `DF·F`. The regression is run on strikes with both a call and a put quote within
±10 %·√T of spot (the liquid pairs). Then `r = −ln(DF)/T` and `q = r − ln(F/S)/T`.

The standard error of the slope `s_DF` gives that of the rate, `s_r = s_DF/(DF·T)`: at one week a slope known to
1e-4 leaves the rate uncertain by 0.5 %. An expiry is accepted with at least 5 pairs and `s_r ≤ 25 bp`; otherwise
its zero rate is interpolated linearly in T between accepted expiries (flat outside) and its forward is the median
of `K + (C − P)/DF` over its pairs. For American options (single stocks) parity is only a pair of inequalities and
this step is approximate.

### Characteristic functions

**Black-Scholes**: `X ~ N(−σ²T/2, σ²T)`, `φ(u) = exp(−σ²T(iu + u²)/2)`.

**Heston**: `dS/S = √v dW₁`, `dv = κ(θ − v)dt + ξ√v dW₂`, `d⟨W₁, W₂⟩ = ρ dt`. The characteristic function is
exponential-affine in v₀, `φ(u) = exp(C(u, T) + D(u, T) v₀)`, with, in the form of Albrecher et al. (2007):

$$\beta = \kappa - i\rho\xi u, \quad d = \sqrt{\beta^2 + \xi^2(iu + u^2)}, \quad g = \frac{\beta - d}{\beta + d}$$

$$D = \frac{\beta - d}{\xi^2}\,\frac{1 - e^{-dT}}{1 - g e^{-dT}}, \qquad
C = \frac{\kappa\theta}{\xi^2}\left[(\beta - d)T - 2\ln\frac{1 - g e^{-dT}}{1 - g}\right]$$

The original Heston (1993) form uses `g' = 1/g` and `e^{+dT}`; its complex logarithm crosses the branch cut for
long maturities and the price jumps. This "little trap" form does not.

**Bates**: Heston plus a compound Poisson process of log-jumps `J ~ N(μ_J, σ_J²)` with intensity λ, compensated so
that `E[e^X] = 1`:

$$\varphi_{Bates}(u) = \varphi_{Heston}(u)\,\exp\Big(\lambda T\big(e^{iu\mu_J - \sigma_J^2u^2/2} - 1 - iu(e^{\mu_J + \sigma_J^2/2} - 1)\big)\Big)$$

**Feller condition** `2κθ ≥ ξ²`: when it holds, v never reaches 0. It fails on most equity-index calibrations (0.27
here). It does not affect the characteristic function; it matters for simulation schemes.

**Defects of the previous version** (fixed, each with a test): the Heston `D` term had `θ²` instead of `1/ξ²`,
a missing `u`, `exp(1 − dT)` instead of `exp(−dT)` and counted v₀ twice; Bates used σ_J instead of σ_J²; the Feller
check swapped the long-run variance and the vol of variance (the old parameter names `theta`/`eta` were the
reverse of the usual convention); the calibration ignored its default mode (zero error) and multiplied by the
bid-ask spread instead of dividing.

### Carr-Madan

`c(k)` tends to 1 as `k → −∞` and is not integrable. The damped call `e^{αk}c(k)` is, for `α > 0` such that
`E[S_T^{α+1}] < ∞`, and its Fourier transform follows from φ by exchanging the expectation and the k-integral
(Fubini):

$$\psi(v) = \int e^{ivk} e^{\alpha k} c(k)\,dk = \frac{\varphi(v - (\alpha + 1)i)}{\alpha^2 + \alpha - v^2 + i(2\alpha + 1)v}$$

$$c(k) = \frac{e^{-\alpha k}}{\pi}\int_0^\infty \mathrm{Re}\big[e^{-ivk}\psi(v)\big]\,dv$$

(the integral over the real line folds onto `[0, ∞)` because `ψ(−v) = conj ψ(v)`). With `v_j = jη`, `k_m = −b + mλ`,
`b = Nλ/2` and the constraint `λη = 2π/N`:

$$c(k_m) \approx \frac{e^{-\alpha k_m}}{\pi}\,\mathrm{Re}\sum_{j=0}^{N-1} e^{-i\frac{2\pi}{N}jm}\,\big[e^{ibv_j}\psi(v_j)\,w_j\big]$$

which is a discrete Fourier transform: one FFT of size N gives c on N log-strikes. `w_j` are quadrature weights.

**Choice of weights.** Euler-Maclaurin: the trapezoidal error is a series in the odd derivatives of the integrand
at the end points. The integrand `Re[e^{−ivk}ψ(v)]` is even in v, so all of them vanish at 0 and decay at ∞: the
trapezoidal rule converges exponentially. Equivalently (Poisson summation), the trapezoidal sum is the exact
integral plus aliased copies of the damped call at `k ± 2πn/η`, which are exponentially small. Simpson's rule is
`(4T(η) − T(2η))/3` in terms of trapezoidal sums, so it carries `T(2η)`'s error divided by 3: worse, not better.

**Choice of grid.** `π/η` bounds the log-strike range (aliasing); `λ = 2π/(Nη)` is the strike step, which the
cubic spline must bridge to reach quoted strikes; `Nη` is where the Fourier integral is truncated. Default:
N = 4096, η = 0.25, α = 1.5, trapezoidal weights (the issue asked for Simpson's; they are kept as an option, and the
notebook shows why they are not the default).

**Prices at quoted strikes.** A cubic spline through the FFT grid on `|k| ≤ 2`; puts by parity,
`P = C − DF(F − K)`. Strikes outside the window raise an error instead of being extrapolated.

### Implied vol, vega and the calibration objective

Black (1976) on the forward: `C = DF(F N(d₁) − K N(d₂))`, `d₁ = ln(F/K)/(σ√T) + σ√T/2`; vega `DF·F·φ(d₁)√T`.
Implied vols by Brent's method, NaN outside the no-arbitrage bounds.

The market fits implied vols. A price error converts to a vol error through the vega,
`Δσ = ΔP/vega + O(ΔP²)` (the second-order term is the volga), so

$$\min_\theta \sum_i \left(\frac{P_i^{model}(\theta) - P_i^{market}}{\text{vega}_i}\right)^2$$

is the implied-vol least-squares problem to first order, without inverting Black-Scholes inside the optimiser. The
vegas are computed once, on the market vols. At the optimum the first-order RMSE (0.397) and the true one (0.406)
differ by 0.01 vol point; the test suite checks that the gap is second order. Optimiser:
`scipy.optimize.least_squares`, trust-region reflective with bounds.

### Calibration set

| Filter | Why |
|---|---|
| expiry has a forward | parity needs call/put pairs near the money |
| bid > 0 and ask > 0 | a mid needs two sides |
| 7 days ≤ T ≤ 2 years | very short expiries carry intraday effects; long ones are thin |
| OTM only (puts below F, calls above) | the liquid side; ITM quotes add nothing parity does not already give |
| spread ≤ 25 % of mid | the mid is meaningful |
| \|ln(K/F)\|/(σ_ATM√T) ≤ 2 | moneyness in standard deviations: a K/F band would keep far wings at one week and cut useful strikes at two years |
| vega ≥ 5 % of ATM vega | redundant after the previous filter (φ(2)/φ(0) = 13.5 %), kept for other underlyings |
| no tradeable static arbitrage | bad quotes (see below) |

### Static arbitrage

For one expiry, with consecutive strikes `K₁ < K₂ < K₃` and call prices (puts converted by parity):

* vertical spread: `0 ≤ C(K₁) − C(K₂) ≤ DF·(K₂ − K₁)`;
* butterfly: `w₁C(K₁) + w₃C(K₃) − C(K₂) ≥ 0`, `w₁ = (K₃ − K₂)/(K₃ − K₁)`, `w₃ = 1 − w₁`, i.e. C is convex in K and
  the density `q(K) = ∂²C/∂K² / DF` (Breeden-Litzenberger) is non-negative.

Across expiries, at fixed k, the total variance `w(k, T) = σ²(k, T)·T` must not decrease. With deterministic rates
and a proportional dividend yield, `S_T/F_T` is a martingale in T, so `c(k, T) = E[(S_T/F_T − e^k)⁺]` increases with
T (Jensen's inequality), and so does the total variance that reproduces it.

A violation on mids is *tradeable* if it survives buying at the ask and selling at the bid. The cleaning step takes
tradeable violations from the largest, and among the three strikes involved drops the quote furthest from the
median implied vol of its five neighbours, if that gap exceeds half a vol point. Smaller zigzags come from quotes
updated at different times and are left in place.

### Monte Carlo: Andersen's QE scheme

The Euler scheme on v goes negative when Feller fails, and the fixes (truncation, reflection) are biased. Andersen
(2008) samples `v_{t+Δ}` from a distribution matching the conditional mean m and variance s² of the exact
non-central χ² transition:

$$m = \theta + (v_t - \theta)e^{-\kappa\Delta}, \qquad
s^2 = \frac{v_t\xi^2 e^{-\kappa\Delta}}{\kappa}(1 - e^{-\kappa\Delta}) + \frac{\theta\xi^2}{2\kappa}(1 - e^{-\kappa\Delta})^2, \qquad \psi = s^2/m^2$$

* `ψ ≤ 1.5` (v large): `v_{t+Δ} = a(b + Z)²` with `b² = 2/ψ − 1 + √(2/ψ)√(2/ψ − 1)`, `a = m/(1 + b²)`;
* `ψ > 1.5` (v near 0): a mass `p = (ψ − 1)/(ψ + 1)` at zero and an exponential tail,
  `v_{t+Δ} = ln((1 − p)/(1 − U))/β` if `U > p`, with `β = (1 − p)/m`.

The log-price follows Andersen's central discretisation, which integrates `∫√v dW₂` out of the variance equation:

$$X_{t+\Delta} = X_t + K_0 + K_1 v_t + K_2 v_{t+\Delta} + \sqrt{K_3(v_t + v_{t+\Delta})}\,Z$$

with `K₀ = −ρκθΔ/ξ`, `K₁ = Δ(κρ/ξ − 1/2)/2 − ρ/ξ`, `K₂ = Δ(κρ/ξ − 1/2)/2 + ρ/ξ`, `K₃ = Δ(1 − ρ²)/2`.
Andersen's optional martingale correction of `K₀` is not applied, so `E[S_T/F] = 1` holds only up to the
discretisation error: the bias table of the notebook (9 index points at 2 steps, within one standard error from
25 steps) measures it. Bates' jumps
are added step by step as `N·μ_J + √N σ_J Z_J`, `N ~ Poisson(λΔ)`, with the drift `−λ(e^{μ_J + σ_J²/2} − 1)Δ`.

**Antithetic variates.** Each draw is used twice, as Z and −Z (U and 1 − U for the uniforms). The estimator is the
mean of the pair averages, and its standard error is computed on the pair averages, which are independent; the
paths within a pair are not. The variance falls by a factor `1/(1 + corr)` where corr is the correlation of the
payoffs within a pair: large for payoffs close to linear in Z, small for OTM options.

### Greeks

Spot greeks by central differences through the FFT, with F proportional to S and DF and the model parameters
fixed. Holding v fixed while S moves means the smile moves with the spot (sticky moneyness); a Black-Scholes delta
at each strike's own implied vol assumes the vol at a fixed strike does not move (sticky strike). The difference is
`vega·∂σ_K/∂S`, positive with a negative skew.

---

## C. Code organisation

```
common/
├── market_data.py      Yahoo option chain -> one tidy DataFrame (expiry, T, type, strike, bid, ask, mid, root)
├── montecarlo.py       Heston/Bates QE simulation of ln(S/F), Black-Scholes, antithetic estimator
└── plotting.py         shared plotly template
CarrMadan/
├── carr_madan/
│   ├── snapshot.py     save a live chain / load a frozen one (parquet + json)
│   ├── black_scholes.py  Black on the forward: price, vega, implied vol
│   ├── parity.py       option class per expiry, DF/F/r/q from put-call parity with provenance
│   ├── models.py       BlackScholes, Heston, Bates: characteristic functions of ln(S/F), bounds
│   ├── fft.py          Carr-Madan grid, direct quadrature, prices at quoted strikes
│   ├── filters.py      calibration set and filter funnel
│   ├── arbitrage.py    vertical/butterfly/calendar checks, bad-quote removal, model density
│   ├── calibration.py  vega-weighted least squares, per-expiry Black-Scholes, true IV RMSE
│   └── plots.py        notebook figures
├── data/               spx_20261202.parquet + .json (frozen snapshot)
├── tests/              see TESTS.md
├── notebook.ipynb
└── doc.md
```

The pipeline is a chain of DataFrames:

```
snapshot.load ─► parity.main_root ─► parity.implied_forwards ─► filters.calibration_set ─► calibration.calibrate
   (quotes)         (one class)        (expiry, DF, F, r, q)      (quotes + F, DF, k, iv, vega)   (Fit: model, RMSE, quotes)
```

Models are frozen dataclasses with a `cf(u, T)` method and class-level `bounds`; anything with that interface can be
priced by `fft` and calibrated by `calibration` (a Variance Gamma or CGMY model would be one class). The Monte Carlo
engine takes the model parameters by name (`heston_qe(**vars(model), ...)`) and knows nothing about the pricer.

---

## Limitations and extensions

| Limitation | Effect | Extension |
|---|---|---|
| One Yahoo snapshot, delayed and non-synchronous quotes | small apparent arbitrages, some bad quotes | a vendor feed with synchronous bid/ask; several dates to study parameter stability |
| American options on single stocks (`LIVE_TICKER`) | Carr-Madan ignores the early-exercise premium; parity becomes an inequality | keep OTM options (done), or de-Americanise quotes with a binomial tree |
| One rate and one dividend yield per expiry | fine for Europeans | a rate curve and a discrete dividend schedule for path-dependent products |
| T to 16:00 New York for every class | SPX monthlies settle on the opening print, 6.5 hours earlier | per-class settlement times |
| Heston cannot fit short and long smiles together | 0.4–1 vol point errors under three months | time-dependent parameters, double Heston, rough volatility |
| Bates jumps not identified | λ on its bound | a prior on λ, SVJJ (jumps in variance), deep OTM short-dated data |
| FFT on a uniform log-strike grid + spline | spline error at short maturities | fractional FFT, or the COS method (faster convergence) |
| Monte Carlo used only as a check | — | path-dependent payoffs (barriers, Asians, cliquets) under the calibrated models; control variates |
| No parametric surface | — | SSVI as an arbitrage-free interpolation benchmark |
