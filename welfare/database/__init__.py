"""Institutional data model: DuckDB schema, migrations and layered ETL.

Layers: data/raw (as downloaded) -> data/cleaned (typed, validated) ->
data/curated (this DuckDB file: joined, constrained, query-ready) -> analytics
(views and welfare.kpis/welfare.forecasting read from here).
"""
from pathlib import Path
import duckdb

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
DEFAULT_DB_PATH = Path("data/curated/welfare.duckdb")


def connect(db_path=DEFAULT_DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path))


def migrate(con):
    """Apply every migration in filename order. Idempotent (CREATE ... IF NOT EXISTS)."""
    applied = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        con.execute(path.read_text(encoding="utf-8"))
        applied.append(path.name)
    return applied
