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
σ = 0.85 %. That fit is a compromise over the whole surface, and it overprices all five of the Bermudan's hedges,
by up to 5 bp of vol. The co-terminal fit stays within about 2 bp, with residuals of both signs (the noise):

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

Nodes sit at `R* = j ΔR`, j an integer. From node j the process moves to three children `k+1, k, k−1`,
with probabilities `p_u, p_m, p_d`. For an interior node `k = j`, so the moves are `+ΔR, 0, −ΔR`.

**Where the probabilities come from.** The three probabilities are the unknowns of three conditions. The
discrete step must have the same first two moments as the exact Ornstein-Uhlenbeck step:

| Condition | Equation (interior node, moves +1, 0, −1 in units of ΔR) |
|---|---|
| probabilities sum to one | `p_u + p_m + p_d = 1` |
| mean of the move = `E[ΔR*] = jΔR·M` | `ΔR (p_u − p_d) = jΔR·M` |
| second moment = `Var + mean² = V + (jΔR·M)²` | `ΔR² (p_u + p_d) = V + (jΔR·M)²` |

Dividing the last two by ΔR and ΔR², with the choice `ΔR² = 3V`:

    p_u − p_d = jM
    p_u + p_d = 1/3 + j²M²

Adding and subtracting gives the probabilities, and the first condition gives `p_m`:

$$p_u = \tfrac16 + \tfrac{j^2M^2 + jM}{2},\quad p_m = \tfrac23 - j^2M^2,\quad p_d = \tfrac16 + \tfrac{j^2M^2 - jM}{2}$$

Hull and White recommend `ΔR = √(3V)` because it minimises the discretisation error. It also makes
`V/ΔR² = 1/3`, which gives the round constants 1/6 and 2/3. At j = 0 the probabilities are 1/6, 2/3, 1/6: the
moves are centred, and their variance `ΔR²/3 = V` is exact.

**Edge nodes.** Mean reversion makes `jM` grow with |j|. For `|jM| > √(2/3) ≈ 0.816`, `p_m` turns negative:
the drift back to the centre is too strong to be reached with symmetric moves. The fix is to bend the branching
inwards. At the top node the children are `j, j−1, j−2` (moves 0, −1, −2). The same three conditions, with
these moves, become

    p_u + p_m + p_d = 1
    −p_m − 2 p_d = jM
    p_m + 4 p_d = 1/3 + j²M²

which solve to

$$p_u = \tfrac76 + \tfrac{j^2M^2 + 3jM}{2},\quad p_m = -\tfrac13 - j^2M^2 - 2jM,\quad p_d = \tfrac16 + \tfrac{j^2M^2 + jM}{2}$$

The bottom node is symmetric: children `j+2, j+1, j`, with `jM → −jM`. Only `p_m` can turn negative, here and at
interior nodes. At an edge node it is positive for `0.184 < |jM| < 1.816`, where 0.184 = 1 − √(2/3). At an interior
node it is positive for `|jM| < 0.816`. Any `j_max` with `0.184 < j_max|M| < 0.816` therefore works. Hull and White
take the smallest one, `j_max = ⌊0.184/|M|⌋ + 1`, where `|M| = 1 − e^{−aΔt} ≈ aΔt`.

The tree therefore stops widening at `2 j_max + 1` nodes: for a given step, the number of nodes grows linearly
with the number of steps, not quadratically. The test `test_branching_matches_the_ou_moments` checks the three
conditions on every node, edges included.

**Step 2: fitting the curve.** The tree of step 1 has a zero mean. It does not know today's curve. Each time slice
i is therefore shifted by a constant `α_i`, so that the node rate becomes

$$R_{i,j} = \alpha_i + j\,\Delta R$$

This is the continuously compounded rate applied over `[t_i, t_{i+1}]` at node (i, j). The shifts are chosen
one date at a time, so that the tree reprices `P(0, t_{i+1})` for every i.

*Arrow-Debreu prices.* `Q_{i,j}` is the value today of a security that pays 1 at date `t_i` if the tree is at node
(i, j), and 0 otherwise. Two properties make it useful:
* `Σ_j Q_{i,j} = P(0, t_i)`. Holding every Arrow-Debreu security of date i pays 1 at `t_i` for sure: that is a
  zero-coupon bond.
* Any payoff `X_j` at date i is worth `Σ_j Q_{i,j} X_j` today. `Q` is the pricing kernel of the tree, combining the
  probabilities and the discounting.

