# Computational architecture — research specification

> **Superseded**: this is an early planning note, kept as a historical record. For the current, as-built system see [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md), [`MATHEMATICAL_FORMULATION.md`](../MATHEMATICAL_FORMULATION.md), [`EXPERIMENTAL_METHODOLOGY.md`](../EXPERIMENTAL_METHODOLOGY.md) and [`BENCHMARK_RESULTS.md`](../BENCHMARK_RESULTS.md) in the repository root.


## Scope and research question

How do transparent allocation algorithms balance efficiency, fairness and robustness when welfare-service capacity and demand are uncertain? Administrative welfare requests only; no clinical or operational military decision-making. This is a proposal, not implemented or validated software.

## Recommended core (CPU-only, no web UI)

| Layer | Selected tools | Reason |
|---|---|---|
| Inputs | CSV or Parquet, pandas, NumPy | Synthetic data, reproducible experiment tables |
| Validation | Python dataclasses + pytest | Enforce IDs, capacities, units and eligibility rules |
| Simulation | SimPy | Arrival and service events; resource capacity and queues |
| Optimization | scipy.optimize.milp (HiGHS), OR-Tools CP-SAT or MathOpt | MILP baseline, independent cross-check; CP-SAT for integer constraints |
| Metrics | NumPy, SciPy | Efficiency, unmet demand, wait distribution, fairness, uncertainty |
| Outputs | matplotlib, CSV, Jupyter | Scientific plots, tables and notebooks; no frontend |
| Optional persistence | DuckDB or SQLite | Local analytical queries without database server |
| Optional prediction | scikit-learn → XGBoost | Predict aggregate demand only if sufficient labeled historical data exists |
| Later research | PyEPO + PyTorch | SPO+ and other decision-focused methods once a valid prediction target exists |

Do not install Kubernetes, Airflow, Grafana, React, a remote database or GPU infrastructure for the first experimental version. Pin versions after testing on the target machine, keep a lockfile and log solver versions, hardware, runtime, seeds and configuration. No specific performance claims without experiments.

## Proposed module layout

```text
src/welfare/
  schema.py               # case, request, service, capacity, event
  generate.py             # reproducible synthetic scenarios
  policies/               # FIFO, priority, greedy, MILP
  simulation.py           # SimPy environment and queues
  optimization.py         # deterministic and fairness-constrained MILP
  robustness.py           # demand/capacity scenarios
  metrics.py              # per-group metrics and uncertainty
  experiments.py          # paired-seed benchmark runner
tests/                    # feasibility and deterministic small examples
configs/                  # scenario and solver settings
notebooks/                # scientific analysis only
results/                  # aggregate metrics, figures, provenance
research-papers/          # bibliography and licensed PDFs
```

## Mathematical formulation

Let x[i,j] be 1 if eligible request i receives service j, otherwise 0. Let b[i,j] be the explicit scenario-dependent utility, c[i,j] the resource consumption, C[j] the capacity, eligible[i,j] a binary policy indicator. Maximize sum(b*x), subject to sum_j x[i,j] <= 1, sum_i c[i,j]*x[i,j] <= C[j], and x[i,j] <= eligible[i,j]. This is a simplified one-service-per-request model; do not use it where beneficiaries need complementary services without extending the model.

To add fairness, define coverage rate r[g] among eligible requests in group g, with nonzero denominator. Optimize utility subject to r[g] >= t for each audited group, sweeping t across feasible values. Alternative: first maximize minimum group coverage, then maximize utility within a declared tolerance. Compare trade-offs; fairness is a normative choice and cannot be inferred from solver output. Use group labels only in authorized experiments and report aggregate metrics.

For robustness, initially evaluate fixed policies across seeded scenarios of changing arrivals, resource levels and service times. A later robust MILP can impose scenario-dependent constraints if capacity is uncertain; compare against the deterministic solution without claiming theoretical robustness from stress tests alone.

## Simulation design

Initialize capacity per administrative service; generate synthetic requests and eligible service preferences; enqueue; apply a policy at a fixed allocation interval; model processing duration; log completion, unmet demand, and waiting time. Explicitly account for unfinished/censored requests at the horizon. Use identical exogenous scenarios for all policies and separate random-number streams for arrivals, service durations and any randomized allocation.

## Sources and reference implementations

- OR-Tools CP-SAT (integer-only constraints): https://developers.google.com/optimization/cp/cp_solver
- OR-Tools MIP vs CP-SAT: https://developers.google.com/optimization/mip
- OR-Tools MathOpt solver-independent models: https://developers.google.com/optimization/math_opt
- SciPy MILP / HiGHS: https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html
- SimPy introductory research: https://arxiv.org/abs/2405.01562
- CP-SAT-LP solver: https://doi.org/10.4230/LIPIcs.CP.2023.3
- Decision-focused learning benchmark: https://github.com/PredOpt/predopt-benchmarks
- PyEPO research code: https://github.com/khalil-research/PyEPO
- PyEPO setup and solver options: https://khalil-research.github.io/PyEPO/content/install.html

A solver interface is not the research contribution; the formulation, controlled comparison, error analysis and reproducibility are.

## Privacy and responsible evaluation

Never commit real family names, identities, diagnoses, addresses, military affiliations, or raw institutional records. Use simulated or authorized de-identified data and access controls. Historical approvals are not ground-truth need; predictive labels and utility weights must be documented. Do not infer causal treatment effects from ordinary prediction. The prototype must not automatically determine real eligibility or benefits.
