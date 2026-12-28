# System architecture

No web interface, dashboard or landing page exists or is planned in this repository; every
deliverable is a Python library, a CLI entry point, a reproducible script, or a committed
results artifact (CSV/JSON/Parquet/PNG). This document describes the as-built system; the
earlier planning notes in `docs/` (written before `welfare/optimization/`, `welfare/fairness.py`,
`welfare/simulation/`, `welfare/database/`, `welfare/kpis.py`, `welfare/forecasting.py` and
`welfare/evaluation/` existed) are kept for their intellectual-honesty value as a historical
record of the original proposal, not as current documentation.

## Layered data flow

```
data/raw/        (gitignored; regenerated on demand)
      |  welfare/acquire.py, welfare/acquire_peru.py   -- HTTP download + checksum + provenance
      v
data/processed/  (committed: derived CSV/JSON, *_provenance.json)
data/metadata/   (committed: acquisition status, per-source provenance JSON)
      |  welfare/database/build.py                     -- migrate + ETL into DuckDB
      v
data/curated/welfare.duckdb   (gitignored build artifact; regenerate with `python -m welfare.database.build --fresh`)
      |
      +-- welfare/kpis.py            -- SQL-driven KPI engine, writes institutional_kpis + results/kpis/*
      +-- welfare/forecasting.py     -- per-series backtests
      +-- experiments/datasets.py    -- loads (scenarios x groups) demand matrices for the optimization/fairness/evaluation layer
      v
welfare/model.py, welfare/optimization/*, welfare/fairness.py, welfare/online.py,
welfare/simulation/queueing.py, welfare/evaluation/*
      |
      v
results/   (committed: metrics, frontiers, KPI exports, experiment JSON)
```

## Module layout (as built)

```text
welfare/
  data.py                  # synthetic demand generator + Madrid/NYC panel loader/splitter
  synthetic.py             # SyntheticBundle: request/workflow/outcome rows for the DuckDB warehouse
  acquire.py               # Madrid + NYC Open Data acquisition
  acquire_peru.py           # INEI poverty annex + MEF SIAF budget-execution acquisition
  database/
    migrations/0001_init.sql  # relational schema (see DATA_DICTIONARY.md)
    build.py                  # migrate + bulk-load all five sources into DuckDB
  kpis.py                  # 11 named institutional KPIs, SQL over the curated warehouse
  forecasting.py           # 9 forecasting methods + rolling-origin backtest + MAE/RMSE
  model.py                 # deterministic/scenario MILP core (mean, worst, CVaR objectives)
  optimization/
    stochastic.py          # SAA Monte Carlo evaluation, marginal + joint chance constraints
    robust.py               # Bertsimas-Sim budgeted (Gamma) robust optimization
    dro.py                   # Wasserstein distributionally robust optimization
    multiobjective.py        # epsilon-constraint + weighted-sum Pareto frontiers
  fairness.py              # leximin progressive filling, price of fairness, strategy comparison
  online.py                 # 6 sequential allocation policies, competitive ratio / regret
  simulation/
    queueing.py              # SimPy M/M/1, M/M/c, M/G/c, NHPP, 5-stage administrative pipeline
  evaluation/
    bootstrap.py              # i.i.d. vs moving-block bootstrap CIs
    complexity.py             # empirical runtime/memory profiling + power-law fit
    ablation.py                # generic one-variant-at-a-time comparison harness
    stress.py                  # edge-case battery for any welfare.model-shaped solver
  metrics.py                # evaluate()/paired_ci() shared metric + significance helpers
  benchmark.py              # CLI: runs the full static-allocation benchmark end to end
experiments/
  datasets.py               # dataset-name -> (scenarios x groups) matrix dispatch
  run_experiment.py         # YAML-config-driven experiment runner (see EXPERIMENTAL_METHODOLOGY.md)
configs/experiments/*.yaml  # six example experiment configs
tests/                      # one test file per module, unittest, brute-force cross-checks throughout
research-papers/            # bibliography (22 entries) + focused literature track + licensed PDFs
results/                    # committed experiment/benchmark outputs
```

## Technology choices and justification

| Layer | Tool | Why this and not something heavier |
|---|---|---|
| Numerics | NumPy, SciPy | `scipy.optimize.milp` wraps HiGHS, a production MILP solver, with no external solver install required |
| Relational storage | DuckDB | Embedded, columnar, zero-server analytical database; vectorized bulk `INSERT ... SELECT FROM registered_df` is ~100x faster than row-by-row `executemany` for this warehouse's scale (seconds, not minutes) |
| Discrete-event simulation | SimPy | Standard, lightweight Python DES library (Zinoviev, 2024, bibliography #10) |
| Time series | `statsmodels` (SARIMA), scikit-learn (GBM, Poisson/NB GLM) | No neural network: these series are short (hundreds of points) and low-dimensional; a deep model would be undertrained, not a capability upgrade |
| Config | YAML (`pyyaml`) | Human-editable, diffable experiment specs; no bespoke DSL |
| Tests | `unittest` | Matches this repository's existing style; no pytest-only features used, so `python -m unittest discover` always works |

No Kubernetes, Airflow, Grafana, React, remote database, GPU, or web framework is installed or
required — every artifact in `results/` is produced by a one-shot CLI invocation documented in
`REPRODUCIBILITY.md`.

## Provenance and synthetic/real separation (cross-cutting design rule)

Every fact table in the DuckDB schema carries an `is_synthetic` boolean and, where the row can
originate from more than one acquisition run, a `source_dataset` string (see
`DATA_DICTIONARY.md`). No query against the warehouse can silently blend observed and generated
rows without an explicit `is_synthetic` filter being dropped — this is enforced at the schema
level, not just by convention in application code.
