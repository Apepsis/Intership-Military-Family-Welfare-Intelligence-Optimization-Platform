# Sequential allocation under uncertain arrivals

> **Superseded**: this is an early planning note, kept as a historical record. For the current, as-built system see [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md), [`MATHEMATICAL_FORMULATION.md`](../MATHEMATICAL_FORMULATION.md), [`EXPERIMENTAL_METHODOLOGY.md`](../EXPERIMENTAL_METHODOLOGY.md) and [`BENCHMARK_RESULTS.md`](../BENCHMARK_RESULTS.md) in the repository root.


This extension compares FCFS, projected proportional, proportional with a minimum future-capacity guardrail, and static expected reservations. Group batches have daily counts; their arrival order is randomly simulated and shared across the policies. It is not an observed sequence or an exact replication of the published PPA algorithm. Forecasts use training-period group means; realized future demand is not available to the policies. The benchmark reports utilization, worst aggregate group coverage, mean ex-post minimum daily fill, minimum ex-ante mean group fill and gap to a clairvoyant served-count upper bound.

Run: `python -m welfare.online --out results/online_synthetic.json` or `python -m welfare.online --panel data/processed/madrid_2024_daily.csv --out results/online_madrid.json`.

The static worst-served objective also uses a lexicographic tie-breaker: first maximize the integer worst-day served count, then maximize mean served. Otherwise even one zero-demand training day makes every policy optimal in the primary objective. This does not turn worst-case served counts into worst-case coverage guarantees.

All results concern hypothetical administrative service capacity, not real staffing, eligibility, clinical triage or military operations. The NYC 311 panel is a municipal service proxy. Madrid has absent date-district cells treated as zero recorded requests; no causal, deployment or individual equity claims are supported.