*Repricing `P(0, t_{i+1})`.* That is your reading: **the zero-coupon of maturity `t_{i+1}` is the sum over j of `Q_{i,j}`
times the one-period discount factor at node (i, j).** Seen from node (i, j), the bond pays 1 one step later. The rate over
that step is known at the node (`R_{i,j}`), so the bond is worth `e^{−R_{i,j}Δt}` there, whatever happens after.
Paying `e^{−R_{i,j}Δt}` at date i in state j is worth `Q_{i,j} e^{−R_{i,j}Δt}` today, so

$$P(0, t_{i+1}) = \sum_j Q_{i,j}\, e^{-(\alpha_i + j\Delta R)\Delta t} = e^{-\alpha_i \Delta t}\sum_j Q_{i,j}\, e^{-j\Delta R\,\Delta t}$$

At date i, every `Q_{i,j}` is already known (see below), and `α_i` is the only unknown. It factors out of the sum, so
the equation solves in closed form, with no root search:

$$\alpha_i = \frac{\ln \sum_j Q_{i,j}\, e^{-j\Delta R\,\Delta t} - \ln P(0, t_{i+1})}{\Delta t}$$

*Pushing Q forward.* Once `α_i` is known, the Arrow-Debreu prices of the next date follow. To be at node (i+1, k)
the tree must come from a parent j that branches to k. That path is worth `Q_{i,j}`, discounted over one step, times
the branching probability:

$$Q_{i+1,k} = \sum_{j \to k} Q_{i,j}\; p_{j \to k}\; e^{-(\alpha_i + j\Delta R)\Delta t}$$

This gives `α_{i+1}`, and so on. The procedure is a **forward induction**, the mirror image of the backward induction
used for pricing.

*The first two steps.*
* i = 0: `Q_{0,0} = 1` (today, single node). The formula gives `α_0 = −ln P(0, Δt)/Δt`. The first node rate is the
  continuously compounded rate of the first period.
* i = 1: `Q_{1,1} = p_u e^{−α_0Δt}`, `Q_{1,0} = p_m e^{−α_0Δt}`, `Q_{1,−1} = p_d e^{−α_0Δt}`. Their sum is
  `P(0, Δt)`, as expected. `α_1` then makes `Σ_j Q_{1,j} e^{−(α_1 + jΔR)Δt}` equal to `P(0, 2Δt)`.

In the code this is `HullWhiteTree._fit_to_curve`: one `α_i` per step, and the forward push done with three
`np.bincount` calls (one per branch), which add up the contributions of parents arriving on the same child.

**Why it is exact, and what `α_i` means.** The curve is matched by construction at every `t_i`, so the fit error is
machine precision (2e-16 in the notebook) whatever the step. The only remaining error is the discretisation of the
dynamics, i.e. the option prices.

`R*` has zero mean under the tree's (risk-neutral) probabilities, so `α_i` is the risk-neutral expected short rate
at `t_i`. In the continuous model this expectation is `f(0, t) + σ²/(2a²)(1 − e^{−at})²`: the forward rate plus a
convexity term. This is the tree counterpart of the `θ(t)` that makes the continuous model fit the curve. As a check,
with daily steps on the EIOPA curve (a = 3 %, σ = 1 %, 20 years), the fitted `α_i` match this formula to within
1e-7 bp, against up to 113 bp for the forward rate alone.

`Q_{i,j}/P(0, t_i)` is also a probability distribution: the distribution of the short rate at `t_i` under the
`t_i`-forward measure. The notebook's quantile fan chart is built from it.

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
* **European swaption (Jamshidian)**: derived below.

**Zero-coupon bonds are explicit functions of the short rate.** Hull-White is affine: at date `T`, every
zero-coupon bond maturing at `t` is

$$P(T, t) = \hat A(T, t)\, e^{-B(T, t)\, r(T)}, \qquad B(T, t) = \frac{1 - e^{-a(t - T)}}{a} > 0$$

$$\ln \hat A(T, t) = \ln\frac{P(0, t)}{P(0, T)} + B(T, t)\, f(0, T) - \frac{\sigma^2}{4a}\left(1 - e^{-2aT}\right) B(T, t)^2$$

The `Â` term fits today's curve. What matters for the rest is that all the bonds depend on **one** random variable,
`r(T)`, and are all strictly decreasing in it.

