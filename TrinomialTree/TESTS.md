# Tests

```bash
uv run pytest            # 53 tests, about 3 seconds
uv run pytest -v -k tree # a subset, verbose
```

## Why test a pricing model

A pricer rarely crashes when it is wrong. It returns a plausible number. A sign error in a branching probability
or an off-by-one on a fixing date shifts a price by a few basis points, and nobody notices until a counterparty
does. So the tests do not check that "the code runs". They check **properties that a correct model must satisfy**,
and every one of them would fail if the code were wrong in a realistic way.

Four kinds of checks are used:

| Kind | Idea | Example |
|---|---|---|
| **Exact identity** | Something that must hold to machine precision, whatever the parameters | the tree reprices the input curve |
| **Independent benchmark** | Same quantity computed by two unrelated methods | tree price vs Hull-White closed form |
| **No-arbitrage relation** | Parity or ordering that any model must respect | cap - floor = swap, callable < straight |
| **Round trip** | Generate data with known inputs, check they come back | calibration recovers (a, σ) |

Tolerances are chosen from the method, not to make tests pass: `1e-12` where the result is exact,
a few basis points where it is a discretisation, and the expected noise level for calibration.

All tests run on the real EIOPA curve of 31/10/2026 (`conftest.py`) with a = 3 %, σ = 1 %, so they use the
same data path as the notebook.

## `test_curve.py`: the curve and the loaders

| Test | What and why | How |
|---|---|---|
| `eiopa_loader_reads_the_euro_column` | The loader finds the right column in a 43-column workbook. A wrong column (e.g. Austria) would give a plausible curve. | Compare two values to the workbook by hand. |
| `ecb_loader_reads_all_tenors_in_decimal` | 17 tenors, 3M parsed as 0.25y, percent turned into decimal. | Count and spot-check the 10y. |
| `curve_reprices_its_pillars` | Interpolation must not move the input points. | `P(0, t) = (1 + r)^-t` at the pillars. |
| `interpolation_is_log_linear_and_extrapolation_flat_forward` | Documents the interpolation convention, which also drives the bootstrap. | Mid-point log discount = average; beyond the last pillar the forward is unchanged. |
| `invalid_pillars_are_rejected` | Unsorted input must fail loudly. | `pytest.raises`. |
| `parallel_shift_moves_continuous_zero_rates` | Effective duration depends on what "a 1 % shift" means. | Shifted minus base continuous rates = 1 %. |
| `key_rate_bumps_add_up_to_a_parallel_shift` | Otherwise key-rate durations would not add up to the duration. | Sum of the 5 triangular bumps = 1 everywhere; shape of one bump. |

## `test_bootstrap.py`: from bond prices back to the curve

| Test | What and why | How |
|---|---|---|
| `short_bond_has_a_single_pro_rata_coupon` | The 3M and 6M ECB points are bonds shorter than a coupon period. | 3M bond with a 4 % coupon pays 101. |
| `long_bond_schedule_runs_backwards_from_maturity` | A 2.5y bond has a short first coupon, not a short last one. | Dates 0.5, 1.5, 2.5 and amounts. |
| `par_rate_gives_a_price_of_100` | Definition of a par rate. | Price at 100 for 1, 7, 30y. |
| `dense_universe_recovers_the_curve_exactly` | With one bond a year every cash flow is on a pillar: the bootstrap must be exact. | Rebuilt vs input discount factors, `1e-12`. |
| `sparse_universe_is_exact_at_pillars_and_close_in_between` | With gaps, only interpolation can create an error. | Input prices repriced exactly; zero rate gap below 5 bp. |
| `ecb_par_yields_are_repriced_at_par` | Bootstrap on real quotes is consistent. | All 17 par bonds at 100. |
| `noisy_prices_are_still_fitted_exactly` | An exact bootstrap goes through every price, noise included (this is a property, and also its limitation). | Repricing on noisy prices. |
| `bootstrap_rejects_duplicate_maturities` | Two bonds on one pillar make the problem ill-posed. | `pytest.raises`. |

## `test_tree.py`: the trinomial tree

| Test | What and why | How |
|---|---|---|
| `tree_reprices_the_initial_curve` | The whole point of the α_i shifts. Any bug in the forward induction breaks it. | Zero-coupon bonds rolled back through the tree, and sums of Arrow-Debreu prices, vs `P(0, t)` at `1e-13`. |
| `branching_probabilities_are_valid` | Probabilities are positive and sum to 1, including at the edges. | Direct check on the three vectors. |
| `branching_matches_the_ou_moments` | The tree must reproduce the mean `j ΔR M` and variance `V` of the Ornstein-Uhlenbeck step. This is what the probability formulas are built from, edge nodes included. | Moments computed from the actual child indices, compared to the exact formulas. |
| `width_is_capped_by_mean_reversion` | `j_max` formula, and every node is eventually reached. | `j_max = ⌊0.184 / (aΔt)⌋ + 1`; last slice fully populated. |
| `unreached_nodes_carry_no_probability` | The tree is stored at full width for vectorisation. Nodes not reached yet must stay at zero. | Arrow-Debreu prices outside `|j| <= i` are 0. |
| `a_spread_scales_discount_factors` | The OAS is a constant spread on every node rate, so it must multiply `P(0, t)` by `e^{-st}`. | 7y zero-coupon with a 1 % spread. |
| `off_grid_dates_are_rejected` | A date between two steps would silently be rounded. | `1/7` year on a `1/24` grid. |
| `invalid_parameters_are_rejected` | Negative `a`, or a horizon that is not a multiple of `Δt`. | `pytest.raises`. |

