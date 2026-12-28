# Limitations

A direct, non-exhaustive list. See `PERUVIAN_INSTITUTIONAL_CONTEXT.md` for the institutional
scope boundary and `PRIVACY_AND_ETHICS.md` for the data-protection boundary; this document covers
methodological and empirical limitations.

## Data

1. **No real military-family-specific demand data exists** in any source found during this
   research (`PERUVIAN_INSTITUTIONAL_CONTEXT.md` §2, `DATASET_CARD.md`). Every
   `service_requests`/`administrative_workflows`/`case_status_history`/`service_outcomes`/
   `demand_scenarios` row is synthetic. The optimization, forecasting, fairness and simulation
   results in `BENCHMARK_RESULTS.md` built on synthetic or international-benchmark demand
   (Madrid, NYC) are illustrative of the *methods*, not estimates of actual Peruvian
   military-family welfare demand.
2. **The MEF SIAF budget sample is a non-random 11.4% prefix**, not a representative sample of
   national budget execution (`DATASET_CARD.md` #2) — any aggregate computed from it
   (`regional_budget_utilization`) should be read as a benchmark on the scanned prefix, not a
   claim about the full FY2024 execution.
3. **The MEF sample contains no Defense-sector row.** `budget_allocations` is a regional-
   government spending example only; it cannot and does not support any claim about military or
   military-family-welfare budget.
4. **Madrid and NYC panels are international benchmarks, not Peruvian data**, and NYC 311 is a
   general municipal-service proxy, not specifically social services.
5. **Madrid's zero-filled cells** (2,458 of 7,686 date x district combinations) are treated as "no
   observed request," never as "zero need" — but this convention can still bias naive demand
   estimates downward on days/districts with genuinely missing records versus genuinely zero
   requests, which this project cannot distinguish from the aggregate counts alone.

## Modeling

6. **Leximin fairness can degenerate at very low budget-to-scenario ratios.** On the `peru_db`
   baseline-comparison config (budget 12 over 26 departments with substantial positive demand
   most days), leximin's progressive filling fell back to equal allocation and produced a
   worst-group ratio of 0 for every strategy, including itself — not a bug, but a case where
   there was no feasible slack for any fairness mechanism to exploit (`BENCHMARK_RESULTS.md` §2).
7. **DRO applied to the mean objective is provably degenerate** in this project's formulation:
   Wasserstein ambiguity around the shortfall objective changes the achievable value but not the
   optimal allocation (`MATHEMATICAL_FORMULATION.md` §4). This is reported, not hidden, but it
   means the DRO module's practical value here is limited to the coverage-quota formulation, not
   a general-purpose "make any objective robust" tool.
8. **Minimizing worst-case-served and maximizing worst-case-unmet are not equivalent** under
   Bertsimas-Sim budgeted robustness when per-group deviation bounds are heterogeneous
   (`welfare/optimization/robust.py`'s docstring). The module tests only the unconditionally true
   evaluation identity, not a claimed equivalence between the two objectives.
9. **The online-allocation competitive ratio/regret bound is conservative, not tight.**
   `oracle = min(total_demand, budget)` ignores per-group capacity limits, so the reported
   `competitive_ratio`/`regret` against it is a loose upper bound on how much better an optimal
   clairvoyant policy could do, not the tight adversarial bound from the online-algorithms
   literature.
10. **The administrative pipeline in `welfare/simulation/queueing.py` is a generic 5-stage
    tandem-queue pattern**, chosen to mirror the stage names already used by
    `welfare/synthetic.py` for modeling convenience — it is explicitly not a reproduction of any
    real Peruvian institution's actual administrative workflow (no such workflow was documented
    in public sources found during this research).
11. **Computational-complexity profiling is empirical, not a worst-case proof.** HiGHS's
    branch-and-bound MILP solver has no polynomial worst-case bound in general; the fitted
    power-law exponent in `welfare/evaluation/complexity.py` describes behavior at the problem
    sizes actually tried, not an asymptotic guarantee.

## Forecasting

12. **At the sizes and dynamics of the panels available here, the simplest persistence baselines
    (naive, seasonal-naive) are competitive with or better than every more sophisticated method**
    (`BENCHMARK_RESULTS.md` §7) — a genuine, reported finding, not a shortcoming of the
    comparison's design. This should not be read as evidence that SARIMA/GBM/count-regression
    methods are never useful, only that they were not useful on this project's specific daily,
    low-count, strongly weekday-seasonal series.
13. **`skill_vs_naive` is numerically unstable** when a district's naive-method MAE is near zero
    (the ratio `mae_method/mae_naive` then blows up); mean MAE/RMSE are used as the stable
    reported metric instead, and the skill score is deliberately not reported in aggregate in
    `BENCHMARK_RESULTS.md` for this reason.
14. **SARIMA did not always converge** on these short, low-count series
    (`ConvergenceWarning` observed and not suppressed during the Madrid benchmark run) — its
    reported MAE/RMSE reflect whatever the optimizer returned at non-convergence, which may
    understate how much better SARIMA could do with a better-specified order or more data.

## Statistical inference

15. **Block-bootstrap confidence intervals still depend on the chosen block length** (the
    `n^(1/3)` heuristic used by default); a poorly chosen block length under- or over-states
    temporal dependence. The comparison in `EXPERIMENTAL_METHODOLOGY.md`/`BENCHMARK_RESULTS.md`
    demonstrates the *direction* of the i.i.d.-vs-block difference robustly, not that block
    length `L=7` is optimal for every series.
16. **Bootstrap CIs on real panels (Madrid, NYC, peru_db) reflect sampling variability in the
    observed data, not model or specification uncertainty** — they say nothing about whether the
    underlying demand-generating process itself is well specified.

## Scope (repeated from `PERUVIAN_INSTITUTIONAL_CONTEXT.md`)

17. This project produces no individual-level eligibility, vulnerability, or priority score for
    any real person, and nothing in it is a deployed system. Every allocation/fairness/
    forecasting result is a planning-level, group-aggregate research artifact; human review is
    assumed to remain central to any real welfare decision, and none of this repository's outputs
    are a substitute for it.
18. The 11 named KPIs implemented (`welfare/kpis.py`) fall short of the ~13 KPIs originally
    scoped; the 11 that are implemented are each formally documented
    (`MATHEMATICAL_FORMULATION.md`, `DATA_DICTIONARY.md`) and tested, rather than padding the
    count with underspecified or redundant indicators.
