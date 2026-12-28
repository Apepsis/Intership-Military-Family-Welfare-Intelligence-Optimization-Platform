-- Institutional data model, migration 0001.
-- Every table carries is_synthetic so no query can silently blend observed and
-- generated rows; every fact table carries source_dataset for lineage.
-- DuckDB dialect (sequences instead of SERIAL; CHECK constraints supported).

CREATE SEQUENCE IF NOT EXISTS seq_beneficiary_group START 1;
CREATE TABLE IF NOT EXISTS beneficiary_groups (
    group_id        BIGINT PRIMARY KEY DEFAULT nextval('seq_beneficiary_group'),
    code            VARCHAR NOT NULL UNIQUE,
    name            VARCHAR NOT NULL,
    category        VARCHAR NOT NULL CHECK (category IN ('active_duty','retired','conscript','dependent','widow_widower')),
    description     VARCHAR,
    is_synthetic    BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE SEQUENCE IF NOT EXISTS seq_service_program START 1;
CREATE TABLE IF NOT EXISTS service_programs (
    program_id      BIGINT PRIMARY KEY DEFAULT nextval('seq_service_program'),
    code            VARCHAR NOT NULL UNIQUE,
    name            VARCHAR NOT NULL,
    institution     VARCHAR NOT NULL,
    branch          VARCHAR CHECK (branch IN ('army','navy','air_force','mindef','joint')),
    confirmed       BOOLEAN NOT NULL,          -- TRUE only if the program's existence is [confirmed] per PERUVIAN_INSTITUTIONAL_CONTEXT.md
    description     VARCHAR,
    source_citation VARCHAR
);

CREATE SEQUENCE IF NOT EXISTS seq_service_capacity START 1;
CREATE TABLE IF NOT EXISTS service_capacity (
    capacity_id     BIGINT PRIMARY KEY DEFAULT nextval('seq_service_capacity'),
    program_id      BIGINT NOT NULL REFERENCES service_programs(program_id),
    department      VARCHAR NOT NULL,
    period          DATE NOT NULL,
    capacity_units  INTEGER NOT NULL CHECK (capacity_units >= 0),
    is_synthetic    BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (program_id, department, period)
);

CREATE SEQUENCE IF NOT EXISTS seq_service_request START 1;
CREATE TABLE IF NOT EXISTS service_requests (
    request_id      BIGINT PRIMARY KEY DEFAULT nextval('seq_service_request'),
    program_id      BIGINT NOT NULL REFERENCES service_programs(program_id),
    group_id        BIGINT NOT NULL REFERENCES beneficiary_groups(group_id),
    department      VARCHAR NOT NULL,
    request_date    DATE NOT NULL,
    priority        INTEGER NOT NULL DEFAULT 0 CHECK (priority >= 0),
    is_synthetic    BOOLEAN NOT NULL DEFAULT TRUE,
    seed            INTEGER
);

CREATE SEQUENCE IF NOT EXISTS seq_workflow_stage START 1;
CREATE TABLE IF NOT EXISTS administrative_workflows (
    stage_id        BIGINT PRIMARY KEY DEFAULT nextval('seq_workflow_stage'),
    request_id      BIGINT NOT NULL REFERENCES service_requests(request_id),
    stage           VARCHAR NOT NULL CHECK (stage IN ('reception','validation','assignment','service','resolution')),
    stage_order     INTEGER NOT NULL CHECK (stage_order BETWEEN 1 AND 5),
    started_at      TIMESTAMP NOT NULL,
    ended_at        TIMESTAMP,
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE SEQUENCE IF NOT EXISTS seq_case_status START 1;
CREATE TABLE IF NOT EXISTS case_status_history (
    history_id      BIGINT PRIMARY KEY DEFAULT nextval('seq_case_status'),
    request_id      BIGINT NOT NULL REFERENCES service_requests(request_id),
    status          VARCHAR NOT NULL CHECK (status IN ('submitted','in_review','approved','rejected','served','unserved','withdrawn')),
    changed_at      TIMESTAMP NOT NULL
);

CREATE SEQUENCE IF NOT EXISTS seq_service_outcome START 1;
CREATE TABLE IF NOT EXISTS service_outcomes (
    outcome_id      BIGINT PRIMARY KEY DEFAULT nextval('seq_service_outcome'),
    request_id      BIGINT NOT NULL UNIQUE REFERENCES service_requests(request_id),
    served          BOOLEAN NOT NULL,
    resolved_at     TIMESTAMP,
    waiting_days    DOUBLE CHECK (waiting_days IS NULL OR waiting_days >= 0),
    served_units    INTEGER NOT NULL DEFAULT 0 CHECK (served_units >= 0)
);

CREATE SEQUENCE IF NOT EXISTS seq_regional_stat START 1;
CREATE TABLE IF NOT EXISTS regional_statistics (
    stat_id         BIGINT PRIMARY KEY DEFAULT nextval('seq_regional_stat'),
    department      VARCHAR NOT NULL,
    period          INTEGER NOT NULL,          -- year
    indicator       VARCHAR NOT NULL,
    value           DOUBLE NOT NULL,
    unit            VARCHAR NOT NULL,
    source_dataset  VARCHAR NOT NULL,
    is_synthetic    BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (department, period, indicator, source_dataset)
);

CREATE SEQUENCE IF NOT EXISTS seq_budget_allocation START 1;
CREATE TABLE IF NOT EXISTS budget_allocations (
    allocation_id   BIGINT PRIMARY KEY DEFAULT nextval('seq_budget_allocation'),
    department      VARCHAR NOT NULL,
    period          VARCHAR NOT NULL,          -- "YYYY-MM"
    function_name   VARCHAR NOT NULL,
    pim_soles       DOUBLE NOT NULL CHECK (pim_soles >= 0),
    -- devengado/girado are NOT constrained to >= 0: real SIAF execution data
    -- contains negative values from accounting reversions ("rectificaciones")
    -- of prior-period entries, observed in the MEF sample (see acquire_peru.py).
    devengado_soles DOUBLE NOT NULL,
    girado_soles    DOUBLE NOT NULL,
    source_dataset  VARCHAR NOT NULL,
    source_rows     INTEGER,
    is_synthetic    BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (department, period, function_name, source_dataset)
);

CREATE SEQUENCE IF NOT EXISTS seq_institutional_kpi START 1;
CREATE TABLE IF NOT EXISTS institutional_kpis (
    kpi_id          BIGINT PRIMARY KEY DEFAULT nextval('seq_institutional_kpi'),
    kpi_name        VARCHAR NOT NULL,
    period          VARCHAR NOT NULL,
    department      VARCHAR,
    program_id      BIGINT REFERENCES service_programs(program_id),
    value           DOUBLE,
    numerator       DOUBLE,
    denominator     DOUBLE,
    computed_at     TIMESTAMP NOT NULL DEFAULT current_timestamp
);

CREATE SEQUENCE IF NOT EXISTS seq_demand_scenario START 1;
CREATE TABLE IF NOT EXISTS demand_scenarios (
    scenario_id     BIGINT PRIMARY KEY DEFAULT nextval('seq_demand_scenario'),
    program_id      BIGINT REFERENCES service_programs(program_id),
    department      VARCHAR NOT NULL,
    period          DATE NOT NULL,
    demand_units    INTEGER NOT NULL CHECK (demand_units >= 0),
    regime          VARCHAR NOT NULL,
    seed            INTEGER,
    is_synthetic    BOOLEAN NOT NULL DEFAULT TRUE,
    source_dataset  VARCHAR NOT NULL
);

CREATE SEQUENCE IF NOT EXISTS seq_optimization_result START 1;
CREATE TABLE IF NOT EXISTS optimization_results (
    result_id       BIGINT PRIMARY KEY DEFAULT nextval('seq_optimization_result'),
    experiment_id   VARCHAR NOT NULL,
    method          VARCHAR NOT NULL,
    objective_kind  VARCHAR NOT NULL,
    status          VARCHAR NOT NULL,
    objective_value DOUBLE,
    solve_seconds   DOUBLE,
    mip_gap         DOUBLE,
    metrics_json    VARCHAR,
    created_at      TIMESTAMP NOT NULL DEFAULT current_timestamp
);

CREATE INDEX IF NOT EXISTS idx_requests_program_dept ON service_requests(program_id, department);
CREATE INDEX IF NOT EXISTS idx_capacity_program_dept ON service_capacity(program_id, department);
CREATE INDEX IF NOT EXISTS idx_regional_stat_dept_period ON regional_statistics(department, period);
CREATE INDEX IF NOT EXISTS idx_budget_dept_period ON budget_allocations(department, period);
CREATE INDEX IF NOT EXISTS idx_demand_program_dept_period ON demand_scenarios(program_id, department, period);
