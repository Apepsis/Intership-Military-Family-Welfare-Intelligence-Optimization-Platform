# Technical report

## Executive summary

This repository is a research prototype applying operations research, stochastic/robust
optimization, statistical forecasting, discrete-event simulation, and algorithmic fairness to
**administrative welfare services for military families** — strictly the non-operational,
non-clinical slice of that domain (housing-assignment queues, educational agreements,
welfare-budget execution). It is not a deployed system, not a claim of institutional validation,
and not a reproduction of any confirmed real Peruvian institutional process beyond what
`PERUVIAN_INSTITUTIONAL_CONTEXT.md` marks **[confirmed]**.

Two real external data sources are used directly (INEI departmental poverty incidence; a bounded
sample of MEF's national budget-execution open data), two international benchmark panels (Madrid
social-services demand; NYC 311) stand in for a real demand series that does not exist publicly
for this domain, and every request/workflow/outcome record used by the optimization, fairness,
forecasting and simulation layers is explicitly labeled synthetic. See `DATASET_CARD.md` and
`PERUVIAN_INSTITUTIONAL_CONTEXT.md` for exactly which facts are real and which are research
constructs.

## What was built

| Layer | Module(s) | Summary |
|---|---|---|
| Institutional data engineering | `welfare/database/` | Normalized DuckDB warehouse, 13 tables, lineage (`is_synthetic`/`source_dataset`) enforced at the schema level — `DATA_DICTIONARY.md` |
| KPI intelligence | `welfare/kpis.py` | 11 named, formally documented KPIs, 23,874 computed rows, exported CSV/JSON/Parquet — `BENCHMARK_RESULTS.md` §8 |
| Demand forecasting | `welfare/forecasting.py` | 9 methods (persistence, smoothing, count regression, SARIMA, gradient boosting), rolling-origin backtest, MAE/RMSE, prediction intervals — `BENCHMARK_RESULTS.md` §7 |
| Deterministic/scenario optimization | `welfare/model.py` | Integer-slot MILP, mean/worst/CVaR objectives, HiGHS-backed — `MATHEMATICAL_FORMULATION.md` §1 |
| Stochastic optimization | `welfare/optimization/stochastic.py` | SAA Monte Carlo evaluation, marginal and joint chance constraints — §2 |
| Robust optimization | `welfare/optimization/robust.py` | Bertsimas-Sim budgeted (Γ) uncertainty, closed-form worst-case — §3 |
| Distributionally robust optimization | `welfare/optimization/dro.py` | Wasserstein ambiguity via Kantorovich duality; honest degeneracy finding on the mean objective — §4 |
| Multi-objective optimization | `welfare/optimization/multiobjective.py` | Epsilon-constraint and weighted-sum Pareto frontiers, Price of Fairness — §5 |
| Algorithmic fairness | `welfare/fairness.py` | Leximin progressive filling, strategy comparison, Price of Fairness — §6 |
| Online/sequential allocation | `welfare/online.py` | 6 policies including a learning-augmented convex blend, competitive ratio/regret — §7 |
| Queueing/process optimization | `welfare/simulation/queueing.py` | M/M/1, M/M/c, M/G/c, NHPP, 5-stage administrative pipeline, SimPy — §8 |
| Experimental framework | `welfare/evaluation/`, `experiments/` | Block bootstrap, complexity profiling, ablation and stress harnesses, YAML-driven runner — `EXPERIMENTAL_METHODOLOGY.md` |
| Bibliography | `research-papers/` | 22 verified, cited papers spanning every method area above |

## Headline findings (favorable and unfavorable — full detail in `BENCHMARK_RESULTS.md`)

1. **Leximin fairness dominates** on well-posed instances (achieves the best worst-group ratio
   among five compared strategies by construction) but **degenerates** at very low
   budget-to-demand ratios, where there is no feasible slack to leximin over.
2. **Scenario-robust fairness constraints are frequently infeasible** at realistic budgets — this
   is reported directly rather than silently relaxed, on both a synthetic instance and the
   Peru-context-shaped demand.
