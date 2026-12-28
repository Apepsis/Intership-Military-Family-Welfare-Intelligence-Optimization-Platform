"""Load a (scenarios x groups) integer demand matrix from one of this
project's three kinds of data source, by a single name, for the YAML-driven
experiment runner: 'synthetic' (fully parametrized, welfare.data.synthetic),
'peru_db' (REAL regional demand-volume shape from the curated DuckDB's
demand_scenarios table, for ONE synthetic service program -- see the loud
caveat below), or 'madrid'/'nyc' (the two international benchmark panels).

IMPORTANT caveat on 'peru_db': the demand_scenarios table it reads from holds
SYNTHETIC request volumes (see welfare/synthetic.py and
PERUVIAN_INSTITUTIONAL_CONTEXT.md) -- there is no confirmed real
military-family-specific demand series to load. What IS real in this path is
the DEPARTMENT SET and the INEI poverty-based department WEIGHTING the
synthetic generator used, carried through regional_statistics. Naming this
source 'peru_db' refers to it being Peru-context-shaped synthetic data drawn
from the curated warehouse (as opposed to the generic, context-free
'synthetic' source), never to it being real demand data.
"""
from pathlib import Path

import numpy as np

from welfare.data import synthetic, load_panel
from welfare.database import connect, DEFAULT_DB_PATH


def load_dataset(source, params=None):
    params = params or {}
    if source == "synthetic":
        return synthetic(n=params.get("n", 120), seed=params.get("seed", 0),
                          regime=params.get("regime", "poisson"), groups=params.get("groups", 6))
    if source in ("madrid", "nyc"):
        path = params.get("path") or Path(f"data/processed/{source}_2024_daily.csv")
        _, _, panel = load_panel(path)
        return panel
    if source == "peru_db":
        db_path = params.get("db_path", DEFAULT_DB_PATH)
        if not Path(db_path).exists():
            raise FileNotFoundError(f"{db_path} not found -- run `python -m welfare.database.build` first")
        con = connect(db_path)
        program_id = params.get("program_id", 1)
        df = con.execute(
            "SELECT period, department, SUM(demand_units) AS demand_units "
            "FROM demand_scenarios WHERE program_id = ? GROUP BY period, department ORDER BY period, department",
            [program_id],
        ).df()
        con.close()
        pivot = df.pivot(index="period", columns="department", values="demand_units").fillna(0)
        return pivot.to_numpy(dtype=int)
    raise ValueError(f"unknown dataset source: {source}")
