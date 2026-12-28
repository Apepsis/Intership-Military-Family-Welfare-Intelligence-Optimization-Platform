# Privacy and ethics

## Legal framework

Peru's **Ley N° 29733, Ley de Protección de Datos Personales**, and its regulation (DS
003-2013-JUS), govern any processing of personal data in Peru, including data concerning
military families. This project does not process personal data (see "What this repository
contains" below), but is designed as though it did, applying the law's core principles:

- **Principio de finalidad / data minimization**: no field is collected or generated beyond what
  a specific, documented experiment needs. The synthetic generator (`welfare/synthetic.py`)
  produces department-level and group-level aggregates, never individual identities.
- **Principio de proporcionalidad**: group categories (`beneficiary_groups.category`:
  `active_duty`, `retired`, `conscript`, `dependent`, `widow_widower`) are a coarse research
  abstraction (**[proposal]**, `PERUVIAN_INSTITUTIONAL_CONTEXT.md`), not a granular classification
  of real individuals.
- **Principio de seguridad**: the warehouse (`data/curated/welfare.duckdb`) is gitignored and
  never committed; nothing in this repository's committed history has ever contained a real name,
  address, military ID, service record, diagnosis, or other personal identifier.

## What this repository contains

- **Real data**: INEI's published, pre-aggregated departmental poverty-incidence statistics
  (already a government-released aggregate, not microdata) and a bounded sample of MEF's public
  budget-execution open data (public-finance line items, not personal data) — see
  `DATASET_CARD.md`. Madrid and NYC panels are aggregate daily counts by district/borough; no
  individual record, demographic field, or free-text content from either source is retained
  (`data/README.md`).
- **Synthetic data**: every request/workflow/outcome/demand row used anywhere in the
  optimization, forecasting, fairness or simulation layers. No synthetic row is derived from, or
  calibrated to, any real individual's data.
- **No PII of any kind** — no name, address, phone number, national ID (DNI/CE), military service
  number, medical record, or financial account — appears anywhere in this repository's history,
  committed files, or generated outputs.

## Scope restriction (repeated for this document's purpose)

This repository is restricted to **administrative welfare services**: things like housing-request
queues, educational-agreement enrollment counts, and welfare-budget execution. It contains:

- No military operations data, unit locations, movement, readiness, or intelligence information.
- No clinical, medical, or psychological records or triage logic.
- No individual eligibility, vulnerability, or priority scoring for any real person.

Everything the fairness and optimization modules compute operates on **group-aggregate** counts
(a department, a service program, a demand scenario) — never on an individual case record. The
schema enforces this: `welfare/model.py`, `welfare/fairness.py`, `welfare/online.py` and
`welfare/optimization/*` all take a `(scenarios x groups)` integer matrix as their only demand
input; there is no code path anywhere in this repository that accepts, scores, or ranks an
individual beneficiary.

## Human review stays central

Every fairness/allocation tool in this repository is a **planning aid**, not a decision-maker:

- `welfare.fairness.compare_fairness_strategies()` *reports* trade-offs among normative choices
  (equal, proportional, expected-coverage, robust-coverage, leximin) — it does not select one as
  "correct." `MATHEMATICAL_FORMULATION.md` §6 and `docs/architecture.md`'s original note both
  state this: "fairness is a normative choice and cannot be inferred from solver output."
- Every MILP solve reports its solver `status` explicitly (`optimal`/`limit`/`infeasible`/...);
  an infeasible fairness constraint is surfaced to a human decision-maker, never silently relaxed
  to the nearest feasible threshold.
- No code in this repository outputs an automated "approve"/"deny"/"priority score" for an
  individual case. The outputs are group-level slot counts, coverage ratios, and solver
  diagnostics, meant to inform — not replace — an accountable human allocator.

## Access control and anonymization (design stance)

Were this project ever extended to ingest real case-level data (not done here), the design
implied by the schema (`DATA_DICTIONARY.md`) would require: row-level `is_synthetic`/
`source_dataset` tagging (already present, generalizes to a provenance/consent tag), department-
or program-level aggregation before any cross-institution join, and no retention of free-text
fields. This repository does not currently need, and does not implement, role-based database
access control, because it holds no personal data to control access to — but the schema's
lineage columns are the same primitive such a control would be layered on top of.

## Responsible-evaluation commitments (carried over from the original research proposal)

- Never commit real family names, identities, diagnoses, addresses, or military affiliations.
- Use simulated or authorized de-identified aggregate data only.
- Historical administrative approvals are not treated as ground-truth "need"; any predictive
  label or utility weight used in this repository is documented as a modeling choice
  (`MATHEMATICAL_FORMULATION.md`), not asserted as an institutional fact.
- Do not infer causal treatment effects from ordinary prediction; `welfare/forecasting.py`'s
  methods predict demand *counts*, not individual outcomes, and make no causal claim.
- The prototype must not, and does not, automatically determine real eligibility or benefits for
  any person.