3. **The price of fairness grows sharply and nonlinearly** as the coverage floor rises on the
   Madrid benchmark, then the problem becomes infeasible above a threshold — a quantified
   diminishing-returns-then-cliff pattern.
4. **Wasserstein DRO applied to a mean-service objective is provably degenerate**: the ambiguity
   shift is allocation-independent, so it changes the achievable value but never the optimal
   allocation — reported as a negative methodological finding, not worked around.
5. **The simplest forecasting baselines (naive, seasonal-naive) beat every more sophisticated
   method** on the real Madrid demand panel by mean MAE/RMSE — a genuine, surprising, and
   correctly-reported result, not a tuning failure being hidden.
6. **Real MEF budget-execution data legitimately contains negative values** (accounting
   reversions) — discovered when a database CHECK constraint rejected real data, and fixed by
   relaxing the constraint to match the real data's actual structure rather than forcing the data
   to fit an assumption.
7. **Block bootstrap gives a wider, more honest confidence interval than i.i.d. bootstrap** on
   temporally dependent series — demonstrated against a known theoretical variance on simulated
   data, and the direction replicates (more mildly) on a real daily demand series.

## Methodological standards applied throughout

- Every formula with a nontrivial derivation (robust exposure, Wasserstein duality, joint chance
  constraints, leximin optimality) is checked against a brute-force enumeration, property test,
  or known closed form — not only implemented, but verified (`MATHEMATICAL_FORMULATION.md`).
- Every stochastic experiment is seeded and reproducible; re-running any YAML config produces
  identical output (`REPRODUCIBILITY.md`).
- Infeasibility, degeneracy, and unfavorable results are reported as findings, never hidden or
  silently worked around (`EXPERIMENTAL_METHODOLOGY.md`, `LIMITATIONS.md`).
- Real and synthetic data are never blended without an explicit `is_synthetic` flag, enforced at
  the database-schema level (`DATA_DICTIONARY.md`).
- No individual-level personal data is processed anywhere; every allocation/fairness tool
  operates on group aggregates and is explicitly a planning aid, with human review assumed
  central (`PRIVACY_AND_ETHICS.md`).

## Known limitations (see `LIMITATIONS.md` for the full list)

The most consequential: no real military-family-specific demand data exists publicly, so every
quantitative result about *this specific population* is either drawn from a general-population
or international proxy (explicitly labeled as such) or from synthetic data (explicitly labeled as
such). Nothing in this repository should be read as an empirical finding about actual Peruvian
military-family welfare demand, need, or outcomes.

## Institutional context in brief

`PERUVIAN_INSTITUTIONAL_CONTEXT.md` documents, with citable official sources, the confirmed
existence and legally-assigned roles of COBIENE (Army), JBIENE (Army educational agreements), the
Navy's DIGPER/Dirección Previsional, the Air Force's Dirección de Bienestar, the FOVIME/FOVIMAR/
FOVIMFAP military-and-police housing fund (Ley 24686), the military service law (Ley 29248) and
its 2023 stipend increase, and MIDIS's Programa PAIS/PIAS outreach program — while explicitly
stating what was *not* found: a unified cross-service case-management system, a filterable
welfare-specific budget line, or any public dataset of individual welfare-service requests or
outcomes. That document's closing section ("Resumen institucional") gives this summary in
Spanish, as the required institutional-context deliverable for a Peruvian audience; it is not
repeated here to avoid drift between two copies of the same claims.

## Where to go next in this documentation suite

`README.md` (orientation) -> `SYSTEM_ARCHITECTURE.md` (how it's built) ->
`MATHEMATICAL_FORMULATION.md` (what it computes) -> `DATA_DICTIONARY.md` /
`DATASET_CARD.md` (what data it uses) -> `EXPERIMENTAL_METHODOLOGY.md` /
`BENCHMARK_RESULTS.md` (how and what it measured) -> `REPRODUCIBILITY.md` (how to rerun it) ->
`LIMITATIONS.md` / `PRIVACY_AND_ETHICS.md` (what it does not claim and does not do).
