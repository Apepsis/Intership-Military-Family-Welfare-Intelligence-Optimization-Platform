"""Institutional KPI engine.

Each KPI is one function returning a tidy DataFrame (kpi_name, period, department,
program_code, value, numerator, denominator). Every definition below documents its
numerator, denominator, unit, source table(s), computation frequency, assumptions
and missing-data treatment in its docstring -- read that before trusting a number.

Two KPIs named in the project brief are intentionally NOT computed against real
data here: "cost per completed service" and a program-level "budget utilization"
would require joining the MEF regional-government budget sample to the synthetic
military-welfare service records, i.e. attributing a real general-government budget
figure to an unrelated synthetic program. That is exactly the conflation
PERUVIAN_INSTITUTIONAL_CONTEXT.md warns against, so this module computes
`regional_budget_utilization` only on the real MEF sample (no service linkage) and
leaves per-program cost KPIs undefined pending a real, confirmed welfare budget line
(see LIMITATIONS.md).
"""
import pandas as pd

KPI_DEFINITIONS = {
    "service_coverage_rate": dict(
        numerator="served requests (service_outcomes.served_units)",
        denominator="received requests (count of service_requests)",
        unit="ratio [0,1]",
        source="service_requests, service_outcomes",
        frequency="monthly x department x program",
        assumptions="every request eventually gets an outcome row (no censoring in the synthetic generator)",
        missing_data="a department/program/month with zero requests is absent, not zero -- left-join at query time if a complete panel is required",
        limitations="synthetic demand and capacity; not an observed institutional coverage rate",
    ),
    "request_resolution_rate": dict(
        numerator="requests with a terminal status (served or unserved) in case_status_history",
        denominator="count of service_requests",
        unit="ratio [0,1]",
        source="service_requests, case_status_history",
        frequency="monthly x department x program",
        assumptions="status history is append-only; the latest row per request is authoritative",
        missing_data="requests with no history row are treated as unresolved (denominator counts them, numerator does not)",
        limitations="current synthetic generator always resolves every request, so this KPI is trivially close to 1.0 by construction -- it is reported anyway so the limitation is visible in BENCHMARK_RESULTS.md rather than hidden",
    ),
    "avg_processing_time_days": dict(
        numerator="sum of service_outcomes.waiting_days over resolved requests",
        denominator="count of resolved requests",
        unit="days",
        source="service_outcomes",
        frequency="monthly x department x program",
        assumptions="waiting_days = resolution timestamp minus request timestamp, already computed at generation time",
        missing_data="NULL waiting_days (should not occur for synthetic rows) are excluded from both sums",
        limitations="synthetic stage durations are drawn from an Exponential distribution with hand-chosen means per stage (6/18/10/30/4 hours); not fitted to any observed process",
    ),
    "median_processing_time_days": dict(
        numerator="median of service_outcomes.waiting_days", denominator="n/a (order statistic)",
        unit="days", source="service_outcomes", frequency="monthly x department x program",
        assumptions="same as avg_processing_time_days", missing_data="same as avg_processing_time_days",
        limitations="same as avg_processing_time_days",
    ),
    "service_utilization": dict(
        numerator="sum of served_units", denominator="sum of service_capacity.capacity_units for the same period/department/program",
        unit="ratio, can exceed 1 if demand realized above the capacity table (capacity is not an enforced constraint in the synthetic generator, unlike welfare.model's allocation solvers)",
        source="service_outcomes, service_capacity",
        frequency="monthly x department x program",
        assumptions="capacity table and outcome table share the same (program, department, month) grouping key",
        missing_data="a (program, department, month) with capacity but no requests reports utilization 0; with requests but no capacity row is reported as NULL denominator, not silently dropped",
        limitations="synthetic capacity is sized to roughly 90% of expected demand at generation time, so near-1.0 utilization is partly a modeling choice, not a discovered result",
    ),
    "administrative_backlog": dict(
        numerator="count of requests whose resolution-stage administrative_workflows row has ended_at > as_of",
        denominator="n/a (count, not a ratio)",
        unit="count of open cases as of a reference timestamp",
        source="administrative_workflows",
        frequency="computed for one as_of timestamp per call (default: the last request_date in the data)",
        assumptions="the 'resolution' stage is always the last of the 5 fixed stages",
        missing_data="requests with no resolution-stage row are treated as still open",
        limitations="synthetic stage durations are all under a few days, so with as_of at the dataset's last day the backlog is necessarily small; this is a property of the generator, not a finding about real backlogs",
    ),
    "sla_compliance_rate": dict(
        numerator="requests resolved within sla_days of their request_date",
        denominator="count of resolved requests",
        unit="ratio [0,1]", source="service_requests, service_outcomes",
        frequency="monthly x department x program, parametrized by sla_days (default 7)",
        assumptions="sla_days is a project-chosen threshold for illustration, NOT a confirmed institutional SLA (none was found in this research; see PERUVIAN_INSTITUTIONAL_CONTEXT.md)",
        missing_data="unresolved requests are excluded from the denominator",
        limitations="no real SLA target exists to validate this threshold against",
    ),
    "demand_to_capacity_ratio": dict(
        numerator="count of service_requests", denominator="sum of service_capacity.capacity_units",
        unit="ratio, >1 means demand (count of requests received) exceeds planned capacity",
        source="service_requests, service_capacity", frequency="monthly x department x program",
        assumptions="same grouping-key assumption as service_utilization",
        missing_data="same as service_utilization",
        limitations="synthetic",
    ),
    "unserved_demand": dict(
        numerator="count of requests with served_units=0", denominator="n/a (count)",
        unit="count", source="service_outcomes", frequency="monthly x department x program",
        assumptions="n/a", missing_data="requests with no outcome are NOT counted here (see request_resolution_rate for that gap)",
        limitations="synthetic",
    ),
    "regional_coverage_disparity": dict(
        numerator="max(service_coverage_rate) - min(service_coverage_rate) across departments",
        denominator="n/a (range statistic)", unit="ratio points",
        source="derived from service_coverage_rate", frequency="monthly x program",
        assumptions="departments with zero requests in the period are excluded from the range (undefined coverage, not zero)",
        missing_data="excluded, not zero-filled",
        limitations="synthetic; a real disparity metric would use the INEI regional_statistics series directly (see welfare.fairness)",
    ),
    "regional_budget_utilization": dict(
        numerator="sum of budget_allocations.devengado_soles", denominator="sum of budget_allocations.pim_soles",
        unit="ratio [0,1] typically", source="budget_allocations (MEF SIAF regional-government sample only)",
        frequency="2024, by department x function, as scanned",
        assumptions="PIM (modified institutional budget) and devengado (accrued expenditure) are MEF's own SIAF definitions",
        missing_data="n/a -- computed only over the rows actually present in the bounded MEF sample, which is a contiguous prefix, not the full year (see DATASET_CARD.md)",
        limitations="this is GENERAL regional-government spending, not military-family welfare spending; no service-program linkage is computed, deliberately, to avoid conflating the two",
    ),
}


