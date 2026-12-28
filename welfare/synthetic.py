"""Synthetic institutional records for the DuckDB layer.

Every row produced here is synthetic by construction (is_synthetic=True where the
column exists); it exists to exercise the KPI, forecasting, optimization and
simulation code against something shaped like administrative welfare data, not to
represent an observed Peruvian institutional process. Demand intensity is optionally
parametrized by INEI's real departmental poverty-incidence series (a documented,
methodologically defensible proxy for relative regional need), never by an invented
"vulnerability score" for any individual.
"""
from dataclasses import dataclass
from datetime import date, timedelta
import numpy as np

DEPARTMENTS = [
    "Amazonas", "Apurímac", "Arequipa", "Ayacucho", "Cajamarca", "Cusco",
    "Huancavelica", "Huánuco", "Ica", "Junín", "La Libertad", "Lambayeque",
    "Lima", "Lima Metropolitana", "Loreto", "Madre de Dios", "Moquegua",
    "Pasco", "Piura", "Prov. Const. del Callao", "Puno", "San Martín",
    "Tacna", "Tumbes", "Ucayali", "Áncash",
]

# [confirmed]-existence programs only (see PERUVIAN_INSTITUTIONAL_CONTEXT.md).
# Demand, timing and outcomes attached to them below are synthetic.
CONFIRMED_PROGRAMS = [
    dict(code="JACE_TEMP_HOUSING", name="Asignación de casa de servicio temporal (JACE/COBIENE)",
         institution="Ejército del Perú", branch="army", confirmed=True,
         description="Temporary-housing assignment requiring COBIENE approval.",
         source_citation="gob.pe/institucion/ejercito/pages/15287"),
    dict(code="JBIENE_EDU_AGREEMENTS", name="Convenios educativos (becas/medias becas)",
         institution="Ejército del Perú", branch="army", confirmed=True,
         description="Scholarship/tuition-discount agreements referenced for JBIENE.",
         source_citation="press reporting on Jefatura de Bienestar del Ejército agreements"),
    dict(code="FOVIME", name="Fondo de Vivienda Militar del Ejército",
         institution="Ejército del Perú", branch="army", confirmed=True,
         description="Housing fund under Ley 24686 / DS 003-2025-DE.",
         source_citation="DS 003-2025-DE, Reglamento de la Ley 24686"),
    dict(code="FOVIMAR", name="Fondo de Vivienda Militar de la Marina",
         institution="Marina de Guerra del Perú", branch="navy", confirmed=True,
         description="Housing fund under Ley 24686 / DS 003-2025-DE.",
         source_citation="DS 003-2025-DE, Reglamento de la Ley 24686"),
    dict(code="FOVIMFAP", name="Fondo de Vivienda Militar de la FAP",
         institution="Fuerza Aérea del Perú", branch="air_force", confirmed=True,
         description="Housing fund under Ley 24686 / DS 003-2025-DE.",
         source_citation="DS 003-2025-DE, Reglamento de la Ley 24686"),
    dict(code="MARINA_PREVISIONAL", name="Trámites previsionales (Dirección Previsional)",
         institution="Marina de Guerra del Perú", branch="navy", confirmed=True,
         description="Pension/benefit matters for retired Navy personnel and families.",
         source_citation="Revista de Marina 2023-4, Dirección Previsional de la Marina"),
    dict(code="FAP_BIENESTAR_DIRECTORATE", name="Trámites de la Dirección de Bienestar",
         institution="Fuerza Aérea del Perú", branch="air_force", confirmed=True,
         description="Generic administrative welfare requests to the FAP's Dirección de Bienestar.",
         source_citation="DS 008-2023-DE, organigrama FAP"),
    dict(code="SERVICIO_MILITAR_ASIGNACION", name="Asignación económica del servicio militar acuartelado",
         institution="MINDEF (conjunto)", branch="joint", confirmed=True,
         description="Monthly stipend administration for barracked conscripts (Ley 29248).",
         source_citation="Ley 29248; incremento 2023 reportado en El Peruano"),
]


@dataclass
class SyntheticBundle:
    beneficiary_groups: list
    service_programs: list
    service_capacity: list
    service_requests: list
    administrative_workflows: list
    case_status_history: list
    service_outcomes: list
    demand_scenarios: list


