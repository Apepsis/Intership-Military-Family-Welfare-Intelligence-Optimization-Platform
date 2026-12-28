# Dataset card

Full provenance for every dataset this project uses, real or synthetic. See `data/README.md`
for the short version and acquisition commands, `DATA_DICTIONARY.md` for where each source lands
in the relational schema, and `PERUVIAN_INSTITUTIONAL_CONTEXT.md` for which institutional facts
are **[confirmed]** versus **[proposal]**. Raw downloads are gitignored (`data/raw/`,
regenerated on demand); derived CSV/JSON and every provenance file are committed
(`data/processed/`, `data/metadata/`).

## 1. INEI monetary poverty incidence by department, 2015-2024 (real)

- **Source institution**: Instituto Nacional de Estadística e Informática (INEI), Peru.
- **Publication**: https://www.gob.pe/institucion/inei/informes-publicaciones/6763186-peru-evolucion-de-la-pobreza-mone
- **Statistical annex**: https://cdn.www.gob.pe/uploads/document/file/8058555/6763186-anexo-estadistico-excel.zip,
  sheet `03_FGT de Pobreza 2015-2024_informe.xlsx`, table `Cuadro III.1`.
- **Underlying survey**: Encuesta Nacional de Hogares (ENAHO), continua, 2015-2024.
- **Variable**: FGT(0) headcount monetary poverty incidence — percent of departmental population
  below the national monetary poverty line; INEI's own official annual, expansion-factor-weighted
  estimate.
- **Rows**: 260 (26 departments x 10 years).
- **License**: INEI open publication; public statistical result, free reuse with source
  citation.
- **Checksums**: raw ZIP SHA-256 `ba8533f3019f480f5c3eb6acdea923fc6e8e5cbc5d38685922a0503d21bb625f`;
  derived CSV SHA-256 `7c719499e18261d2799e3c131c7cdc69b96382176b87e2b2529475e7f8cf1ee9`.
- **Retrieved**: 2026-12-28 (UTC) — see `data/metadata/inei_poverty_incidence_by_department_provenance.json`.
- **is_synthetic**: `FALSE`.
- **Scope caveat**: general-population poverty, **not** military-family-specific. Used only as
  (a) an external regional-disparity benchmark and (b) a documented departmental weighting for
  the synthetic demand generator (`welfare/synthetic.py`) — a poorer department gets a higher
  synthetic baseline demand, a modeling choice, not an empirical finding about military-family
  need.
- **Quality**: official, pre-aggregated, no missing-department/year cells in the 260-row series.

## 2. MEF SIAF budget execution, 2024 — bounded prefix sample (real)

- **Source institution**: Ministerio de Economía y Finanzas (MEF), Peru.
- **Open-data portal**: https://datosabiertos.mef.gob.pe/dataset/presupuesto-y-ejecucion-de-gasto
- **API**: a custom non-CKAN REST API at `api.datosabiertos.mef.gob.pe`,
  `resource_id=a50cf1dc-1655-446d-95a3-de6d5351dc8c`.
- **Total rows in the underlying table**: 11,191,489 (FY2024, nationwide).
- **Rows actually scanned**: 1,280,000 (40 sequential pages of 32,000 rows, offset 0 upward) —
  an **11.4% contiguous prefix**, not a random or stratified sample.
- **Why a prefix and not a sample**: verified empirically that the API's `q=`/`filters=`/exact
  field-name query parameters are silently ignored (identical first rows are returned regardless
  of the filter supplied); the `dump`/export endpoint returns HTTP 401 without an API key not
  available in this session. Sequential offset/limit pagination, capped at `limit=32000` per
  page, was the only working retrieval method.
- **Sector composition of the scanned prefix**: 1,279,798 rows `SECTOR_NOMBRE=GOBIERNOS
  REGIONALES`, 202 rows `MANCOMUNIDADES REGIONALES`. **No central-government or Defense-sector
  row was found in this scan.**
- **License**: MEF open data; public budget-execution record.
- **Retrieved**: 2026-12-28 (UTC), 530.8 s elapsed — see
  `data/metadata/mef_siaf_2024_regional_sample_provenance.json`.
- **is_synthetic**: `FALSE`.
- **Scope caveat**: this is a **regional-government execution benchmark only**. It is named
  `budget_allocations` in the data model purely as a structural example of a real public-finance
  fact table — it must never be read as Defense-sector or military-family-welfare-specific
  budget, and carries no foreign key to any `service_programs` row for exactly that reason (see
  `PERUVIAN_INSTITUTIONAL_CONTEXT.md` §3).
- **Known data-quality fact used to fix a bug in this project**: `devengado_soles` and
  `girado_soles` legitimately go negative in real rows (12 of the 3,642 aggregated rows) from
  accounting reversions ("rectificaciones") of prior-period entries — this is why
  `DATA_DICTIONARY.md`'s `budget_allocations` table does not CHECK those two columns `>= 0`
  (only `pim_soles`, which had zero negatives in this sample, keeps that constraint).

