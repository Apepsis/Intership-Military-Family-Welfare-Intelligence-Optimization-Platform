# Reproducibility

Every result in `results/` and `results/experiments/` can be regenerated from a clean checkout
with the commands below. No step requires network access except the two acquisition commands
(§2), which are optional — `data/processed/` and `data/metadata/` already hold the committed
output of a successful run.

## 0. Environment

- Python 3.11+ (developed and tested on 3.13).
- `python -m pip install -r requirements.txt` installs: NumPy, SciPy (HiGHS MILP backend,
  bundled — no external solver install), pandas, DuckDB, SimPy, statsmodels, scikit-learn,
  matplotlib, pyyaml.
- No GPU, no external database server, no web server.

## 1. Tests

```bash
python -m unittest discover -s tests -v
```

All test files use plain `unittest` (no pytest-only features), so this always works; `python -m
pytest tests/ -q` also works and is what CI runs. 139 tests pass at the time of writing (see
`LIMITATIONS.md` for what is and is not covered).

## 2. Data acquisition (optional — committed outputs already present)

```bash
python -m welfare.acquire --source all        # Madrid + NYC -> data/processed/{madrid,nyc}_2024_daily.csv
python -m welfare.acquire_peru --source all    # INEI + MEF  -> data/processed/, data/metadata/
```

Each writes a `*_provenance.json` with retrieval timestamp, license and checksums (see
`DATASET_CARD.md`). Raw downloads land in `data/raw/` (gitignored); re-running is idempotent and
overwrites the same `data/processed/`/`data/metadata/` files with fresh provenance.

## 3. Build the institutional data warehouse

```bash
python -m welfare.database.build --fresh
```

Runs `welfare/database/migrations/0001_init.sql`, then loads all five sources (real:
`regional_statistics` from INEI, `budget_allocations` from MEF; synthetic: everything else, via
`welfare/synthetic.py`) into `data/curated/welfare.duckdb` (gitignored — a regenerable build
artifact, not a source of truth). Deterministic given the committed `data/processed/` inputs and
a fixed seed passed to `load_synthetic()`.

## 4. KPI engine

```bash
python -m welfare.kpis --db data/curated/welfare.duckdb --out results/kpis
```

Writes `institutional_kpis.{csv,json,parquet}` under `results/kpis/` and persists the same rows
into the warehouse's `institutional_kpis` table.

## 5. Demand forecasting comparison

```bash
python -m welfare.forecasting --panel data/processed/madrid_2024_daily.csv --min-train 90 --step 14
python -m welfare.forecasting --panel data/processed/nyc_2024_daily.csv --min-train 90 --step 14
```

Writes `results/forecasting/<panel>_forecast_comparison.json` — nine methods x every group in the
panel, each under an identical rolling-origin backtest (see `EXPERIMENTAL_METHODOLOGY.md`).

## 6. Static allocation benchmark

```bash
python -m welfare.benchmark --quick --seeds 2 --out results/synthetic_quick
python -m welfare.benchmark --seeds 5 --out results/synthetic
python -m welfare.benchmark --panel data/processed/madrid_2024_daily.csv --out results/madrid
python -m welfare.benchmark --panel data/processed/nyc_2024_daily.csv --out results/nyc
```

## 7. Online / sequential allocation

```bash
python -m welfare.online --out results/online_synthetic.json
python -m welfare.online --panel data/processed/madrid_2024_daily.csv --out results/online_madrid.json
python -m welfare.online --panel data/processed/nyc_2024_daily.csv --out results/online_nyc.json
```

## 8. YAML-driven experiments (stochastic/robust/DRO/fairness/stress/bootstrap)

```bash
for cfg in configs/experiments/*.yaml; do python -m experiments.run_experiment "$cfg"; done
```

Each writes `results/experiments/<name>.json`, echoing its own config for provenance (see
`experiments/run_experiment.py`). Re-running any one of them with the same config reproduces the
same output exactly (seeded; checked in `tests/test_experiments.py`).

## 9. Queueing simulation

```python
from welfare.simulation.queueing import mm1, mmc, administrative_pipeline
mm1(arrival_rate=4.0, service_rate=5.0, sim_time=50_000, warmup=500, seed=0)
administrative_pipeline(arrival_rate=1.0, stage_service_rates=[2,2,2,2,2], stage_servers=[1]*5,
                         sim_time=30_000, warmup=500, seed=0)
```

No committed CLI entry point for this module (it is exercised directly in
`tests/test_queueing.py`); the snippet above reproduces the numbers checked there.

## Versions, hardware and logging

Package versions are pinned in `requirements.txt`. Every `welfare.model.Solution` and every
experiment-runner JSON output logs solver status, runtime (`seconds`), and (for MILP solves) the
HiGHS MIP gap — see `DATA_DICTIONARY.md`'s `optimization_results` table and
`EXPERIMENTAL_METHODOLOGY.md`. CI runs the full test suite on every push (see the Actions run
linked from `BENCHMARK_RESULTS.md`).

## What "reproducible" means here

Every stochastic step takes an explicit seed and nothing in this pipeline reads wall-clock time,
process ID, or any other non-deterministic input as a modeling input (wall-clock timers are used
only to *report* `seconds`/`solve_seconds`, never to seed anything). Re-running any command above
against an unchanged `data/processed/`/`data/curated/` state reproduces the same numbers to
floating-point precision, with two documented exceptions: (a) HiGHS's MILP solve time is
hardware-dependent (the *solution* is deterministic given a fixed `time_limit`, the wall-clock
`seconds` is not); (b) the live acquisition commands in §2 pull from external APIs whose
underlying data can change between runs (MEF's SIAF table is a live execution ledger) — the
*provenance* of what was retrieved is always recorded, never silently assumed unchanged.
