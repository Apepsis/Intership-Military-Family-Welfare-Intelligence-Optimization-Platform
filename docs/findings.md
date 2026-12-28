# Experimental findings

> **Superseded**: this is an early planning note, kept as a historical record. For the current, as-built system see [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md), [`MATHEMATICAL_FORMULATION.md`](../MATHEMATICAL_FORMULATION.md), [`EXPERIMENTAL_METHODOLOGY.md`](../EXPERIMENTAL_METHODOLOGY.md) and [`BENCHMARK_RESULTS.md`](../BENCHMARK_RESULTS.md) in the repository root.


Reproducible benchmark run: [GitHub Actions](https://github.com/Apepsis/Intership-Military-Family-Welfare-Intelligence-Optimization-Platform/actions/runs/52226691123). 15 automated tests passed. The synthetic experiment includes 90 case/seed/budget combinations and 465 policy runs; 3,780 fairness frontier configurations. Baselines, exact greedy allocation, independent MILP, risk objectives, and sequential policies are compared. Infeasible robust constraints are outcomes, not program errors.

## Public demand snapshots

| Panel | Counted requests | Groups | Days |
|---|---:|---:|---:|
| Madrid 2024 social service requests | 95,401 | 21 centre districts | 366 |
| NYC 311 2024 municipal service requests | 3,454,959 | 5 boroughs | 366 |

Madrid source contained 95,483 rows; 82 excluded, 2,458 absent day/group cells filled with zero recorded requests. No individual demographics retained. NYC counts are a public municipal-service proxy, not welfare cases. Both panels split chronologically: training Jan 1–Aug 6; validation Aug 7–Oct 18 (reserved, no tuning); test Oct 19–Dec 31. Capacity is hypothetical and chosen from training demand, not actual staffing.

## Static allocation: illustrative test results

| Dataset / daily capacity | Method | Utilization | Worst group coverage |
|---|---|---:|---:|
| Madrid / 213 | Greedy, no equity constraint | 55.63% | 7.75% |
| Madrid / 213 | Expected equity constraint | 55.75% | 21.74% |
| Madrid / 213 | Scenario-robust equity constraint | infeasible | infeasible |
| NYC / 5034 | Proportional | 99.96% | 40.41% |
| NYC / 5034 | Scenario-robust equity constraint | 99.95% | 45.98% |

Worst group coverage is the minimum ratio of served to requests aggregated over held-out days. The threshold is 30% in training, not a promise of held-out coverage. Madrid's zero-demand days create primary worst-served objective ties; the corrected lexicographic policy maximizes expected served subject to maximizing worst-day served.

## Sequential allocation: illustrative test results

| Panel / daily capacity | Policy | Utilization | Mean ex-post minimum daily fill |
|---|---|---:|---:|
| Synthetic shift / 110 | FCFS | 97.10% | 20.70% |
| Synthetic shift / 110 | Projected proportional | 95.64% | 46.35% |
| NYC / 7323 | FCFS | 99.69% | 14.92% |
| NYC / 7323 | Projected proportional | 99.30% | 65.35% |
| Madrid / 213 | FCFS | 62.31% | 38.57% |
| Madrid / 213 | Projected proportional | 61.70% | 34.47% |

Daily minimum fill averages each day's minimum served fraction among positive-demand groups. Unlike worst aggregate group coverage, this measures within-day equity. The sequential policy does not universally outperform FCFS: Madrid shows a deterioration under this metric. Ordering is simulated, not observed. No claim of statistical significance or general superiority is supported by these examples. The experiments do not measure actual service delivered or validate institutional deployment.

## Reproducible outputs

- [Madrid metrics](../results/madrid/metrics.csv), [Madrid frontier](../results/madrid/frontier.png)
- [NYC metrics](../results/nyc/metrics.csv), [NYC frontier](../results/nyc/frontier.png)
- [Synthetic metrics](../results/synthetic/metrics.csv)
- [Online Madrid](../results/online_madrid.json), [Online NYC](../results/online_nyc.json), [Online synthetic](../results/online_synthetic.json)
- [Acquisition metadata](../data/processed/acquisition_status.json)

## Next research question

Can forecast improvements and calibrated daily scenario sets improve Pareto performance relative to static baselines, under temporal distribution shift? Multi-year rolling backtests, block bootstrap and explicit sensitivity to zero-filled cells would be necessary before asserting robustness beyond these sample scenarios. The current experiment intentionally reserves validation, but does not yet tune forecasts or estimate causal effects.