## 3. Madrid municipal primary social-services demand, 2024 (real)

- **Source institution**: Ayuntamiento de Madrid (City of Madrid open data).
- **Dataset**: https://datos.madrid.es/dataset/300387-0-servicios-sociales-demandas
- **Resource**: https://datos.madrid.es/dataset/300387-0-servicios-sociales-demandas/resource/300387-1-servicios-sociales-demandas-csv
- **License**: CC BY 4.0 (aggregate derived data retained here).
- **Raw rows**: 95,483; **excluded**: 82 (missing valid date or service-center district code);
  **observed requests retained**: 95,401.
- **Shape**: date x center-district code (21 districts, `D01`-`D21`), 366 days (2024).
- **Zero-filled absent cells**: 2,458 (date x district combinations with no recorded request —
  treated as *no observed request*, never as evidence of zero need).
- **Checksums**: raw CSV SHA-256 `4a3b41e35e9d9b4e1d52dfa331111591232cf151c29591fcb695021f9dcc5d9c`;
  aggregate CSV SHA-256 `86d4130621f2860711f17af09890be35a90edd4fe99490882f3fda2fd9837a9b`.
- **Retrieved**: 2026-12-28 (UTC) — see `data/processed/madrid_2024_provenance.json`.
- **is_synthetic**: `FALSE`.
- **Role in this project**: the closest available real analogue to a social-service demand
  panel; used as an **international benchmark**, not as Peruvian or military-family data. Only
  aggregate daily counts are persisted — no individual records, no demographics.

## 4. NYC Open Data 311 service requests, 2024 (real)

- **Source institution**: City of New York (NYC Open Data).
- **Dataset**: https://data.cityofnewyork.us/d/erm2-nwe9
- **API**: https://dev.socrata.com/foundry/data.cityofnewyork.us/erm2-nwe9
- **Shape**: date x borough (5 boroughs), 366 days (2024), server-side aggregate counts.
- **Counted requests**: 3,454,959.
- **License/attribution**: NYC Open Data, "311 Service Requests from 2020 to Present".
- **Retrieved**: see `data/processed/nyc_2024_provenance.json`.
- **is_synthetic**: `FALSE`.
- **Role and caveat**: a broad public-service demand proxy, **not** exclusively social services
  and **not** welfare-specific; used purely as a second, larger-scale international benchmark
  panel. The acquisition query excludes requests with an unspecified borough.

## 5. Synthetic service-request/workflow/outcome data (synthetic)

- **Generator**: `welfare/synthetic.py` (`generate()`), `welfare/data.py` (`synthetic()`).
- **Every** `service_requests`, `administrative_workflows`, `case_status_history` and
  `service_outcomes` row in the DuckDB warehouse is generated here. `demand_scenarios` rows used
  by the optimization/fairness/online/forecasting layers (regimes: `poisson`, `correlated`,
  `shift`, and the INEI-poverty-weighted department scaling) are likewise synthetic.
- **Parametrization**: department-level weighting follows the real INEI poverty-incidence series
  (dataset #1 above) as a documented modeling choice — a poorer department's synthetic baseline
  demand is scaled up — never presented as an empirical finding about actual military-family
  need.
- **is_synthetic**: `TRUE` throughout, enforced at the schema level (`DATA_DICTIONARY.md`).
- **Never conflated with real data**: no synthetic row is ever written to a table or reported in
  a result without `is_synthetic=TRUE`/an explicit `regime`/`seed` tag; see
  `PRIVACY_AND_ETHICS.md` for why this project uses synthetic rather than real military-family
  case data at all.

## Data not used, and why

- **No public dataset of individual military-family welfare-service requests, case outcomes, or
  beneficiary counts exists** in any source found during this research (see
  `PERUVIAN_INSTITUTIONAL_CONTEXT.md` §2). This is the reason datasets #1 and #2 are used only as
  context/benchmarks rather than as the demand series itself, and why #5 exists at all.
- **MIDIS Programa PAIS / PIAS**: the program's public "PAIS en Cifras" figures are reported in
  press releases at varying cutoff dates with no stable machine-readable export found during
  this research; this project does not re-assert those figures as precise counts (see
  `PERUVIAN_INSTITUTIONAL_CONTEXT.md` row 6). No PAIS/PIAS data table exists in this repository.

## Reproducing acquisition

```bash
python -m welfare.acquire --source all        # Madrid + NYC
python -m welfare.acquire_peru --source all    # INEI + MEF
python -m welfare.database.build --fresh       # migrate + load everything into DuckDB
```

Every acquisition writes a `*_provenance.json` with retrieval timestamp, license, row counts,
and (where applicable) SHA-256 checksums of both the raw download and the derived aggregate —
see `data/metadata/` and `data/processed/*_provenance.json` for the full, machine-readable
record behind every number in this card.
