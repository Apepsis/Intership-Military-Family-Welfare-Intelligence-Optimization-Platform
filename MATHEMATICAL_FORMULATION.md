# Mathematical formulation

Formal statements for every model implemented under `welfare/`. Each section names the
module/function that implements it and the test file that checks it against a closed form,
brute-force enumeration, or known theoretical identity — this project does not ship a formula
without a corresponding numerical cross-check. `d[k,g]` denotes the demand of group `g` in
scenario/period `k` (an `s x g` integer matrix); `x[g]` denotes the integer number of slots
reserved for group `g`; `B` denotes the total integer budget.

## 1. Deterministic and scenario-based allocation (`welfare/model.py`)

Given a demand scenario set `d` (one row per observed/simulated period or Monte Carlo draw),
solve for integer `x >= 0`, `sum_g x[g] <= B`:

```
max_x  (1/s) * sum_k sum_g min(x[g], d[k,g])      [objective="mean"]
```

modelled exactly as a MILP with `x[g]` integer and auxiliary continuous `y[k,g] <= d[k,g]`,
`y[k,g] <= x[g]` (so `y[k,g] = min(x[g], d[k,g])` at optimality since the objective is
increasing in `y`), solved with SciPy's HiGHS MILP backend (`scipy.optimize.milp`). Two further
objectives share the same feasible region:

```
objective="worst":  max_x  min_k ( sum_g min(x[g], d[k,g]) )        (lexicographic: ties
                                                                      broken by maximizing mean)
objective="cvar":   min_x  CVaR_alpha( sum_g (d[k,g] - min(x[g],d[k,g])) )   (unmet-demand tail risk)
```

CVaR is linearized with the standard Rockafellar-Uryasev epigraph (`eta` plus per-scenario
excess variables), giving an exact LP-representable formulation, not an approximation.

### Fairness coverage modes
`coverage_lower_bounds(d, tau, mode)` computes a per-group minimum reservation `x[g] >= L[g]`
so that a coverage ratio of at least `tau` is guaranteed:
- `mode="expected"`: `L[g]` is the smallest integer such that
  `E_k[min(L[g], d[k,g])] >= tau * E_k[d[k,g]]` (found by binary search — the LHS is
  nondecreasing and concave in `L[g]`, the exact empirical analogue of a newsvendor-style
  expected-coverage constraint).
- `mode="robust"`: `L[g] = ceil(tau * max_k d[k,g])`, guaranteeing coverage `tau` in *every*
  scenario, not just on average (the degenerate single-scenario case of the robust model in
  §3).

Test: `tests/test_model.py` checks both against brute-force scans of `L[g]`.

## 2. Stochastic optimization (`welfare/optimization/stochastic.py`)

**Sample Average Approximation (SAA)** — out-of-sample evaluation via
`monte_carlo_evaluate(x, demand_sampler, n_draws)`: draws fresh demand scenarios *never used to
fit `x`*, reports the mean and a bootstrap 95% CI of served count plus `CVaR_10%` of unmet
demand, following Kleywegt, Shapiro & Homem-de-Mello (2002) (bibliography #18): the SAA
guarantee is about the sampled objective converging to the true expectation as `n_draws -> inf`,
which this function estimates the finite-sample uncertainty of.

**Marginal chance constraints** — `chance_constrained_quota_marginal(d, tau, epsilon)`:
per-group minimum reservation `L[g]` such that `P(x[g] >= tau * d[g]) >= 1 - epsilon` using the
empirical `(1-epsilon)`-quantile of `d[:,g]`. At `epsilon=0` this is proven (and tested) to
equal exactly `coverage_lower_bounds(d, tau, "robust")`.

**Joint chance constraints** — `joint_chance_constrained(d, budget, tau, epsilon)`: a MILP with
one binary `z[k]` per scenario ("scenario k is allowed to violate"), reformulated exactly
(no big-M) as

```
x[g] + tau*d[k,g]*z[k] >= tau*d[k,g]   for every (k,g)
sum_k z[k] <= floor(epsilon * s)
```

which holds the fraction of *jointly* violating scenarios under a shared budget, rather than
bounding each group's violation probability independently (strictly more conservative than the
marginal version for the same `epsilon`, by construction). Tested against brute-force
enumeration of all `z` assignments for small `s`.

## 3. Robust optimization — budgeted (Γ) uncertainty (`welfare/optimization/robust.py`)