**Option on a zero-coupon bond.** Take the `T`-forward measure (numeraire `P(t, T)`). Under it, `P(T, t)` has
expectation equal to the forward price `P(0, t)/P(0, T)`. Since `ln P(T, t)` is affine in the Gaussian `r(T)`,
`P(T, t)` is lognormal, with log-variance `σ_P² = B(T, t)² · Var(r(T))`:

$$\sigma_P = \frac{\sigma}{a}\left(1 - e^{-a(t - T)}\right)\sqrt{\frac{1 - e^{-2aT}}{2a}}$$

The price is then the Black formula on the forward bond price. For a put with strike `K` expiring at `T`:

$$\text{ZBP}(T, t, K) = K\, P(0, T)\, \Phi(\sigma_P - h) - P(0, t)\, \Phi(-h), \qquad h = \frac{1}{\sigma_P}\ln\frac{P(0, t)}{K\, P(0, T)} + \frac{\sigma_P}{2}$$

(`closed_form.zero_coupon_option`; the call follows by put-call parity).

**The payer swaption is a put on a coupon bond.** The swap pays the fixed rate `K` at `t_1, ..., t_n` with year
fractions `δ_i`. At expiry, the floating leg is worth `1 − P(T, t_n)`, so the payoff is

$$A(T)\,(S(T) - K)^+ = \Big(1 - P(T, t_n) - K\sum_i \delta_i P(T, t_i)\Big)^+ = \Big(1 - \sum_i c_i\, P(T, t_i)\Big)^+$$

with `c_i = K δ_i` for `i < n` and `c_n = 1 + K δ_n`. `Σ c_i P(T, t_i)` is the price at `T` of a bond paying coupon `K`,
so the payer swaption is a put with strike 1 on that bond. A put on a *sum* of bonds has no closed form in general.

**Jamshidian's trick: split the put into a sum of puts.** Write `P_i(r) = Â(T, t_i) e^{−B(T, t_i) r}`.
1. The coupon bond `Σ c_i P_i(r)` is strictly decreasing in `r` (all `c_i > 0`, all `B_i > 0`). It goes from `+∞`
   to 0, so there is a unique `r*` with `Σ c_i P_i(r*) = 1`. It is found numerically (Brent).
2. Set the strikes `K_i = P_i(r*)`. By construction, `Σ c_i K_i = 1`.
3. Then, for every value of `r(T)`:

$$\Big(1 - \sum_i c_i P_i(r)\Big)^+ = \Big(\sum_i c_i\,(K_i - P_i(r))\Big)^+ = \sum_i c_i\,\big(K_i - P_i(r)\big)^+$$

The last equality is the key step. Since every `P_i` is decreasing in the *same* `r`, all the terms `K_i − P_i(r)`
have the sign of `r − r*`. If `r > r*`, they are all positive, and the positive part of their sum is their sum. If
`r ≤ r*`, they are all negative or zero, and both sides are 0. The positive part can therefore enter the sum. With two
factors, the bonds would not move together and this would fail.

**Price.** Taking expectations, the swaption is a portfolio of zero-coupon puts with the same expiry:

$$\text{Payer}(0) = N \sum_{i=1}^{n} c_i\, \text{ZBP}(T, t_i, K_i)$$

A receiver is the same sum of calls. In `closed_form.swaption`, the state is shifted by `f(0, T)`
(`x = r(T) − f(0, T)`), which removes the `B f(0, T)` term from `Â` and changes neither the `K_i` nor the price. The
bracket for the root is widened until the function changes sign (the old code used a fixed bracket, which could
miss the root for extreme strikes).

### Swaption pricing and normal vols

**Conventions.** A swaption `T x n` (expiry x tenor) gives the right, at date `T`, to enter a swap of length `n`
that starts at `T` and ends at `T + n`. A 2x1 can be exercised in 2 years into a 1-year swap, so the contract runs
until year 3. A *payer* swaption enters the swap paying the fixed rate `K`. The swaps here pay the fixed leg
annually, with payment dates `t_k = T + 1, ..., T + n`.

**Annuity and forward swap rate.** On today's curve,

$$A(0) = \sum_{k=1}^{n} \delta_k\, P(0, t_k), \qquad S(0) = \frac{P(0, T) - P(0, T+n)}{A(0)}$$