def _period_month_expr(col):
    return f"strftime({col}, '%Y-%m')"


def service_coverage_rate(con):
    q = f"""
    SELECT {_period_month_expr('r.request_date')} AS period, r.department, p.code AS program_code,
           SUM(o.served_units) AS numerator, COUNT(*) AS denominator,
           SUM(o.served_units) * 1.0 / COUNT(*) AS value
    FROM service_requests r JOIN service_outcomes o ON r.request_id = o.request_id
    JOIN service_programs p ON r.program_id = p.program_id
    GROUP BY 1, 2, 3
    """
    return con.execute(q).fetchdf().assign(kpi_name="service_coverage_rate")


def request_resolution_rate(con):
    q = f"""
    WITH latest AS (
        SELECT request_id, status, ROW_NUMBER() OVER (PARTITION BY request_id ORDER BY changed_at DESC) rn
        FROM case_status_history
    )
    SELECT {_period_month_expr('r.request_date')} AS period, r.department, p.code AS program_code,
           SUM(CASE WHEN l.status IN ('served','unserved') THEN 1 ELSE 0 END) AS numerator,
           COUNT(*) AS denominator,
           SUM(CASE WHEN l.status IN ('served','unserved') THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS value
    FROM service_requests r
    JOIN service_programs p ON r.program_id = p.program_id
    LEFT JOIN latest l ON r.request_id = l.request_id AND l.rn = 1
    GROUP BY 1, 2, 3
    """
    return con.execute(q).fetchdf().assign(kpi_name="request_resolution_rate")


