# Experimental methodology

How every number in `results/` and `results/experiments/` was produced, and the standards every
new experiment in this repository is held to.

## Seeds and reproducibility

Every stochastic component (synthetic demand generation, Monte Carlo evaluation, bootstrap
resampling, SimPy's random-number streams, train/test splits) takes an explicit integer seed. A
YAML experiment config's `seed` is threaded into dataset generation and every stochastic step of
that config's experiment type (`experiments/run_experiment.py:run_config`); re-running the same
config produces identical output, which is itself a test
(`tests/test_experiments.py::TestRunConfig::test_reproducible_given_same_seed`).

## Baseline comparisons

`welfare.fairness.compare_fairness_strategies()` and `welfare.model.solve()`'s three objectives
give every new allocation method a same-instance, same-scenario baseline to beat: `equal`,
`proportional` (closed-form, no solver), `expected_coverage`/`robust_coverage` (fairness-
constrained MILP), and `leximin_max_min` (progressive filling). `welfare.online.run()` sweeps all
six sequential policies on identical, policy-independent simulated arrival orders so that no
policy sees information another does not.

## Cross-validation and leakage prevention

- **Forecasting** (`welfare/forecasting.py:rolling_origin_backtest`): expanding-window,
  origin-by-origin backtest — a method is only ever evaluated on periods strictly after its
  training window, never refit on data that includes the evaluation horizon.
- **Panels** (`welfare/data.py:split_panel`): chronological 60% train / 20% validation (reserved,
  untouched until final reporting) / 20% test split. No hyperparameter or threshold is chosen
  using test-period data.
- **Online/sequential policies**: forecasts used by `forecast_based` and `learning_augmented`
  are computed from the training-period group means only; realized future demand is never passed
  to a policy.

## Ablations (`welfare/evaluation/ablation.py`)

`run_ablation(fn, baseline_kwargs, variants, metric)` runs a baseline once, then each named
variant with its kwargs merged over the baseline's, and reports `value`, `delta` and
`relative_delta` for every variant — unfavorable deltas are reported exactly like favorable ones;
nothing is filtered. Example (`configs/experiments/ablation_fairness_synthetic.yaml`): removing
the expected-coverage fairness constraint (`no_fairness_constraint`) from a baseline allocation,
and separately swapping `mode="expected"` for `mode="robust"` (`robust_instead_of_expected`), to
quantify exactly what each constraint costs in mean-service objective.

## Stress testing (`welfare/evaluation/stress.py`)

`default_stress_scenarios()` generates seven edge cases from any `(d, budget)` instance:
`zero_budget`, `huge_budget`, `zero_demand`, `extreme_skew`, `single_scenario`, `tiny_budget`,
and a deliberately-invalid `negative_budget_must_be_rejected` (`expect_error=True`).
`run_stress_battery()` catches every exception a solver raises on each scenario and records
whether that matched the scenario's expectation (`mismatch = raised != expect_error`) — a crash
on a non-error scenario is a stress-test finding, not a silently swallowed failure. Against
`welfare.model.solve`, every scenario in `configs/experiments/stress_battery_nyc.yaml` behaved
exactly as expected (see `BENCHMARK_RESULTS.md`).

## Sensitivity analysis

`welfare.optimization.multiobjective.epsilon_constraint_frontier()` sweeps the fairness threshold
`tau` through a grid and reports the discrete marginal Price of Fairness between consecutive
points (`configs/experiments/sensitivity_tau_madrid.yaml` sweeps `tau in
{0.0,...,0.7}` on the Madrid benchmark panel). `welfare.benchmark`'s frontier scan (21 `tau`
values) reports infeasible policies explicitly rather than silently skipping or relaxing them.

## Computational complexity (`welfare/evaluation/complexity.py`)

`profile_runtime()` times a function across a size sweep (minimum of `n_repeats` runs, to reduce
OS scheduling noise) with optional `tracemalloc` peak-memory measurement; `fit_power_law()` fits
`time ~ size^exponent` by ordinary least squares on log-log coordinates, reporting the exponent,
its standard error, and R². This is explicitly an **empirical measurement**, not a worst-case
complexity proof: HiGHS's branch-and-bound has no polynomial worst case in general, and a
regression fit over a handful of practical sizes cannot establish one. At the small sizes tried
interactively against `welfare.model.solve` (groups up to 32), the fitted exponent was close to
zero — MILP call overhead dominates at that scale, an honest if uninteresting finding, consistent
with this project's policy of reporting unfavorable or unremarkable results rather than
suppressing them.

## Solver optimality, timing and status reporting

`welfare.model.Solution` always carries an explicit `status` (`optimal`/`limit`/`infeasible`/
`unbounded`/`error`/`invalid_solution`), `seconds`, and `gap` (HiGHS's reported MIP relative
gap, `None` when HiGHS does not report a finite one). A time-limited feasible solution is never
reported as `optimal`; an infeasible fairness constraint is reported as `infeasible`, not
silently relaxed to the nearest feasible threshold.

## Bootstrap confidence intervals (`welfare/evaluation/bootstrap.py`)

Two methods are provided side by side, deliberately, because they disagree on autocorrelated
data: `iid_bootstrap_ci()` (resample individual points with replacement — the same method as
`welfare.metrics.paired_ci`, generalized to any statistic) and `block_bootstrap_ci()` (moving
block bootstrap, Künsch 1989, block length defaulting to the `n^(1/3)` heuristic in
`optimal_block_length()`) for series with temporal dependence.

**Validation, not just implementation**: on a simulated AR(1) series (`rho=0.7`, known
theoretical `Var(mean) = sigma^2/n * (1+rho)/(1-rho)` for large `n`), the i.i.d. bootstrap
variance came out at roughly 20% of the theoretical value — i.i.d. resampling destroys the
positive autocorrelation and so systematically under-covers — while the block bootstrap recovered
roughly 75% of the theoretical variance, a substantially more honest (if still imperfect, given
finite block length) estimate. `tests/test_evaluation.py::TestBootstrap` checks the qualitative
direction of this effect (block CI strictly wider than i.i.d. CI on the same autocorrelated
series) as a standing regression test, since the exact ratio is itself a draw from a stochastic
estimator.

Real panel series (Madrid, NYC, peru_db) are daily and temporally ordered; any confidence
interval reported on them anywhere in this repository should default to the block-bootstrap
method, and `docs/implementation.md`'s earlier caveat that "these i.i.d. bootstrap intervals are
exploratory because temporal dependence is not accounted for" is exactly what
`welfare/evaluation/bootstrap.py` was built to resolve.

## YAML-driven experiment framework (`experiments/`)

`experiments/run_experiment.py` reads one YAML config (`configs/experiments/*.yaml`) naming a
dataset source (`experiments/datasets.py`: `synthetic`, `madrid`, `nyc`, or `peru_db` — the last
being Peru-context-shaped *synthetic* demand over the real department set, loudly caveated in its
own docstring and in `DATASET_CARD.md`) and an experiment type (`baseline_comparison`,
`sensitivity`, `ablation`, `stress`, `bootstrap`), and writes a JSON result under
`results/experiments/` that echoes the exact config used, for provenance. Six example configs are
committed and were each run end to end before being committed; see `BENCHMARK_RESULTS.md` for
what they found.

## Reporting standard

Every result above — favorable or not — is committed to `results/` rather than described only in
prose, and every claim in `BENCHMARK_RESULTS.md` links to the file that backs it.
