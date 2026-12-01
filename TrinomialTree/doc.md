# Hull-White trinomial tree on the EIOPA curve

Pricing of interest-rate products with embedded options in a one-factor Hull-White trinomial tree: callable and
putable bonds, a capped and floored FRN, European and Bermudan swaptions. The tree is fitted exactly to the EIOPA
risk-free curve, calibrated to swaptions, and validated against the model's closed forms. OAS, effective
durations and key-rate durations are computed on top.

This is a proof of concept. The data has gaps: there are no free swaption quotes and no EIOPA bond prices. Each
approximation below is stated where it is made, and collected in [Limitations](#limitations-and-extensions).

Contents: [A. Results](#a-results) · [B. Technical background](#b-technical-background) ·
[C. Code organisation](#c-code-organisation) · [Limitations](#limitations-and-extensions)

---

## A. Results

Market data: EIOPA RFR EUR, no VA, 31/10/2026 (pricing curve), and ECB AAA par yields, 30/10/2026.
Model: Hull-White calibrated to the co-terminal swaptions of the Bermudan, **a = 1.13 %, σ = 0.74 %**.
Every figure is reproduced by `notebook.ipynb`. The interactive charts live in the notebook; the PNGs below
(`figures/<name>.png`, one per key of the notebook's `figs` dict) are exported separately.

### Key numbers

| Check | Result |
|---|---|
| Tree fit to the curve (30y, monthly steps) | max \|P_tree(0,t) − P(0,t)\| = 2e-16 |
| Bootstrap on ECB par quotes | 17 par bonds repriced at 100 within 1e-14 |
| Bootstrap on simulated EIOPA prices: dense / sparse / 2 cents noise | max zero-rate gap 0.00 / 0.94 / 1.64 bp |
| Tree vs closed form at 192 steps a year: ZC option / cap / swaption | 1.4 / 0.4 / 1.3 bp of price |
| Calibration RMSE, co-terminal (5 swaptions) / grid (100) | 1.5 / 3.1 bp of normal vol |
| Bermudan payer 5y into 5y ATM, co-terminal calibration | 2.80 per 100, of which 0.32 is the switch option over the best European |
| Bermudan with the grid calibration instead | 2.95 (+5 %), with the same model and data |

### 1. Curves: two sources, two stories

![curves](figures/curves.png)

The swap-based EIOPA curve is about 25 bp above AAA governments at the short end. The gap closes around 10y.
Beyond 20y the EIOPA curve is no longer market data: Smith-Wilson pulls it towards the 3.30 % UFR, 30 bp
below the AAA curve at 20-30y. Any cash flow beyond 20y priced on EIOPA inherits a regulatory extrapolation.

![bootstrap](figures/bootstrap.png)

With one bond a year the bootstrap is exact. With 12 bonds, log-linear interpolation causes up to 0.9 bp of
error between pillars. With 2 cents of price noise the curve goes through the noise (1.6 bp at the short end),
which is why a smoothing fit is preferred on real data.

### 2. Calibration: the choice of instruments matters

![calibration map](figures/calibration_map.png)

On the five co-terminal swaptions, the calibration error has a long valley in (a, σ). The volatility level is
well identified, but the mean reversion is not. Fitting the 100-swaption grid instead gives a = 3.2 % and
σ = 0.85 %. That fit is better on average but misprices the Bermudan's own hedges by up to 5 bp of vol:

![residuals](figures/residuals.png)

### 3. The tree converges to the closed forms

![convergence](figures/convergence.png)
![error and cost](figures/error_cost.png)

The error falls like Δt on average. It is not monotone, because the strike position between the nodes changes
with the step. The cost grows like 1/Δt², since the number of steps and the width both scale with 1/Δt.
At 48 steps a year, the step used for pricing, the error is a few bp of price and the 10y tree builds in under 20 ms
(timings below are from the committed notebook run and depend on the machine).

| Steps / year | ZC call 5y on 10y | Cap 10y 3 % | Payer 5y×5y | Bermudan 5y×5y | Nodes | Build (ms) |
|---|---|---|---|---|---|---|
| 12 | 2.2437 | 6.2690 | 2.4856 | 2.8012 | 14,641 | 1.7 |
| 48 | 2.2402 | 6.2728 | 2.4818 | 2.7997 | 231,361 | 17 |
| 192 | 2.2395 | 6.2711 | 2.4810 | 2.7996 | 3,690,241 | 208 |
| Closed form | 2.2392 | 6.2714 | 2.4807 | n/a | | |

### 4. The Bermudan is a correlation product

![bermudan vs a](figures/bermudan_a.png)

For each a, σ is refitted to the co-terminals. The best European barely moves (2.45 to 2.48), but the Bermudan
goes from 2.79 at a = 0.5 % to 2.96 at a = 12 %. Mean reversion decorrelates the swap rates seen at the successive
exercise dates, which makes the right to choose between them more valuable. Calibrating only to Europeans leaves
this exposure to the modeller's choice of a.

### 5. OAS on arbitrary market prices

Market prices are set by hand (see the notebook). The Z-spread is the spread of the option-free twin at the same
price (for the FRN, the uncapped FRN).

| Product | Market | Model (OAS = 0) | Z-spread (bp) | OAS (bp) | Option cost (bp) |
|---|---|---|---|---|---|
| Straight 3 % 10y | 96.00 | 97.14 | 13.4 | 13.4 | 0.0 |
| Callable 3 % 10y, at par years 3-9 | 93.25 | 94.63 | 46.7 | 22.1 | +24.6 |
| Putable 3 % 10y, at par years 3-9 | 100.50 | 101.76 | −38.8 | 23.8 | −62.5 |
| FRN E3M + 50 bp, floor 2 %, cap 4.5 % | 100.75 | 102.40 | 40.6 | 19.3 | +21.4 |

The straight bond acts as a control: OAS = Z-spread, and the tree OAS matches the curve Z-spread to 1e-11 bp. The
callable investor is short an option, so part of the Z-spread is option premium and not credit or liquidity.
The putable investor is long one. The FRN holder is long the floor and short the cap, which is worth more, so
the collar costs the holder 21 bp.

### 6. Risk

| Product | Eff. duration | Eff. convexity | Duration @ constant OAS |
|---|---|---|---|
| Straight | 8.76 | 83 | 8.75 |
| Callable | 6.47 | −103 | 6.78 |
| Putable | 5.44 | 193 | 5.06 |
| Capped/floored FRN | 3.41 | −63 | 3.35 |

![callable](figures/callable.png)

The callable is negatively convex: when rates fall, the issuer calls and the price stops rising. This is the
position of an insurer facing lapses in a savings contract, which is also short a rate option.

![key rates](figures/krd.png)

Key-rate durations (at constant OAS) add up to the effective duration. The call moves part of the risk from the 10y point to the
2y and 5y points. A plain FRN has almost no rate risk (duration 0.20). The cap alone takes it to 2.48 and the
floor alone to 1.13: both options make the coupon behave partly like a fixed coupon, which creates the 10y exposure.

Convexity by finite differences is fragile. The callable gives −228 with 12 steps a year and a 5 bp bump, against
−100 once converged. The bump must be large compared with the tree's price noise, or the step must be finer.

| Steps/year \ bump | 5 bp | 10 bp | 25 bp | 50 bp |
|---|---|---|---|---|
| 12 | −227.5 | −210.2 | −120.2 | −106.3 |
| 48 | −125.5 | −116.2 | −102.6 | −100.5 |
| 192 | −85.0 | −99.8 | −100.3 | −100.2 |

Vega (σ + 10 bp): +0.45 on the call, +0.47 on the put, +0.38 on the Bermudan. With σ fixed, a higher a lowers every
option value, since it means less volatility on long rates.

---

## B. Technical background

### The model

$$dr(t) = \big(\theta(t) - a\,r(t)\big)\,dt + \sigma\,dW(t)$$

* `a` is the mean reversion speed. Shocks to the short rate fade at rate `a`, so long rates move less than short
  rates. `a` also sets the correlation between rates of different maturities.
* `σ` is the normal (absolute) volatility of the short rate. Rates are Gaussian and can be negative.
* `θ(t)` is not a parameter. It is chosen so that the model reprices today's curve exactly. This is what makes
  Hull-White an arbitrage-free extension of Vasicek.

Zero-coupon bonds are exponential-affine in r: `P(t,T) = A(t,T) e^{−B(t,T) r(t)}` with `B = (1 − e^{−a(T−t)})/a`.
This gives closed forms for options on zero-coupon bonds and, through them, for caps and swaptions.

### Building the tree (Hull & White, 1994)

**Step 1: the shape.** Write `r = α(t) + R*`, where `R*` is the centred Ornstein-Uhlenbeck process
`dR* = −a R* dt + σ dW`, `R*(0) = 0`. Over a step Δt, its exact conditional moments are

* mean `R* M` with `M = e^{−aΔt} − 1`,
* variance `V = σ²(1 − e^{−2aΔt})/(2a)`.

Nodes sit at `j ΔR` with `ΔR = √(3V)`. This spacing keeps the probabilities positive and gives the
best convergence. From node j the process goes to `j+1, j, j−1` with probabilities chosen to match the mean and
the variance:

$$p_u = \tfrac16 + \tfrac{(jM)^2 + jM}{2},\quad p_m = \tfrac23 - (jM)^2,\quad p_d = \tfrac16 + \tfrac{(jM)^2 - jM}{2}$$

For large |j|, `p_m` turns negative. Beyond `j_max = ⌊0.184/(aΔt)⌋ + 1` the branching bends inwards, to
`(j, j−1, j−2)` at the top and `(j+2, j+1, j)` at the bottom, with its own probabilities. The tree therefore stops
widening: the number of nodes grows linearly with the number of steps, not quadratically. The test
`test_branching_matches_the_ou_moments` checks the moments on every node, edges included.

**Step 2: fitting the curve.** Each slice is shifted by `α_i`. Let `Q_{i,j}` be the Arrow-Debreu price of node (i, j),
the value today of 1 paid if and only if the process is at that node. Then `P(0, t_{i+1}) = Σ_j Q_{i,j} e^{−(α_i + jΔR)Δt}`,
which can be solved explicitly:

$$\alpha_i = \frac{\ln \sum_j Q_{i,j}\, e^{-j\Delta R\,\Delta t} - \ln P(0, t_{i+1})}{\Delta t}$$

`Q` is then pushed forward one step, giving the next slice. No root search is needed, and the curve is matched to
machine precision whatever the step. The only remaining error is the discretisation of the dynamics.

**Pricing** is backward induction: start from the payoff at the last date, take the discounted expectation over
the three children at each step, and apply the exercise rule (`min` with the call price for the issuer, `max` with
the put price or the exercise value for the holder).

**Products on the tree.**
* *Zero-coupon bond at a node*: roll back 1 from its maturity. The results are cached, because caps, FRNs and
  swaptions reuse them.
* *Caplet*: `N (1 − (1 + Kτ) P(t, t+τ))⁺`, valued at the fixing date. A caplet is a put on a zero-coupon bond.
* *Swap at a node*: `1 − Σ c_i P(t, t_i)` for the payer. A *Bermudan* takes the max of continuation and exercise
  on each exercise date.

### Closed forms used to validate

* **Option on a zero-coupon bond**: Black-like formula with
  `σ_P = σ/a (1 − e^{−a(S−T)}) √((1 − e^{−2aT})/(2a))`.
* **Cap / floor**: a sum of zero-coupon puts (caplets) or calls (floorlets).
* **European swaption (Jamshidian)**: a payer swaption is a put on a coupon bond. In a one-factor model every
  `P(T, t_i)` is a decreasing function of the same state variable. Find the state `x*` where the coupon bond is
  worth 1, set strikes `K_i = P(T, t_i)(x*)`, and the swaption becomes a portfolio of zero-coupon puts. The root
  is now bracketed adaptively (the old code used a fixed bracket).

### Calibration

EUR swaptions are quoted in **normal (Bachelier) volatility**. ATM, the Bachelier price is linear in the vol,
`N · A · σ_N √(T/2π)` with A the annuity, so model prices are turned into model vols exactly. The fit minimises

$$\sum_k \big(\sigma_N^{HW}(a, \sigma)_k - \sigma_N^{mkt}{}_k\big)^2$$

with `scipy.optimize.least_squares` and bounds on a and σ.

**Synthetic quotes, and why.** No free source of swaption vols exists. Quotes are generated from a known model,
and 1 bp of Gaussian noise is added to the vols:
* for the tests, from Hull-White itself. The fit must give back a = 3 %, σ = 1 %, which proves the optimiser;
* for the notebook, from an illustrative EUR normal-vol surface (65-95 bp, a hump at 2-3y expiries, lower for long
  tenors). The levels are made up. Hull-White cannot match an arbitrary surface, so the residuals are realistic.

**Choice of instruments.** A Bermudan is hedged with its co-terminal Europeans: here 5x5, 6x4, 7x3, 8x2 and 9x1,
one per exercise date. Calibrating to them is standard practice for pricing the deal. A global fit to a large
grid is what an ALM or economic scenario generator would use. Market practice for a Bermudan usually goes
further: fix a, and fit σ(t) piecewise constant so that each co-terminal is matched exactly (see Extensions).

### OAS, Z-spread, option cost

* **Z-spread**: constant spread `s` added to the continuously compounded zero curve so that the discounted cash
  flows match the price. The option is ignored.
* **OAS**: constant spread added to **every node rate** of the tree (each step discounted by an extra `e^{−sΔt}`)
  so that the tree price matches the price. The option is valued consistently with the spread.
* For a bond without options the two coincide, which is tested.
* **Option cost = Z-spread − OAS**: the part of the spread that pays for the option.
* Conventions (assumptions): exercise decisions are taken on spread-adjusted values. For the FRN the spread
  only affects discounting, while the Euribor index comes from the risk-free tree.

### Risk measures

* **Effective duration and convexity**: shift the zero curve by ±h, **rebuild and refit the tree** (a and σ unchanged),
  then reprice: `D = (P₋ − P₊)/(2Ph)`, `C = (P₋ + P₊ − 2P)/(Ph²)`. Unlike modified duration, this captures the
  change in exercise behaviour. "At constant OAS" keeps the bond's spread fixed while the curve moves.
* **Key-rate durations**: triangular bumps of the zero curve centred on 2, 5, 10, 20 and 30y, each zero at its
  neighbours and flat outside the first and last key. They add up to a parallel shift, so the KRDs add up to the
  effective duration.

### The bootstrap

Bonds are processed by increasing maturity. The unknown is `ln P(0, T)` at the new maturity. Cash flows between
the last known pillar and T are discounted by log-linear interpolation towards the unknown, the same convention
as the curve object, so the price is monotone in the unknown and Brent's method finds the unique root. ECB par
yields are bonds priced at 100 with annual coupons. The 3M and 6M points are single-coupon bonds with pro-rata
accrual. The ECB does not state this coupon convention explicitly in the data, so it is an assumption.

---

## C. Code organisation

```
TrinomialTree/
├── hw_tree/
│   ├── curve.py         ZeroCurve (log-linear), shifts and key-rate bumps, EIOPA and ECB loaders
│   ├── bootstrap.py     Bond, par rate, simulated bond universe, sequential bootstrap
│   ├── tree.py          HullWhiteTree: geometry, Arrow-Debreu fit, rollback (with spread), zero-coupons at nodes
│   ├── products.py      backward induction + bonds with call/put, cap/floor, FRN, ZC option, swaptions
│   ├── closed_form.py   Hull-White ZC option, cap, Jamshidian swaption; Bachelier price and ATM inversion
│   ├── calibration.py   synthetic quotes, least-squares fit of (a, σ), objective map
│   ├── risk.py          OAS / Z-spread solver, effective duration and convexity, key-rate durations
│   └── plots.py         plotly figures (take computed data, no pricing inside)
├── tests/               pytest suite, documented in TESTS.md
├── data/                EIOPA workbook, ECB csv
├── figures/             PNG exports of the notebook figures, used in this file
├── notebook.ipynb       the walkthrough, committed with outputs
├── doc.md               this file
└── TESTS.md             what is tested, why and how
common/plotting.py       plotly template shared by the three projects
```

**Dependencies flow one way**: `curve` ← `bootstrap`, `tree` ← `products`, `closed_form` ← `calibration`;
`risk` takes pricing functions and does not know any product. The notebook is the only place where everything is
wired together.

**Design choices**

* *One tree object, plain functions for products.* The tree holds the state that is expensive to build (geometry,
  α_i, discount factors per node, cached zero-coupons). Products are functions of a tree, because a product does
  not need its own state, and a new payoff is just a new function.
* *Full-width slices.* Each time slice is stored on all `2 j_max + 1` nodes, even before they are reached. The
  rollback is then three vectorised gathers. The Arrow-Debreu fit is three `np.bincount` calls per step, with no
  Python loop over nodes.
* *`spread` on the rollback.* Making the OAS a parameter of the induction, instead of building a shifted tree,
  keeps one code path for model price and OAS.
* *Risk functions take `price(curve)` callables.* Bumping means rebuilding the tree, so the caller decides how to
  build it (step, parameters, spread) and the risk code stays generic.

**Usage**

```python
from hw_tree.curve import load_eiopa
from hw_tree.tree import HullWhiteTree
from hw_tree import products as p

curve = load_eiopa("data/EIOPA_RFR_20261031_Term_Structures.xlsx")
tree = HullWhiteTree(curve, a=0.0113, sigma=0.0074, horizon=10, dt=1 / 48)
p.fixed_rate_bond(tree, coupon=0.03, maturity=10, call_schedule={t: 100.0 for t in range(3, 10)})
p.swaption(tree, expiry=5, swap_end=10, strike=0.034, bermudan=True)
```

```bash
uv sync                                   # environment
uv run pytest                             # tests
uv run jupyter lab TrinomialTree/notebook.ipynb
```

---

## Limitations and extensions

| Limitation | Effect | Extension |
|---|---|---|
| Synthetic swaption quotes | Calibrated levels are illustrative | Plug real normal vols in `calibrate`, unchanged code |
| Constant a and σ | Co-terminals are not matched exactly | σ(t) piecewise constant with a fixed, exact fit per expiry; needs a tree with time-dependent spacing |
| a poorly identified | Bermudan price depends on a modelling choice | Fix a from history or from CMS spread options |
| One factor | All rates perfectly correlated | G2++ (two-factor) for curve-shape products |
| Single curve | Euribor projection = discounting | €STR discounting with a separate Euribor projection curve |
| Gaussian rates | Unbounded rates in the tails | Shifted lognormal or Black-Karasinski (no closed forms) |
| Exercise dates must be on the grid | Δt constrained by the schedule | Non-uniform time steps |
| Exact bootstrap | Noise in prices goes into the curve | Svensson or smoothing splines |
| EIOPA beyond 20y | Regulatory extrapolation, not market | Compare with market swaps; sensitivity to the UFR |
| Path-dependent payoffs | Not possible in a recombining tree | Monte Carlo on the same calibrated Hull-White (savings guarantees, dynamic lapses) |
