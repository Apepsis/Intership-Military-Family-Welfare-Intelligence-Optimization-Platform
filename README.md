# Peruvian Military Family Welfare Intelligence & Optimization Platform

Research prototype applying operations research, stochastic/robust/distributionally-robust
optimization, statistical demand forecasting, discrete-event queueing simulation, and
algorithmic fairness to **administrative welfare services for military families** — housing
assignment, educational agreements, and welfare-budget execution. No military operations,
intelligence, personnel-location, or clinical decision-making. No web interface, dashboard, or
landing page: every deliverable is a Python library, a CLI, or a committed, reproducible result
under `results/`. Start with [`TECHNICAL_REPORT.md`](TECHNICAL_REPORT.md) for the full picture.

## Scope and institutional context

This repository never presents a research construct as a confirmed institutional fact. Every
institutional claim is marked **[confirmed]** (traceable to an official source) or **[proposal]**
(a research scaffold) in [`PERUVIAN_INSTITUTIONAL_CONTEXT.md`](PERUVIAN_INSTITUTIONAL_CONTEXT.md)
(incluye resumen en español). No real beneficiary, case, or personnel data appears anywhere in
this repository — see [`PRIVACY_AND_ETHICS.md`](PRIVACY_AND_ETHICS.md).

## Documentation suite

| Document | Covers |
|---|---|
| [`TECHNICAL_REPORT.md`](TECHNICAL_REPORT.md) | Executive summary; start here |
| [`PERUVIAN_INSTITUTIONAL_CONTEXT.md`](PERUVIAN_INSTITUTIONAL_CONTEXT.md) | Confirmed vs. proposed institutional facts; Spanish summary |
| [`SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md) | Module layout, data flow, tech-stack justification |
| [`MATHEMATICAL_FORMULATION.md`](MATHEMATICAL_FORMULATION.md) | Every model's formal statement + where it's verified |
| [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md) | Relational schema (DuckDB), every table/column/constraint |
| [`DATASET_CARD.md`](DATASET_CARD.md) | Full provenance, license, checksum for every dataset |
| [`EXPERIMENTAL_METHODOLOGY.md`](EXPERIMENTAL_METHODOLOGY.md) | Seeds, cross-validation, ablations, stress tests, bootstrap |
| [`BENCHMARK_RESULTS.md`](BENCHMARK_RESULTS.md) | Every reported result, favorable and unfavorable, with sources |
| [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) | Exact commands to regenerate every result from a clean checkout |
| [`LIMITATIONS.md`](LIMITATIONS.md) | What this project does not claim |
| [`PRIVACY_AND_ETHICS.md`](PRIVACY_AND_ETHICS.md) | Ley 29733, data minimization, no-PII, human-review-central |
| [`research-papers/README.md`](research-papers/README.md) | 22-paper bibliography and reading order |

Earlier planning notes (`docs/architecture.md`, `docs/experiments.md`, `docs/implementation.md`,
`docs/findings.md`, `docs/online-allocation.md`) predate most of the modules above and are kept
for their intellectual-honesty value as a historical record, not as current documentation.

## Quickstart

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m welfare.database.build --fresh
python -m welfare.kpis --db data/curated/welfare.duckdb --out results/kpis
python -m welfare.benchmark --quick --seeds 2
for cfg in configs/experiments/*.yaml; do python -m experiments.run_experiment "$cfg"; done
```

See [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) for the full command set, including data
acquisition, forecasting, and online-allocation benchmarks.

Results are experimental and reported with their solver status and provenance; read
[`BENCHMARK_RESULTS.md`](BENCHMARK_RESULTS.md) and [`LIMITATIONS.md`](LIMITATIONS.md) before
interpreting any number in `results/`.
