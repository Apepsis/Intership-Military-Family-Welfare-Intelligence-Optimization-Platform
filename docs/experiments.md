# Experiments and eight-week roadmap

> **Superseded**: this is an early planning note, kept as a historical record. For the current, as-built system see [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md), [`MATHEMATICAL_FORMULATION.md`](../MATHEMATICAL_FORMULATION.md), [`EXPERIMENTAL_METHODOLOGY.md`](../EXPERIMENTAL_METHODOLOGY.md) and [`BENCHMARK_RESULTS.md`](../BENCHMARK_RESULTS.md) in the repository root.


## Research objective
Compare transparent policies for welfare-service allocation under limited capacity and uncertain request demand. Document assumptions and avoid claiming results prior to implementation.

## Baselines and experimental variants
1. FIFO, eligibility-filtered.
2. Rule-based priority and greedy utility-per-resource, with explicit tie breaking.
3. Deterministic MILP maximizing specified utility.
4. Fairness-constrained MILP, sweeping group minimum coverage.
5. Robust scenario-aware optimization, only after the earlier variants are verified.

## Experimental protocol
- Start with small instances where exhaustive enumeration verifies the optimizer. Include infeasible, zero-capacity, empty-group, and boundary cases.
- Generate synthetic case mixes, eligibility and service capacity. Define demand and duration distributions transparently; do not claim they describe actual military families.
- Use repeated, paired independent seeds; hold scenarios fixed between policies. Separate tuning and final evaluation.
- Test low, moderate and overloaded demand plus resource disruptions; report uncertainty intervals and sensitivity to assumptions.
- Log solver termination status, objective, best bound or gap, runtime and hardware. Do not label feasible time-limited solutions optimal.
- Report each policy's completion rate, unmet eligible demand, mean and 90th-percentile wait (plus unfinished requests), capacity utilization, utility, worst-group coverage, disparity between groups and runtime.
- Plot an efficiency/fairness frontier rather than treating one weighting as morally correct. Compare against a utility-optimal baseline; define price of fairness only when its denominator is meaningful.
- Record every scenario ID, random seed, package versions, configuration, solver options and commit hash.

## Timeline
| Week | Deliverable |
|---|---|
| 1 | Read SimPy and social-service allocation papers; define synthetic use case and questions |
| 2 | Learn linear programming, binary assignment, elementary probability and queueing |
| 3 | Implement synthetic generator, FIFO, greedy and validation tests |
| 4 | Implement SimPy; test conservation of requests and queue behavior |
| 5 | Implement deterministic MILP and verify against tiny exhaustive instances |
| 6 | Add fairness constraints and paired benchmark, plot trade-offs |
| 7 | Stress test uncertainty; add robust formulation only if time permits |
| 8 | Reproduce results, document limitations, write technical report and freeze code |

Optional later: demand forecast vs oracle, evaluate downstream regret; then compare conventional predict-then-optimize against SPO+ with PyEPO. No requirement for end-to-end AI, web deployment, or institution-wide integration.

## Acceptance criteria
Re-run a specified experiment using one documented CLI or notebook; all policies share the same scenario; every output is feasible or explicitly flags infeasibility; report both efficiency and fairness; claims are backed by saved aggregate results. Real institutional deployment is outside scope.