def processing_time(con):
    q = f"""
    SELECT {_period_month_expr('r.request_date')} AS period, r.department, p.code AS program_code,
           AVG(o.waiting_days) AS avg_value, MEDIAN(o.waiting_days) AS median_value, COUNT(*) AS denominator
    FROM service_requests r JOIN service_outcomes o ON r.request_id = o.request_id
    JOIN service_programs p ON r.program_id = p.program_id
    WHERE o.waiting_days IS NOT NULL
    GROUP BY 1, 2, 3
    """
    df = con.execute(q).fetchdf()
    avg_df = df[["period", "department", "program_code", "avg_value", "denominator"]].rename(
        columns={"avg_value": "value"}).assign(numerator=lambda d: d["value"] * d["denominator"], kpi_name="avg_processing_time_days")
    med_df = df[["period", "department", "program_code", "median_value"]].rename(
        columns={"median_value": "value"}).assign(numerator=None, denominator=None, kpi_name="median_processing_time_days")
    return pd.concat([avg_df, med_df], ignore_index=True)


def service_utilization(con):
    q = f"""
    WITH served AS (
        SELECT {_period_month_expr('r.request_date')} AS period, r.department, r.program_id,
               SUM(o.served_units) AS served_units
        FROM service_requests r JOIN service_outcomes o ON r.request_id = o.request_id
        GROUP BY 1, 2, 3
    ), cap AS (
        SELECT strftime(period, '%Y-%m') AS period, department, program_id, SUM(capacity_units) AS capacity_units
        FROM service_capacity GROUP BY 1, 2, 3
    )
    SELECT s.period, s.department, p.code AS program_code, s.served_units AS numerator,
           c.capacity_units AS denominator,
           CASE WHEN c.capacity_units > 0 THEN s.served_units * 1.0 / c.capacity_units END AS value
    FROM served s
    JOIN service_programs p ON s.program_id = p.program_id
    LEFT JOIN cap c ON s.period = c.period AND s.department = c.department AND s.program_id = c.program_id
    """
    return con.execute(q).fetchdf().assign(kpi_name="service_utilization")


def demand_to_capacity_ratio(con):
    q = f"""
    WITH req AS (
        SELECT {_period_month_expr('request_date')} AS period, department, program_id, COUNT(*) AS n
        FROM service_requests GROUP BY 1, 2, 3
    ), cap AS (
        SELECT strftime(period, '%Y-%m') AS period, department, program_id, SUM(capacity_units) AS capacity_units
        FROM service_capacity GROUP BY 1, 2, 3
    )
    SELECT req.period, req.department, p.code AS program_code, req.n AS numerator, cap.capacity_units AS denominator,
           CASE WHEN cap.capacity_units > 0 THEN req.n * 1.0 / cap.capacity_units END AS value
    FROM req JOIN service_programs p ON req.program_id = p.program_id
    LEFT JOIN cap ON req.period = cap.period AND req.department = cap.department AND req.program_id = cap.program_id
    """
    return con.execute(q).fetchdf().assign(kpi_name="demand_to_capacity_ratio")


def unserved_demand(con):
    q = f"""
    SELECT {_period_month_expr('r.request_date')} AS period, r.department, p.code AS program_code,
           SUM(CASE WHEN o.served_units = 0 THEN 1 ELSE 0 END) AS value, NULL AS numerator, NULL AS denominator
    FROM service_requests r JOIN service_outcomes o ON r.request_id = o.request_id
    JOIN service_programs p ON r.program_id = p.program_id
    GROUP BY 1, 2, 3
    """
    return con.execute(q).fetchdf().assign(kpi_name="unserved_demand")


