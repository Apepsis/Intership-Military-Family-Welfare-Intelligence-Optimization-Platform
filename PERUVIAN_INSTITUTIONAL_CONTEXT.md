# Peruvian institutional context

This project is about **administrative welfare services for military families** (housing
allocation, social assistance, educational agreements, welfare budget, case handling), not
military operations, intelligence, personnel deployment, or clinical decisions. Every item
below is marked **[confirmed]** (traceable to an official, citable source) or **[proposal]**
(a research construct introduced by this project to make the mathematics and code concrete,
not an institutional fact). Nothing here should be read as a verified organizational chart,
a complete catalogue of real programs, or evidence of deployed functionality. No real
beneficiary, case or personnel data appears anywhere in this repository.

## 1. Institutions

| Institution | Role (within this project's scope) | Status |
|---|---|---|
| Ministerio de Defensa (MINDEF) | Sector ministry; its Reglamento de Organización y Funciones assigns oversight of military and civilian personnel welfare programs to the Dirección General de Recursos Humanos (Art. 66, literal i, per the ROF provisions located during this research). | **[confirmed]** institution and legal assignment of welfare oversight; **[proposal]** any specific workflow attributed to it in this repository |
| Comando de Bienestar del Ejército (COBIENE) | Army welfare command. Confirmed functions found: (a) approval authority over temporary-housing assignment requests processed by the Jefatura de Administración de Casas del Ejército (JACE); (b) organizational presence on the Army's official gob.pe page. | **[confirmed]** existence and housing-approval role; **[proposal]** any case-management workflow, SLA or KPI attributed to COBIENE in this repository is a research construct, not a documented COBIENE procedure |
| Jefatura de Bienestar del Ejército (JBIENE) | Referenced in connection with Army educational agreements (scholarships/tuition discounts with universities and institutes). | **[confirmed]** existence and educational-agreement role (as reported by press/official sources); details of agreements not verified |
| Dirección General del Personal de la Marina (DIGPER-Marina) and its Dirección Previsional | Navy personnel directorate; the Dirección Previsional is subordinate to it and handles pension/benefit matters for retired personnel and their families. DIGPER also runs social-work activities (e.g., violence-prevention workshops with MIMP) and outreach health platforms (PISSA Naval). | **[confirmed]** existence and these specific activities; **[proposal]** no dedicated "Dirección de Bienestar" with a published program catalogue was found for the Navy in this research — a gap, not a finding of absence |
| Dirección de Bienestar, Fuerza Aérea del Perú (FAP) | Listed as a directorate in the FAP's official organizational chart (per DS 008-2023-DE, Reglamento de Organización de la FAP). | **[confirmed]** existence in the organizational chart; **[proposal]** its internal programs are not documented in public sources found here |
| Asociación Virgen de Loreto (FAP) | A nonprofit run by spouses of active/retired FAP personnel, tracing to the 1978 Comité Central de Asistencia Social, providing social aid to FAP families. | **[confirmed]** |
| "Alas de Esperanza" (FAP), PISSA Naval (Marina), PIAS (multi-sector, led by MIDIS with Navy/Army logistics support) | Humanitarian/medical outreach campaigns to the general population in remote areas, with military logistics support. | **[confirmed]** as general-population outreach; **[proposal]** NOT treated as military-family-specific welfare in this project, since sources describe them as serving civilian communities |
| Fondo de Vivienda Militar y Policial (Ley 24686), with institute-level funds FOVIME (Ejército), FOVIMAR (Marina) and FOVIMFAP (FAP) | Housing fund created by law for military and police personnel, currently regulated by DS 003-2025-DE (replacing the older DS 091-DE-CCFFAA), itself amended by Leyes 27801, 27743 and 31826. | **[confirmed]** |
| Ley 29248 (Ley del Servicio Militar) and its regulation (originally DS 003-2013-DE / DS 021-2009-DE/SG lineage, amended by DS 018-2025-DE and Ley 31488) | Governs voluntary/conscripted military service, including a 2023 increase in the monthly stipend for barracked conscripts and benefits on completion (Art. 61, 71, 78 as amended by Ley 31488). | **[confirmed]** existence and the stipend increase; **[proposal]** the specific social-assistance articles for conscripts were not located in full text during this research and are not asserted here |
| MIDIS — Programa Nacional PAIS, Plataformas Itinerantes de Acción Social (PIAS), Tambos | Social-service outreach program reaching rural/remote populations; publishes figures on a "PAIS en Cifras" dashboard and (per the program's own 2024 announcement) through the national open-data platform. | **[confirmed]** program existence, its open-data presence, and the orders of magnitude it reports in press releases (millions of "atenciones" per year); exact figures vary by press cutoff date and are **not** re-asserted here as precise counts — see `data/metadata/` for what was actually retrieved in this repository | 

## 2. What this project does *not* claim

- No document found during this research describes a single, unified "military family welfare
  case-management system" across the three services. Each service appears to run its own
  welfare directorate/command with partially documented, partially undocumented procedures.
- No confirmed, line-item "welfare budget for military families" was isolated from Peru's
  national budget-execution data in this session (see `DATASET_CARD.md`): the MEF SIAF
  execution table does not expose a filterable "welfare" category, and general Defense-sector
  spending is not the same as family-welfare spending (the task's own instruction explicitly
  warns against conflating the two).
- No public dataset of individual service requests, case outcomes, or beneficiary counts for
  military-family welfare was found. Every `service_requests`, `administrative_workflows`,
  `case_status_history` and `service_outcomes` record used by the optimization/forecasting/
  simulation code in this repository is **synthetic**, generated by `welfare/data.py` or the
  new synthetic generators under `welfare/synthetic/`, and is explicitly labelled as such
  wherever it is used. No synthetic record is ever presented as an observed institutional
  fact.
- "Bienestar" activities that explicitly target the general civilian population (Alas de
  Esperanza, PIAS, Tambos) are **not** treated as military-family welfare in this project's
  data model, even though military logistics support them.

## 3. How this maps onto the data model

`DATA_DICTIONARY.md` defines the relational schema. The mapping to this section is:

- `beneficiary_groups` — **[proposal]** a research abstraction (e.g. "active-duty families",
  "retired personnel", "conscripts") used to structure synthetic demand; not a confirmed
  official beneficiary taxonomy.
- `service_programs` — populated with a small number of **[confirmed]**-existence programs
  (temporary housing via JACE/COBIENE, FOVIME/FOVIMAR/FOVIMFAP housing-fund benefits,
  educational agreements referenced for JBIENE) used only as *labels*; all request volumes,
  processing times and outcomes attached to them are synthetic and parametrized from
  published aggregate statistics where plausible (e.g. regional poverty incidence), never
  from a real institutional count.
- `regional_statistics` — the one place real external data lands directly: INEI's published
  departmental monetary-poverty-incidence series (2015-2024) and a bounded sample of MEF's
  national budget-execution open data (regional-government spend only; see `DATASET_CARD.md`
  for exact coverage and the reason central-government/Defense rows were not isolated).
- `budget_allocations` — real data: a bounded (non-exhaustive) sample of MEF's national
  SIAF budget-execution open data for FY2024, aggregated by department/month/function.
  `is_synthetic=FALSE` throughout. It is regional-government spend only (no Defense-sector
  rows were found in the sampled prefix; see `DATASET_CARD.md`) and carries no link to any
  `service_programs` row, since no confirmed welfare-specific allocation line exists in it —
  do not read it as Defense or military-welfare budget.

## 4. Scope boundary (repeated from the root README)

This repository is restricted to **administrative welfare services**. It contains no military
operations data, no unit locations, no intelligence products, no clinical/medical records, and
no individual-level personal data. Everything that resembles an institutional process beyond
what is listed as **[confirmed]** above is a **[proposal]**: a plausible research scaffold for
exercising optimization, forecasting and simulation methods, not a description of how any real
Peruvian institution currently operates.

## Resumen institucional (español)

Este proyecto es una plataforma de investigación sobre **bienestar administrativo de familias
militares**, no de operaciones militares ni de inteligencia. La investigación confirmó, con
fuentes oficiales citables: la existencia de COBIENE (Ejército) y su rol de aprobación en la
asignación de casas de servicio temporal (JACE); la Jefatura de Bienestar del Ejército
(JBIENE) y sus convenios educativos; la Dirección General del Personal de la Marina y su
Dirección Previsional; la Dirección de Bienestar de la FAP dentro de su organigrama oficial
(DS 008-2023-DE); el Fondo de Vivienda Militar y Policial (Ley 24686) con sus fondos
institucionales FOVIME, FOVIMAR y FOVIMFAP, reglamentado por el DS 003-2025-DE; la Ley del
Servicio Militar (Ley 29248) y el incremento 2023 de la asignación económica mensual del
personal acuartelado; y el Programa Nacional PAIS del MIDIS con sus Plataformas Itinerantes de
Acción Social (PIAS), que **no** se trata aquí como bienestar específico de familias militares
porque atiende a población civil general, aunque reciba apoyo logístico de las Fuerzas
Armadas. No se encontró, en esta investigación, un sistema único documentado de gestión de
casos de bienestar familiar militar, ni una partida presupuestal pública identificable como
"bienestar de familias militares" dentro de la ejecución de gasto del MEF. Por ello, todos los
datos de solicitudes, flujos administrativos, resultados de casos y indicadores de bienestar
usados en el código de este repositorio son **sintéticos y están explícitamente etiquetados
como tales**; los únicos datos reales incorporados directamente son la serie departamental de
incidencia de pobreza monetaria del INEI (2015-2024) y una muestra acotada y documentada del
dato abierto de ejecución presupuestal del MEF (gobiernos regionales, 2024).
