# Implemented research benchmark

> **Superseded**: this is an early planning note, kept as a historical record. For the current, as-built system see [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md), [`MATHEMATICAL_FORMULATION.md`](../MATHEMATICAL_FORMULATION.md), [`EXPERIMENTAL_METHODOLOGY.md`](../EXPERIMENTAL_METHODOLOGY.md) and [`BENCHMARK_RESULTS.md`](../BENCHMARK_RESULTS.md) in the repository root.


The implemented first-stage question is deliberately narrow: reserve integer slots among service areas before observing demand. This is not a clinical, personnel or actual benefits decision system.

## Methods
- Equal and proportional-to-mean reservations (largest-remainder integer rounding).
- Exact marginal allocation for separable expected service count. Given integer slots and one budget, the marginal gain of slot k in a group is the empirical probability that demand is at least k. These gains are nonincreasing in k. An exchange argument gives an optimal greedy ordering: after mandatory lower bounds, if a selected marginal gain is less than an unselected next feasible gain, exchanging them increases the objective. This proof is specific to separable returns and a shared unit budget, not arbitrary assignment.
- Expected-fair integer allocation: require ratio of expected served to expected demand >= tau per nonempty group. This yields per-group minimum quotas via binary search.
- Scenario-robust-fair integer allocation: require y[g,s] >= tau*d[g,s] in all design scenarios. Exact minimal quota is ceil(tau * max_s demand[g,s]); feasibility iff sum of those quotas <= budget for this simplified setting. It is a finite-set guarantee, not a claim of distributional robustness.
- Independent SciPy/HiGHS MILP models for mean, expected fairness, scenario robust fairness, worst-case served counts and CVaR of total unmet demand. For y continuous and positive mean objective, optimal served equals min(x,d); recompute min(x,d) for all evaluation, even worst/CVaR where slack is possible.
- Paired bootstrap CI for heldout difference in served counts vs proportional. Synthetic replicates use independent seeds; in real chronological panel these iid bootstrap intervals are exploratory because temporal dependence is not accounted for. Future extension: block bootstrap.
- Frontier: scan 21 tau values and report infeasible policies, never silently relax.

## Reproduce
Using Python 3.11+:
    python -m pip install -r requirements.txt
    python -m unittest discover -s tests -v
    python -m welfare.benchmark --quick --seeds 2 --out results/synthetic_quick
    python -m welfare.benchmark --seeds 5 --out results/synthetic
    python -m welfare.acquire --source all
    python -m welfare.benchmark --panel data/processed/madrid_2024_daily.csv --out results/madrid
    python -m welfare.benchmark --panel data/processed/nyc_2024_daily.csv --out results/nyc

Outputs include per-run metrics, test/fit metrics, explicit solver status and gaps, allocations, confidence intervals, feasibility frontier and PNG. See research-papers/robust-equitable-allocation.md for literature and distinction among algorithms. Cases and simulated distributions are not actual military institution records. Fairness is a normative design choice; no real estate, financial or personnel decision recommendations.

## Scope beyond the benchmark
Online dynamic rationing with reallocation, multiple simultaneous services, causal utility estimation, distributionally robust Wasserstein ambiguity sets, and empirical policy validation remain future work. The benchmark is not a reproduction of the original papers' exact experiments and not a claim of scientific novelty.