def _poverty_weights(poverty_rows, year):
    """Relative department weights from INEI poverty incidence, for one year.
    A documented parametrization choice, not a claim about military-family need.
    """
    by_dept = {}
    for r in poverty_rows:
        if int(r["year"]) == year:
            by_dept[r["department"]] = float(r["monetary_poverty_incidence_pct"])
    if not by_dept:
        return {d: 1.0 for d in DEPARTMENTS}
    total = sum(by_dept.values())
    return {d: by_dept.get(d, total / len(by_dept)) / total for d in DEPARTMENTS}


def generate(seed=20240101, start=date(2024, 1, 1), days=365, poverty_rows=None, poverty_year=2024):
    rng = np.random.default_rng(seed)
    weights = _poverty_weights(poverty_rows or [], poverty_year)
    w = np.array([weights[d] for d in DEPARTMENTS])
    w = w / w.sum()

    beneficiary_groups = [
        dict(code="ACTIVE_DUTY", name="Personal en actividad", category="active_duty", description="Active-duty service members' families"),
        dict(code="RETIRED", name="Personal en retiro", category="retired", description="Retired personnel and dependents"),
        dict(code="CONSCRIPT", name="Servicio militar acuartelado", category="conscript", description="Barracked conscripts under Ley 29248"),
        dict(code="DEPENDENT", name="Derechohabientes", category="dependent", description="Dependents (spouses/children)"),
        dict(code="WIDOW", name="Viudez/orfandad", category="widow_widower", description="Surviving spouses/orphans"),
    ]
    group_codes = [g["code"] for g in beneficiary_groups]

    service_capacity, service_requests, workflows, history, outcomes, demand_scenarios = [], [], [], [], [], []
    req_id = 0
    stage_names = ["reception", "validation", "assignment", "service", "resolution"]

    for program in CONFIRMED_PROGRAMS:
        # base_rate = expected TOTAL requests per day across all departments for this program.
        base_rate = {"army": 18.0, "navy": 10.0, "air_force": 10.0, "joint": 25.0}[program["branch"]]
        annual_capacity_total = max(26, int(round(base_rate * 365 * 0.90)))
        for i, dept in enumerate(DEPARTMENTS):
            dept_annual_capacity = max(1, int(round(annual_capacity_total * w[i])))
            per_month = max(1, dept_annual_capacity // 12)
            for month in range(1, 13):
                period = date(start.year, month, 1)
                service_capacity.append(dict(program_code=program["code"], department=dept, period=period,
                                              capacity_units=per_month))

        dept_mean = base_rate * w
        for day_offset in range(days):
            d = start + timedelta(days=day_offset)
            counts = rng.poisson(dept_mean)
            for dept, n in zip(DEPARTMENTS, counts):
                demand_scenarios.append(dict(program_code=program["code"], department=dept, period=d,
                                              demand_units=int(n), regime="poverty_weighted_poisson", seed=seed,
                                              source_dataset="synthetic"))
                for _ in range(int(n)):
                    req_id += 1
                    group_code = group_codes[rng.integers(0, len(group_codes))]
                    priority = int(rng.integers(0, 3))
                    service_requests.append(dict(request_id=req_id, program_code=program["code"], group_code=group_code,
                                                  department=dept, request_date=d, priority=priority, seed=seed))
                    t0 = datetime_combine(d)
                    stage_hours = rng.exponential(scale=[6, 18, 10, 30, 4])
                    started = t0
                    for stage, order, hrs in zip(stage_names, range(1, 6), stage_hours):
                        ended = started + timedelta(hours=float(hrs))
                        workflows.append(dict(request_id=req_id, stage=stage, stage_order=order,
                                               started_at=started, ended_at=ended))
                        started = ended
                    served = bool(rng.random() < 0.82)
                    history.append(dict(request_id=req_id, status="submitted", changed_at=t0))
                    history.append(dict(request_id=req_id, status=("served" if served else "unserved"), changed_at=started))
                    outcomes.append(dict(request_id=req_id, served=served, resolved_at=started,
                                          waiting_days=(started - t0).total_seconds() / 86400.0,
                                          served_units=1 if served else 0))

    return SyntheticBundle(beneficiary_groups, CONFIRMED_PROGRAMS, service_capacity, service_requests,
                            workflows, history, outcomes, demand_scenarios)


def datetime_combine(d):
    from datetime import datetime, time
    return datetime.combine(d, time.min)