## `test_closed_form.py`: Hull-White and Bachelier formulas

| Test | What and why | How |
|---|---|---|
| `zero_coupon_put_call_parity` | Model-free relation, catches sign errors in `h`. | `C - P = P(0,S) - K P(0,T)`. |
| `payer_minus_receiver_is_a_forward_swap` | Same for swaptions, both for Jamshidian and Bachelier. | Difference = annuity × (forward - strike). |
| `swaption_tends_to_intrinsic_value_without_vol` | With σ → 0 the option is worth its forward intrinsic value. | σ = 1e-6, in-the-money strike. |
| `jamshidian_survives_extreme_parameters` | Regression test for the old fixed `[-1, 1]` root bracket. | a = 0.5, σ = 5 %, 1y into 29y, 10 % strike. |
| `atm_normal_vol_inverts_bachelier` | The calibration relies on this inversion. | Price from a vol, vol from the price. |

## `test_products.py`: pricing in the tree

| Test | What and why | How |
|---|---|---|
| `straight_bond_is_discounted_cash_flows_whatever_the_vol` | A product without options must not depend on the model. | Tree price at σ = 1 % and 0.2 % vs plain discounting, `1e-12`. |
| `broken_period_bond_uses_the_same_schedule_as_the_curve_pricer` | Regression test found in review: a 2.5y bond used to raise a KeyError in the tree, and the tree and curve pricers built their schedules separately. | Tree price of the 2.5y bond = curve price, `1e-12`. |
| `cached_zero_coupons_cannot_be_modified` | Zero-coupon prices at nodes are cached and shared by every product. A caller editing one in place would corrupt all later prices. | Writing into a cached array raises. |
| `embedded_options_order_the_prices` | Callable < straight < putable: the holder is short the call and long the put. | Three prices. |
| `cap_minus_floor_is_a_payer_swap` | Parity on 40 caplets/floorlets, exact in the tree because fixings are on the grid. | Against the swap valued on the curve. |
| `frn_without_margin_prices_at_par` | A floater paying the risk-free index is worth par: checks fixing, payment and discounting dates together. | 100 at `1e-10`. |
| `capped_frn_is_frn_minus_cap` | The cap on the coupon is a short cap struck at `cap - margin`. | Decomposition, exact. |
| `tree_converges_to_closed_form` (×3) | The independent benchmark: zero-coupon option, cap, swaption. | Error below 20 bp of price at 24 steps a year and below 5 bp at 96. The error is not monotone in `Δt` (strike position between nodes), so the test checks bounds, not a decreasing sequence. |
| `bermudan_is_worth_more_than_each_european` | More exercise rights cannot be worth less. | Bermudan vs the five co-terminal Europeans in the same tree. |
| `unknown_kind_is_rejected` | Regression test: `kind="payeur"` used to silently price a receiver. | `pytest.raises`. |

## `test_calibration.py`: fitting a and σ

| Test | What and why | How |
|---|---|---|
| `coterminal_set_of_a_5y_into_5y_bermudan` | The instrument set is 5x5, 6x4, 7x3, 8x2, 9x1. | List equality. |
| `exact_quotes_recover_the_parameters` | Round trip: quotes generated by Hull-White with a = 3 %, σ = 1 %, fitted from a wrong guess. Proves the optimiser and the vol inversion. | Parameters at `1e-5` relative, RMSE ~ 0. |
| `noisy_quotes_recover_the_parameters_approximately` | Same with 1 bp noise on 100 swaptions. The residual RMSE must be close to the noise level, neither 0 (overfit) nor far above (bad fit). | a within 0.5 %, σ within 3 %, RMSE ≈ 1 bp. |
| `fixed_a_fits_sigma_only` | The mode used to study the Bermudan against `a`. | σ recovered with a given. |
| `synthetic_surface_has_realistic_levels` | Guard on the made-up EUR surface. | 60-100 bp. |
| `quotes_are_consistent_with_their_vols` | Synthetic prices and vols describe the same quotes. | Implied vol of each price = its vol. |

## `test_risk.py`: spreads and sensitivities

| Test | What and why | How |
|---|---|---|
| `oas_equals_z_spread_without_option` | Without an option the tree OAS and the curve Z-spread are the same number. Consistency check between two codes. | Both at `1e-10`. |
| `oas_is_zero_at_the_model_price` | Definition of the OAS. | Solve at the model price. |
| `option_cost_sign` | Z-spread - OAS > 0 for the callable (investor short the call), < 0 for the putable. | Same market price for both. |
| `zero_coupon_duration_is_its_maturity` | Analytical case: with continuous shifts the duration of a zero-coupon is `T` and its convexity `T²`. | 7y zero-coupon. |
| `callable_has_shorter_duration_and_negative_convexity` | The signature of a short option. | Against the straight bond. |
| `key_rate_durations_add_up_to_effective_duration` | Follows from the bumps adding up to a parallel shift. Also: no 30y risk for a 10y bond, and the 10y key dominates. | Sum at `1e-4`; shape. |

## What is not tested, and why

* **Figures and the notebook.** The notebook is executed end to end before each commit (`jupyter nbconvert --execute`).
  The charts are checked by eye, since they have no logic of their own.
* **The exact level of the Bermudan.** It has no closed form. It is covered indirectly: the European swaptions in the
  same tree converge, the Bermudan is above each European, and its price is stable in `Δt` (notebook, convergence table).