Bertsimas & Sim (2004) (#05) budgeted uncertainty: demand for group `g` is
`d_hat[g] + delta[g]` for any `delta` with `0 <= delta[g] <= dev[g]` and
`sum_g (delta[g]/dev[g]) <= Gamma` (at most `Gamma` groups deviate to their full bound,
fractionally at the margin). The worst-case *unmet* demand for a fixed allocation `x` has the
closed form

```
exposure[g](x) = clip(d_hat[g] + dev[g] - x[g], 0, dev[g])
worst_case_unmet(x) = nominal_unmet(x) + sum of the floor(Gamma) largest exposure[g]
                        + frac(Gamma) * the next-largest exposure[g]
```

derived from the LP dual of the inner adversary's maximization and verified three ways: (a)
against `corner_scenarios()`, which enumerates every integer-Γ corner demand vector exactly
(`C(g, Gamma)` of them) and takes the max over that finite set; (b) property-tested against
random `(x, d_hat, dev, Gamma)`; (c) a combinatorial-explosion guard that rejects instances
whose corner-scenario count would be computationally infeasible rather than silently truncating.
`solve_budgeted_robust()` reuses `welfare.model.solve(objective="worst")` over the enumerated
corner scenarios instead of a second bespoke solver.

**Documented non-equivalence**: minimizing worst-case-served and maximizing worst-case-unmet are
*not* the same objective in general — they coincide only when `dev[g]` is homogeneous across
groups. `robust.py`'s docstring and tests target only the unconditionally true evaluation
identity above, not a claimed equivalence.

## 4. Distributionally robust optimization (`welfare/optimization/dro.py`)

Wasserstein-1 ambiguity set of radius `eps` around the empirical distribution `P`. By the
Kantorovich-Rubinstein duality (Mohajerin Esfahani & Kuhn, 2018, #16; Gao & Kleywegt, 2023, #17):
for any `L`-Lipschitz function `f`,

```
sup_{ W1(Q,P) <= eps } E_Q[f] = E_P[f] + eps * L
```

**exactly**, not merely as an upper bound (verified by brute-force grid-search optimal transport
on a 2-atom case, matched to floating-point precision — `tests/test_dro.py`). Applied to the
per-group *shortfall* `f(d[g]) = max(tau*d[g] - x[g], 0)` (Lipschitz constant `tau`), this gives
`wasserstein_expected_coverage_quota(d, tau, eps)`, a closed-form DRO quota that reduces exactly
to `coverage_lower_bounds(d, tau, "expected")` at `eps=0`.

**Documented negative finding**: applying the *same* duality to the mean-service objective
`f(x,d) = min(x,d)` (also Lipschitz, constant 1) gives a shift term `eps * 1 * n` that does not
depend on `x` — so the DRO-adjusted mean objective has exactly the same argmax as the plain SAA
mean objective. Wasserstein ambiguity changes the achievable *value* here but never changes the
*optimal allocation* for this particular objective. This is reported in
`mean_objective_dro_shift_is_x_independent()` as an honest degeneracy, not hidden or worked
around.

## 5. Multi-objective optimization (`welfare/optimization/multiobjective.py`)

Three scalar objectives traded off: overall coverage ratio `w0`, worst-group ratio `w` (via an
epigraph variable `w <= ratio[g]` for every `g`, maximized), and disparity `M - w` where `M` is
the max-group ratio (epigraph `M >= ratio[g]`), to be minimized.

- **Epsilon-constraint**: `epsilon_constraint_frontier(d, budget, epsilons)` sweeps `tau` (the
  epsilon bound *is* the coverage-ratio floor already defined in §1) through
  `welfare.model.solve(mode="expected", objective="mean")`, and reports the discrete marginal
  **Price of Fairness** (Bertsimas, Farias & Trichakis, 2011, #01) between consecutive frontier
  points: `PoF = 1 - fair_objective / unconstrained_objective`.
- **Weighted sum**: `weighted_sum_milp(d, budget, w_overall, w_worst, w_disparity)` is a single
  linear MILP over `(w_overall, -w_worst, w_disparity)`; `weighted_sum_frontier()` sweeps a
  weight grid and Pareto-filters (`pareto_filter()`, a generic non-dominated-set filter for any
  number of objectives and max/min direction per column) the results.
- **Correctness cross-check**: pure overall-ratio maximization (`w_worst=w_disparity=0`)
  reproduces `welfare.model.solve(objective="mean")`'s exact allocation — verified in
  `tests/test_multiobjective.py`.

## 6. Algorithmic fairness (`welfare/fairness.py`)

**Leximin (lexicographic max-min) via progressive filling**: iteratively (a) maximize the
minimum group ratio among groups not yet locked, (b) lock every group achieving that minimum at
its current value, (c) repeat on the remaining groups — `O(g)` MILP solves, strictly more
rigorous than a single max-min MILP (which leaves slack among above-minimum groups
Pareto-undetermined). Implements the progressive-filling leximin procedure standard in the
fair-division literature (see Karsu & Morton, 2015, #15, for a survey of the underlying equity
measures).

**Price of Fairness**: `price_of_fairness(d, budget, fair_solution, tau)` computes
`PoF = 1 - fair_objective / unconstrained_optimal_objective` (Bertsimas, Farias & Trichakis,
2011, #01).

`compare_fairness_strategies()` runs equal / proportional / expected-coverage /
robust-coverage / leximin side by side and reports utilization, mean objective, worst-group
ratio, disparity and PoF for each — verified (not merely implemented) to have leximin achieve
the best worst-group ratio among all five on a held-out test instance.

## 7. Online / sequential allocation (`welfare/online.py`)

Groups' demand arrives over `T` periods in a (randomized, policy-independent) order; each policy
decides how much of the remaining budget to release to the arriving group, without seeing future
arrivals. Implemented policies: `fcfs`, `static` (pre-set equal/proportional quota), `projected_proportional`
(re-normalizes the proportional quota to *remaining* budget and *remaining* expected demand as
periods are observed), `dynamic_reservation` (held-back guard fraction), `forecast_based` (fixed
quota computed once from the forecast via largest-remainder rounding in
`_forecast_quota(forecast, budget)`, never re-adjusted), and `learning_augmented` (Purohit,
Svitkina & Kumar, 2018, #19): a convex blend

```
amount = floor( trust * predicted_amount + (1 - trust) * robust_amount )
```

of a "trust-the-prediction" policy and a robust fallback, controlled by `trust in [0,1]`.
Verified exactly: `trust=0` reduces identically to `fcfs`, `trust=1` identically to
`forecast_based`.

**Competitive ratio and regret** (`panel_metrics()`): `oracle = min(total_demand, budget)` is a
conservative (loose) upper bound since it ignores per-group capacity limits; `regret = oracle -
served`, `competitive_ratio = served / oracle`. Documented as conservative, not a tight
adversarial bound.

## 8. Queueing theory / discrete-event simulation (`welfare/simulation/queueing.py`)

- `erlang_c(arrival_rate, service_rate, servers)`: exact Erlang-B/Erlang-C recursion for M/M/c
  mean wait, raising on `rho >= 1` (unstable system).
- `mm1`, `mmc`: SimPy discrete-event simulations cross-checked against the closed-form M/M/1 and
  M/M/c formulas (Halfin & Whitt, 1981, #20, for the many-server asymptotic regime these connect
  to).
- `general_service` (M/G/c): cross-checked against the Pollaczek-Khinchine formula for
  `servers=1`,
  `Wq = (lambda * E[S^2]) / (2*(1-rho))`.
- `variable_arrival`: non-homogeneous Poisson arrivals generated by Lewis-Shedler thinning; no
  closed form exists, documented as such.
- `administrative_pipeline`: a 5-stage tandem queueing network
  (`reception -> validation -> assignment -> service -> resolution`, the same generic stage
  names `welfare/synthetic.py` uses — a modeling convention, not a confirmed real workflow, see
  `PERUVIAN_INSTITUTIONAL_CONTEXT.md`) reporting per-stage utilization and identifying the
  bottleneck stage as the one with highest utilization.

## 9. Demand forecasting (`welfare/forecasting.py`)

Nine methods compared on identical rolling-origin backtests: `historical_mean`, `naive`,
`seasonal_naive`, `moving_average`, `exponential_smoothing`, `poisson_regression`,
`negative_binomial_regression`, `sarima` ((S)ARIMA via `statsmodels`), and `gradient_boosting`
(lagged-feature GBM; intentionally no neural network, per the project's exclusion of
over-parameterized methods on these short, low-dimensional series). Model-selection methodology
for the ETS/(S)ARIMA family follows Hyndman & Khandakar (2008, #22). Evaluation uses MAE/RMSE
over `rolling_origin_backtest()` (expanding-window, never training on the future), with
`poisson_regression_interval`/`sarima_interval`/`empirical_interval` providing prediction
intervals.

## 10. Experimental evaluation primitives (`welfare/evaluation/`)

- **Block bootstrap** (`bootstrap.py`): moving block bootstrap (Künsch, 1989) for temporally
  dependent series, alongside i.i.d. bootstrap for comparison; `optimal_block_length(n)` uses the
  `n^(1/3)` cube-root heuristic. Demonstrated on a simulated AR(1) series with known theoretical
  variance that i.i.d. resampling under-covers (destroys autocorrelation) while block resampling
  recovers substantially more of the true variance — see `EXPERIMENTAL_METHODOLOGY.md`.
- **Complexity profiling** (`complexity.py`): `profile_runtime()` + `fit_power_law()` fits an
  empirical `time ~ size^exponent` log-log regression — an empirical measurement, explicitly not
  a worst-case complexity proof (MILP branch-and-bound has none in general).
- **Ablation** (`ablation.py`) and **stress battery** (`stress.py`): generic, model-agnostic
  harnesses described in `EXPERIMENTAL_METHODOLOGY.md`.