where `A` (the PV01 of the fixed leg, δ_k = 1) is the value of receiving 1 a year on the payment dates, and `S` is the
fixed rate that makes the forward swap worth zero. The numerator is the value of the floating leg: paying the
floating rate from `T` to `T + n` is worth `P(0, T) − P(0, T + n)` (receive 1 at `T`, invest it at the floating rate,
give back 1 at `T + n`). For a swap that starts today (`T = 0`, `P(0, 0) = 1`), this reduces to the familiar
`S = (1 − P(0, t_n)) / Σ δ_k P(0, t_k)`. At expiry, the payer swap is worth `A(T)(S(T) − K)`, so the
swaption pays `A(T)(S(T) − K)⁺`.

**Change of numeraire: from Q to the annuity measure Q^A.** Under the risk-neutral measure Q, with the bank account
`B(t) = exp(∫₀ᵗ r(s) ds)` as numeraire (`B(0) = 1`), the price of the payer swaption (notional 1) is

$$V(0) = B(0)\, \mathbb{E}^Q\!\left[\frac{A(T)\,(S(T) - K)^+}{B(T)}\right]$$

The payoff mixes the annuity and the discount factor `1/B(T)`, both random, so it is awkward to compute directly. The
annuity is a portfolio of zero-coupon bonds, so it is a traded asset with a positive price, and `A(t)/B(t)` is a
Q-martingale. Its normalised value

$$Z(T) = \frac{dQ^A}{dQ} = \frac{A(T)}{A(0)}\,\frac{B(0)}{B(T)}$$

is positive with `E^Q[Z(T)] = A(0)/A(0) = 1`, so it is a valid Radon-Nikodym density. It defines the *annuity measure*
`Q^A`, under which, for any payoff X known at T,

$$\mathbb{E}^Q[X\, Z(T)] = \mathbb{E}^{Q^A}[X]$$

Take `X = (S(T) − K)⁺`, and divide and multiply by `A(0)` in the Q price:

$$V(0) = A(0)\, \mathbb{E}^Q\!\left[\frac{A(T)}{A(0)}\frac{B(0)}{B(T)}\,(S(T) - K)^+\right]
       = A(0)\, \mathbb{E}^Q\!\left[Z(T)\,(S(T) - K)^+\right]
       = A(0)\, \mathbb{E}^{Q^A}\!\left[(S(T) - K)^+\right]$$

The random discounting has disappeared into the measure. What is left is the expectation of a call payoff on `S(T)`.

**Why S is a martingale under Q^A.** For any traded asset V, Bayes' rule for a change of measure gives

$$\mathbb{E}^{Q^A}\!\left[\frac{V(T)}{A(T)} \,\middle|\, \mathcal{F}_t\right]
  = \frac{\mathbb{E}^Q\!\left[Z(T)\, V(T)/A(T) \mid \mathcal{F}_t\right]}{Z(t)}
  = \frac{B(t)}{A(t)}\,\mathbb{E}^Q\!\left[\frac{V(T)}{B(T)} \,\middle|\, \mathcal{F}_t\right]
  = \frac{V(t)}{A(t)}$$

where `Z(t) = A(t)B(0)/(A(0)B(t))`, and the last step holds because `V/B` is a Q-martingale. So any traded price
divided by the annuity is a Q^A-martingale. The swap rate `S(t) = (P(t, T) − P(t, T + n))/A(t)` is exactly that: a
traded asset (long the zero-coupon bond maturing at `T`, short the one maturing at `T + n`) divided by `A`. Hence
`E^{Q^A}[S(T)] = S(0)`: the forward swap rate is the expected swap rate at expiry under Q^A.

**Bachelier (market) formula.** The market then assumes that `S` is Gaussian under Q^A
with normal vol `σ_N`: `S(T) = S(0) + σ_N √T ε`, `ε ~ N(0, 1)`. Write `v = σ_N√T` and `f` for the density of `S(T)`,
`N(S(0), v²)`:

$$f(x) = \frac{1}{v}\,\varphi\!\left(\frac{x - S(0)}{v}\right), \qquad \varphi(u) = \frac{e^{-u^2/2}}{\sqrt{2\pi}}$$

*1. Remove the positive part through the bounds.* The payoff is zero below `K`, so the indicator `1{x > K}` becomes
the lower bound of the integral:

$$\mathbb{E}^{Q^A}[(S(T) - K)^+] = \int_{-\infty}^{+\infty} (x - K)^+ f(x)\,dx = \int_K^{+\infty} (x - K)\, f(x)\,dx$$

*2. Split into two integrals.* Write `x − K = (x − S(0)) + (S(0) − K)`:

