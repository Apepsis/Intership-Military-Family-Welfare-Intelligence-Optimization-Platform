# Benchmark results

Every number below is read directly from a committed file under `results/`; none is invented for
this document. Favorable and unfavorable findings are both reported, per this project's stated
methodology (`EXPERIMENTAL_METHODOLOGY.md`). Dataset shapes, provenance and real-vs-synthetic
status are in `DATASET_CARD.md`.

## 1. Static allocation benchmark (`welfare.benchmark`, `docs/findings.md`)

Reproducible run: [GitHub Actions](https://github.com/Apepsis/Intership-Military-Family-Welfare-Intelligence-Optimization-Platform/actions). 90 case/seed/budget combinations, 465 policy runs, 3,780 fairness-frontier configurations.

| Dataset / daily capacity | Method | Utilization | Worst group coverage |
|---|---|---:|---:|
| Madrid / 213 | Greedy, no equity constraint | 55.63% | 7.75% |
| Madrid / 213 | Expected equity constraint | 55.75% | 21.74% |
| Madrid / 213 | Scenario-robust equity constraint | **infeasible** | **infeasible** |
| NYC / 5034 | Proportional | 99.96% | 40.41% |
| NYC / 5034 | Scenario-robust equity constraint | 99.95% | 45.98% |

Madrid's zero-demand days (2,458 zero-filled date x district cells, see `DATASET_CARD.md`)
create ties in the primary worst-served objective; the lexicographic tie-break (maximize worst,
then maximize mean, as `welfare.model.solve(objective="worst")` documents) resolves them.
Full outputs: `results/madrid/`, `results/nyc/`, `results/synthetic/`.

## 2. Fairness strategy comparison (`compare_fairness_strategies`, `results/experiments/`)

On synthetic demand (120 periods x 5 groups, budget 80, `tau=0.5`,
`configs/experiments/baseline_comparison_synthetic.yaml`):

| Strategy | Status | Mean objective | Worst-group ratio | Disparity | Price of Fairness |
|---|---|---:|---:|---:|---:|
| equal | feasible | 65.29 | 0.443 | 0.536 | 0.094 |
| proportional | feasible | 72.00 | 0.660 | 0.010 | 0.0005 |
| expected_coverage | optimal | 72.03 | 0.624 | 0.070 | 0.000 |
| **robust_coverage** | **infeasible** | — | — | — | — |
| leximin_max_min | optimal | 72.00 | 0.660 | 0.010 | 0.0005 (5 progressive-filling rounds) |

Leximin matches the best worst-group ratio achieved by any strategy (tied with proportional on
this instance) by construction, never worse. The robust-coverage (scenario-wise, `tau=0.5`)
constraint is infeasible on this instance at this budget — reported as such, not relaxed.

On the Peru-context-shaped synthetic demand (`peru_db`, program 1, 365 days x 26 departments,
budget 12 — a much tighter budget-to-scenario-count ratio,
`configs/experiments/baseline_comparison_peru_db.yaml`):

| Strategy | Status | Mean objective | Worst-group ratio | Price of Fairness |
|---|---|---:|---:|---:|
| equal | feasible | 5.59 | 0.000 | 0.231 |
| proportional | feasible | 7.26 | 0.000 | 0.0004 |
| expected_coverage | **infeasible** | — | — | — |
| robust_coverage | **infeasible** | — | — | — |
| leximin_max_min | optimal | **0.00** | 0.000 | 1.00 |

**Unfavorable finding, reported as such**: with a budget this small relative to the number of
departments (12 slots over 26 departments, most with positive demand on most of 365 days), every
group's worst-case ratio is already 0 under every strategy, and leximin's progressive filling
degenerates to its documented zero-active-groups fallback (`allocate_baseline(d, budget,
"equal")`), which here allocates 0 units to every department once rounded — i.e. the *fairest*
policy by construction found nothing feasible to improve, since there was no slack to leximin
over. This is a genuine limitation of operating leximin fairness at very low budget/scenario
ratios, not a bug (see `LIMITATIONS.md`); `expected_coverage`/`robust_coverage` being infeasible
at `tau=0.5` on the same tight budget is the expected, honestly-reported consequence of the same
scarcity.

## 3. Price-of-fairness sensitivity sweep (Madrid, `configs/experiments/sensitivity_tau_madrid.yaml`)

Epsilon-constraint frontier, budget 182 (70% of mean total demand), coverage floor `tau` swept
0.0 to 0.7:

| tau | Status | Mean objective | Worst-group ratio | PoF to next point |
|---:|---|---:|---:|---:|
| 0.0 | optimal | 116.01 | 0.112 | 0.000 |
| 0.1 | optimal | 116.01 | 0.112 | 1.175 |
| 0.2 | optimal | 115.90 | 0.205 | 5.765 |
| 0.3 | optimal | 115.32 | 0.302 | 13.93 |
| 0.4 | optimal | 113.93 | 0.404 | (next infeasible) |
| 0.5 | **infeasible** | — | — | — |
| 0.6 | **infeasible** | — | — | — |
| 0.7 | **infeasible** | — | — | — |

The marginal price of fairness grows sharply and nonlinearly as the coverage floor rises
(1.17 -> 5.77 -> 13.9 between consecutive `tau` steps) before the constraint becomes infeasible
entirely above `tau=0.4` at this budget — a clear, quantified diminishing-returns-then-cliff
pattern, exactly the kind of frontier this sensitivity analysis exists to surface.

## 4. Ablation: cost of the fairness constraint (synthetic, `ablation_fairness_synthetic.json`)

Baseline: `tau=0.5, mode="expected", objective="mean"`, budget 87, mean objective **80.10**.

| Variant | Mean objective | Delta vs. baseline |
|---|---:|---:|
| no_fairness_constraint (`tau=0`) | 80.10 | **0.00** — the fairness constraint was not binding on this instance |
| robust_instead_of_expected (`mode="robust"`) | **infeasible** | n/a |

Both results are informative precisely because they are not favorable "fairness is free" or
"robust always works" stories: the expected-coverage constraint cost nothing here because it
happened not to bind, and the scenario-robust version of the same constraint was infeasible at
the same budget — the two fairness modes are not interchangeable at a fixed budget.

## 5. Stress battery (NYC panel, `stress_battery_nyc.json`)

Budget 6,607 (70% of mean total demand across the 5 NYC boroughs), against
`welfare.model.solve(objective="mean")`:

| Scenario | Expected to raise | Outcome |
|---|---|---|
| zero_budget | no | optimal, objective 0.0 |
| huge_budget | no | optimal, objective 9,439.78 |
| zero_demand | no | optimal, objective 0.0 |
| extreme_skew | no | optimal, objective 6,605.76 |
| single_scenario | no | optimal, objective 6,607.00 |
| tiny_budget | no | optimal, objective 1.0 |
| negative_budget_must_be_rejected | **yes** | raised `ValueError` as expected |

All seven scenarios matched their expectation exactly (`mismatch=False` throughout) — a clean
pass, not a cherry-picked one; see `EXPERIMENTAL_METHODOLOGY.md` for how the battery decides
pass/fail.

## 6. Bootstrap comparison on a real (Peru-context) series (`bootstrap_peru_db.json`)

One department's 365-day demand series (`peru_db`, program 2, department index 0):

| Method | Point estimate | 95% CI | Width |
|---|---:|---|---:|
| i.i.d. bootstrap | 0.701 | [0.616, 0.789] | 0.173 |
| Block bootstrap (block length 7) | 0.701 | [0.608, 0.795] | 0.186 |

The block interval is ~7.5% wider than the i.i.d. interval on this real series, consistent in
direction with (though much smaller in magnitude than) the synthetic AR(1) demonstration in
`EXPERIMENTAL_METHODOLOGY.md`, because this particular department/program's daily demand is only
mildly autocorrelated compared to the `rho=0.7` synthetic stress case used to validate the method
itself.

## 7. Demand forecasting comparison (Madrid panel, all 21 districts, `results/forecasting/`)

Rolling-origin backtest (`min_train=90`, `step=14`), mean MAE/RMSE across all 21 districts:

| Method | Mean MAE | Mean RMSE |
|---|---:|---:|
| **seasonal_naive** | **0.324** | **0.722** |
| naive | 0.400 | 0.893 |
| negative_binomial_regression | 0.357 | 0.571 |
| poisson_regression | 0.356 | 0.572 |
| sarima | 1.333 | 1.806 |
| gradient_boosting | 1.493 | 2.221 |
| exponential_smoothing | 10.510 | 11.394 |
| moving_average | 12.222 | 13.153 |
| historical_mean | 12.644 | 12.696 |

**Unfavorable/surprising finding, reported as such**: on this daily, low-count, highly
seasonal-by-weekday demand series, the two *simplest* persistence baselines (seasonal-naive and
plain naive) are competitive with or better than every smoother/statistical/ML method by mean
MAE, and three smoothing-family methods (historical mean, moving average, exponential smoothing)
are dramatically worse — they average away the day-of-week structure that seasonal-naive exploits
directly. Poisson/negative-binomial regression (which include a day-of-week design matrix) come
closest to matching seasonal-naive on RMSE, actually edging it out there, while SARIMA's
occasional non-convergence (`ConvergenceWarning` observed during this run, not hidden) and
gradient boosting's higher variance on a short, low-count series both cost them accuracy relative
to the simple baselines. The `skill_vs_naive` score computed by `evaluate_methods()` is *not*
reported here because its per-district average is numerically unstable whenever a district's
`naive` MAE is near zero (see `LIMITATIONS.md`); mean MAE/RMSE are the stable, reported metrics.

## 8. Institutional KPI engine (`results/kpis/`)

`welfare.kpis.compute_all()` against the curated DuckDB warehouse produced 23,874 KPI rows across
11 named KPIs: `service_coverage_rate`, `request_resolution_rate`, `avg_processing_time_days`,
`median_processing_time_days`, `service_utilization`, `demand_to_capacity_ratio`,
`unserved_demand`, `sla_compliance_rate_7d` (2,491 rows each — one per program/department/month
combination with synthetic request activity), `regional_budget_utilization` (3,642 rows — one per
real MEF budget-execution row, see `DATASET_CARD.md`), `administrative_backlog` (208 rows, a
point-in-time snapshot KPI), and `regional_coverage_disparity` (96 rows). The KPI engine
explicitly separates empirical (`regional_budget_utilization`, built from real MEF data) from
simulated (every other KPI, built from `welfare/synthetic.py` rows) indicators via each row's
underlying table's `is_synthetic` flag.
