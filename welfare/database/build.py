"""Build the curated DuckDB from data/raw (real) + synthetic generators.

    python -m welfare.database.build --out data/curated/welfare.duckdb

Idempotent: drops and reloads tables each run (research artifact, not a production
warehouse with incremental upsert semantics -- see LIMITATIONS.md).
"""
import argparse
import csv
import json
from pathlib import Path

import pandas as pd

from .. import synthetic
from . import connect, migrate


def _bulk_insert(con, table, columns, df):
    """Vectorized insert via DuckDB's Arrow/pandas scan; avoids row-by-row executemany,
    which is orders of magnitude slower for tens/hundreds of thousands of rows."""
    df = df[columns]
    con.register("_bulk_df", df)
    con.execute(f"INSERT INTO {table} ({', '.join(columns)}) SELECT {', '.join(columns)} FROM _bulk_df")
    con.unregister("_bulk_df")


def _rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_regional_statistics(con, poverty_csv):
    rows = _rows(poverty_csv)
    df = pd.DataFrame({
        "department": [r["department"] for r in rows],
        "period": [int(r["year"]) for r in rows],
        "indicator": "monetary_poverty_incidence",
        "value": [float(r["monetary_poverty_incidence_pct"]) for r in rows],
        "unit": "percent",
        "source_dataset": "INEI_ENAHO_2015_2024",
        "is_synthetic": False,
    })
    _bulk_insert(con, "regional_statistics",
                 ["department", "period", "indicator", "value", "unit", "source_dataset", "is_synthetic"], df)
    return len(rows)


def load_budget_allocations(con, mef_agg_json):
    rows = json.loads(Path(mef_agg_json).read_text(encoding="utf-8"))
    df = pd.DataFrame({
        "department": [r["departamento_ejecutora"] or "SIN_DEPARTAMENTO" for r in rows],
        "period": [f"2024-{int(r['mes_eje']):02d}" for r in rows],
        "function_name": [r["funcion"] or "SIN_FUNCION" for r in rows],
        "pim_soles": [r["pim_soles"] for r in rows],
        "devengado_soles": [r["devengado_soles"] for r in rows],
        "girado_soles": [r["girado_soles"] for r in rows],
        "source_dataset": "MEF_SIAF_2024_regional_gov_sample",
        "source_rows": [r["source_rows"] for r in rows],
        "is_synthetic": False,
    })
    _bulk_insert(con, "budget_allocations",
                 ["department", "period", "function_name", "pim_soles", "devengado_soles", "girado_soles",
                  "source_dataset", "source_rows", "is_synthetic"], df)
    return len(rows)


def load_synthetic(con, seed, poverty_csv):
    poverty_rows = _rows(poverty_csv) if Path(poverty_csv).exists() else []
    bundle = synthetic.generate(seed=seed, poverty_rows=poverty_rows)

    con.executemany(
        "INSERT INTO beneficiary_groups (code, name, category, description) VALUES (?, ?, ?, ?)",
        [(g["code"], g["name"], g["category"], g["description"]) for g in bundle.beneficiary_groups],
    )
    con.executemany(
        "INSERT INTO service_programs (code, name, institution, branch, confirmed, description, source_citation) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(p["code"], p["name"], p["institution"], p["branch"], p["confirmed"], p["description"], p["source_citation"])
         for p in bundle.service_programs],
    )
    prog_id = dict(con.execute("SELECT code, program_id FROM service_programs").fetchall())
    group_id = dict(con.execute("SELECT code, group_id FROM beneficiary_groups").fetchall())

    cap_df = pd.DataFrame(bundle.service_capacity)
    cap_df["program_id"] = cap_df["program_code"].map(prog_id)
    _bulk_insert(con, "service_capacity", ["program_id", "department", "period", "capacity_units"], cap_df)

    req_df = pd.DataFrame(bundle.service_requests)
    req_df["program_id"] = req_df["program_code"].map(prog_id)
    req_df["group_id"] = req_df["group_code"].map(group_id)
    _bulk_insert(con, "service_requests",
                 ["request_id", "program_id", "group_id", "department", "request_date", "priority", "seed"], req_df)

    wf_df = pd.DataFrame(bundle.administrative_workflows)
    wf_df.insert(0, "stage_id", range(1, len(wf_df) + 1))
    _bulk_insert(con, "administrative_workflows",
                 ["stage_id", "request_id", "stage", "stage_order", "started_at", "ended_at"], wf_df)

    hist_df = pd.DataFrame(bundle.case_status_history)
    hist_df.insert(0, "history_id", range(1, len(hist_df) + 1))
    _bulk_insert(con, "case_status_history", ["history_id", "request_id", "status", "changed_at"], hist_df)

    out_df = pd.DataFrame(bundle.service_outcomes)
    out_df.insert(0, "outcome_id", range(1, len(out_df) + 1))
    _bulk_insert(con, "service_outcomes",
                 ["outcome_id", "request_id", "served", "resolved_at", "waiting_days", "served_units"], out_df)

    dem_df = pd.DataFrame(bundle.demand_scenarios)
    dem_df.insert(0, "scenario_id", range(1, len(dem_df) + 1))
    dem_df["program_id"] = dem_df["program_code"].map(prog_id)
    _bulk_insert(con, "demand_scenarios",
                 ["scenario_id", "program_id", "department", "period", "demand_units", "regime", "seed", "source_dataset"],
                 dem_df)

    return dict(groups=len(bundle.beneficiary_groups), programs=len(bundle.service_programs),
                capacity=len(bundle.service_capacity), requests=len(bundle.service_requests),
                workflow_stages=len(bundle.administrative_workflows), history=len(bundle.case_status_history),
                outcomes=len(bundle.service_outcomes), demand_scenarios=len(bundle.demand_scenarios))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="data/curated/welfare.duckdb")
    p.add_argument("--seed", type=int, default=20240101)
    p.add_argument("--poverty-csv", default="data/processed/inei_poverty_incidence_by_department_2015_2024.csv")
    p.add_argument("--mef-agg-json", default="data/processed/mef_siaf_2024_regional_sample.json")
    p.add_argument("--fresh", action="store_true", help="delete existing DB file before building")
    args = p.parse_args()

    if args.fresh and Path(args.out).exists():
        Path(args.out).unlink()

    con = connect(args.out)
    applied = migrate(con)
    report = {"migrations": applied}
    if Path(args.poverty_csv).exists():
        report["regional_statistics_rows"] = load_regional_statistics(con, args.poverty_csv)
    if Path(args.mef_agg_json).exists():
        report["budget_allocations_rows"] = load_budget_allocations(con, args.mef_agg_json)
    report["synthetic"] = load_synthetic(con, args.seed, args.poverty_csv)
    con.close()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