$$\int_K^{+\infty} (x - K)\, f(x)\,dx = \underbrace{\int_K^{+\infty} (x - S(0))\, f(x)\,dx}_{I_1}
  + (S(0) - K) \underbrace{\int_K^{+\infty} f(x)\,dx}_{I_2}$$

*3. The first integral has a primitive.* Since `f'(x) = −(x − S(0))/v² · f(x)`, a primitive of `(x − S(0)) f(x)` is
`−v² f(x)`:

$$I_1 = \Big[-v^2 f(x)\Big]_K^{+\infty} = v^2 f(K) = v\,\varphi\!\left(\frac{K - S(0)}{v}\right) = v\,\varphi(d)$$

with `d = (S(0) − K)/v`, and `φ(−d) = φ(d)` by symmetry.

*4. The second integral is a probability.* The constant `S(0) − K` is already outside, and what remains is the
probability of exercise:

$$I_2 = Q^A(S(T) > K) = Q^A\!\left(\varepsilon > \frac{K - S(0)}{v}\right) = 1 - \Phi\!\left(\frac{K - S(0)}{v}\right) = \Phi\!\left(\frac{S(0) - K}{v}\right) = \Phi(d)$$

The symmetry `1 − Φ(c) = Φ(−c)` holds for the *standard* normal `ε`, not for `S(T)` itself, which is centred on
`S(0)`. So the event `S(T) > K` is first standardised, then the symmetry is applied to `c = (K − S(0))/v`.

Adding the two:

$$\mathbb{E}^{Q^A}[(S(T) - K)^+] = (S(0) - K)\,\Phi(d) + \sigma_N\sqrt{T}\,\varphi(d)$$

The first term is the intrinsic value weighted by the probability of exercise, and the second is the time value. At
the money, only the second term is left. Multiplying by `N·A(0)` gives the price: with normal vol `σ_N`: `S(T) = S(0) + σ_N √T Z`. Then

$$\text{Payer} = N\,A(0)\Big[(S(0) - K)\,\Phi(d) + \sigma_N\sqrt{T}\,\varphi(d)\Big], \qquad d = \frac{S(0) - K}{\sigma_N \sqrt{T}}$$

(`Φ`, `φ`: standard normal cdf and density). For a receiver, swap `S(0) − K` for `K − S(0)`. This is
`closed_form.bachelier_swaption`, used to turn the synthetic vols into prices. The Gaussian assumption on `S` is the market's quoting
convention, not a consequence of Hull-White: in Hull-White the short rate is Gaussian, but `S(T)` is a ratio of
exponentials of `r(T)`, so it is only close to Gaussian under Q^A. The model prices its swaptions exactly with
Jamshidian (`closed_form.swaption`), and the Bachelier formula is only used to convert prices into vols and back.

**Extracting the normal vol.** At the money (`K = S(0)`, so `d = 0` and `φ(0) = 1/√(2π)`) the formula is linear in
the vol:

$$\text{Payer}_{ATM} = N\,A(0)\,\sigma_N\sqrt{T/2\pi} \quad\Longrightarrow\quad \sigma_N = \frac{\text{Payer}_{ATM}}{N\,A(0)\sqrt{T/2\pi}}$$

No root search is needed (`closed_form.atm_normal_vol`). The Hull-White price of each swaption (Jamshidian) is
turned into a model normal vol this way, then compared with the quoted vol. Away from the money a one-dimensional
root search on `σ_N` would be needed. All the quotes in this study are at the money.

**Why normal vols rather than Black vols.**
* *Black* assumes a lognormal swap rate, `dS = σ_B S dW`. `S` then stays positive, and the formula takes `ln(S/K)`,
  which is undefined for a negative forward or strike. EUR rates were negative from 2015 to 2022, and since then
  the market has quoted EUR swaptions in normal vol (bp per year). A shifted Black (lognormal on `S + shift`) is the
  other common workaround.
* *Consistency with the model.* Hull-White rates are Gaussian, so swap rates are close to Gaussian too. The implied
  normal vols of Hull-White are therefore almost flat across strikes, while its implied Black vols would show a
  strong skew created by the change of unit. Calibrating in normal vol compares like with like.
* *Units.* A normal vol is in bp of rate per √year. 80 bp means a 1-standard-deviation move of the swap rate of
  about 80 bp over one year, which is directly readable against the 3-3.5 % level of EUR rates.

### Calibration

The fit minimises the squared differences between model and quoted normal vols:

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