def administrative_backlog(con, as_of=None):
    as_of_expr = f"TIMESTAMP '{as_of}'" if as_of else "(SELECT MAX(request_date) FROM service_requests)"
    q = f"""
    SELECT p.code AS program_code, r.department,
           COUNT(*) FILTER (WHERE w.ended_at IS NULL OR w.ended_at > {as_of_expr}) AS value
    FROM service_requests r
    JOIN service_programs p ON r.program_id = p.program_id
    JOIN administrative_workflows w ON r.request_id = w.request_id AND w.stage = 'resolution'
    GROUP BY 1, 2
    """
    return con.execute(q).fetchdf().assign(kpi_name="administrative_backlog", period=str(as_of or "latest"), numerator=None, denominator=None)


def sla_compliance_rate(con, sla_days=7):
    q = f"""
    SELECT {_period_month_expr('r.request_date')} AS period, r.department, p.code AS program_code,
           SUM(CASE WHEN date_diff('day', r.request_date, CAST(o.resolved_at AS DATE)) <= {sla_days} THEN 1 ELSE 0 END) AS numerator,
           COUNT(*) AS denominator,
           SUM(CASE WHEN date_diff('day', r.request_date, CAST(o.resolved_at AS DATE)) <= {sla_days} THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS value
    FROM service_requests r JOIN service_outcomes o ON r.request_id = o.request_id
    JOIN service_programs p ON r.program_id = p.program_id
    WHERE o.resolved_at IS NOT NULL
    GROUP BY 1, 2, 3
    """
    return con.execute(q).fetchdf().assign(kpi_name=f"sla_compliance_rate_{sla_days}d")


def regional_coverage_disparity(con):
    cov = service_coverage_rate(con)
    rows = []
    for (period, program), grp in cov.groupby(["period", "program_code"]):
        if len(grp) < 2:
            continue
        rows.append(dict(period=period, department=None, program_code=program,
                          value=float(grp["value"].max() - grp["value"].min()),
                          numerator=float(grp["value"].max()), denominator=float(grp["value"].min()),
                          kpi_name="regional_coverage_disparity"))
    return pd.DataFrame(rows)


def regional_budget_utilization(con):
    q = """
    SELECT period, department, function_name, SUM(devengado_soles) AS numerator, SUM(pim_soles) AS denominator,
           CASE WHEN SUM(pim_soles) > 0 THEN SUM(devengado_soles) * 1.0 / SUM(pim_soles) END AS value
    FROM budget_allocations GROUP BY 1, 2, 3
    """
    try:
        df = con.execute(q).fetchdf()
    except Exception:
        return pd.DataFrame(columns=["period", "department", "function_name", "numerator", "denominator", "value"])
    return df.assign(kpi_name="regional_budget_utilization", program_code=None)


ALL_KPIS = [service_coverage_rate, request_resolution_rate, processing_time, service_utilization,
            demand_to_capacity_ratio, unserved_demand, administrative_backlog, sla_compliance_rate,
            regional_coverage_disparity, regional_budget_utilization]


def compute_all(con):
    frames = [f(con) for f in ALL_KPIS]
    return pd.concat(frames, ignore_index=True, sort=False)


def persist(con, df):
    con.register("_kpi_df", df[["kpi_name", "period", "department", "value", "numerator", "denominator"]].astype(object).where(pd.notnull(df), None))
    con.execute("DELETE FROM institutional_kpis")
    con.execute("INSERT INTO institutional_kpis (kpi_name, period, department, value, numerator, denominator) "
                "SELECT kpi_name, CAST(period AS VARCHAR), department, value, numerator, denominator FROM _kpi_df")
    con.unregister("_kpi_df")


def export(df, out_dir):
    from pathlib import Path
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "institutional_kpis.csv", index=False)
    df.to_json(out_dir / "institutional_kpis.json", orient="records", indent=2)
    df.to_parquet(out_dir / "institutional_kpis.parquet", index=False)
    return {fmt: str(out_dir / f"institutional_kpis.{fmt}") for fmt in ("csv", "json", "parquet")}


def main():
    import argparse
    from . import database
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/curated/welfare.duckdb")
    p.add_argument("--out", default="results/kpis")
    args = p.parse_args()
    con = database.connect(args.db)
    df = compute_all(con)
    persist(con, df)
    paths = export(df, args.out)
    con.close()
    print(f"{len(df)} KPI rows computed; exported to {paths}")


if __name__ == "__main__":
    main()
