# Deep research track: Robust and equitable capacity allocation under uncertain demand

Research date: 2026-12-27. This is a focused literature review and proposed experiment, not an implementation or a claim of novelty. Target: allocation of limited administrative family-welfare service capacity among authorized, anonymized or synthetic service areas/categories. No military operational planning, clinical decisions, or automated eligibility.

## Focus

**Question:** How much realized coverage and overall utilization can be gained or lost when a capacity reservation policy addresses uncertainty and explicitly protects the least-served service area?

The central uncertainty is demand, not uncertain individual utility, treatment effect, eligibility or intent. Model service capacity as indivisible slots allocated per planning period. Start with a single service type and a fixed total slot capacity; optionally extend later to multiple services or adaptive reallocation. This choice keeps the project tractable within eight weeks without needing labeled data or a GPU.

## Closest literature (ranked by relevance)

| Paper | Evidence and transferable idea | Relation to proposed study |
|---|---|---|
| [Fairness and Utilization in Allocating Resources with Uncertain Demand (FAccT 2020)](https://arxiv.org/pdf/1906.09050) | Equal service opportunity and utilization trade-offs under stochastic group demands. | Primary benchmark; distinguish per-person service probability from a scenario fill rate. |
| [Finding Robustly Fair Solutions in Resource Allocation (Omega 2025)](https://doi.org/10.1016/j.omega.2024.103208) | Robust equity constraints and an adjustable conservatism parameter. | Anchor from existing bibliography; outcome uncertainty, not identical to uncertain demand. |
| [Fair and Welfare-Efficient Constrained Multi-Matchings under Uncertainty (NeurIPS 2024)](https://proceedings.neurips.cc/paper_files/paper/2024/file/883105b282fe15275991b411e6b200c5-Paper-Conference.pdf) | Stochastic/CVaR and robust approach to group welfare under uncertain utility; [author code](https://github.com/justinpayan/RAU2). | Replicate an idea and adapt it to count demand; do not assume their theory transfers to indivisible allocations. |
| [Fair Dynamic Rationing (Management Science 2023)](https://arxiv.org/pdf/2102.01240) | Projected proportional allocation; ex-ante and ex-post fairness with sequential uncertainty. | Adaptive extension, not the static core. |
| [Fair Algorithms for Learning in Allocation Problems (FAccT 2019)](https://arxiv.org/pdf/1808.10549) | Allocation while learning unknown candidate distributions under censored observations. | Explains why observed service uptake may not identify latent demand. |
| [Fair Policy Targeting (JASA 2024)](https://arxiv.org/pdf/2005.12395) | Restrict efficiency/fairness choices using Pareto-frontier and policy estimation ideas. | Methodological context; do not estimate causal treatment benefits without identified data. |
| [Sequential Fair Allocation: Achieving the Optimal Envy-Efficiency Tradeoff Curve](https://arxiv.org/pdf/2105.05308) | HopeGuardrail and formal envy/efficiency trade-off. [Code](https://github.com/seanrsinclair/Online-Resource-Allocation). | Advanced dynamic extension; fractional allocations and envy metrics differ from this project. |
| [Sequential Fair Allocation of Limited Resources under Stochastic Demands](https://arxiv.org/pdf/2011.14382) | HopeOnline allocation; simulations inspired by food-bank operations. | Alternative algorithm if extending to online allocations. |
| [Promoting External and Internal Equities Under Ex-Ante/Ex-Post Metrics in Online Resource Allocation (ICML 2024)](https://proceedings.mlr.press/v235/sankararaman24a.html) | LP-based online policies; explicit distinction between ex-ante and ex-post metrics. | Useful advanced extension and oracle benchmark. |
| [Fair and Effective Dynamic Allocation Under Stochastic Supply and Demand (EJOR, corrected proof online 2026)](https://doi.org/10.1016/j.ejor.2026.06.028) | Finite-horizon MDP and approximate dynamic programming. | Future extension when capacity replenishes; too much for the core. |
| [Promoting Fair Online Resource Allocation with Indivisible Units (2026 preprint)](https://arxiv.org/pdf/2605.03436) | Fixed inventory and unpredictable arrivals; theoretical fairness under alternative distributions. | Latest directional research, preprint, not validated as a published final paper. |

## Mathematical prerequisites (read in this order)

1. [A Practical Guide to Robust Optimization (Omega 2015)](https://arxiv.org/pdf/1501.02634) — robust counterparts, uncertainty sets, modeling choices and practical pitfalls.
2. [Theory and Applications of Robust Optimization (SIAM Review 2011)](https://arxiv.org/pdf/1010.5445) — taxonomy of robust optimization and adjustable decisions.
3. [Robust Discrete Optimization and Network Flows (Mathematical Programming 2003)](https://www.mit.edu/~dbertsim/papers/Robust%20Optimization/Robust%20Discrete%20optimization%20and%20Network%20Flows.pdf) — robust integer/combinatorial formulation, complementing The Price of Robustness (2004, already catalogued).
4. [The Sample Average Approximation Method for Stochastic Discrete Optimization (SIAM J. Optimization 2002)](https://bpb-us-e1.wpmucdn.com/sites.gatech.edu/dist/8/1346/files/2020/09/stochdiscreteopt.pdf) — Monte Carlo scenario approximation, convergence and validation.
5. [Optimization of Conditional Value-at-Risk (Journal of Risk 2000)](https://www.ise.ufl.edu/uryasev/files/2011/11/CVaR1_JOR.pdf) — tail-risk objective using auxiliary variables; apply to unmet service demand, not investments.
6. [Data-Driven Distributionally Robust Optimization Using the Wasserstein Metric (Mathematical Programming 2018)](https://link.springer.com/article/10.1007/s10107-017-1172-1) — ambiguity sets around empirical distributions; frontier reading only, not required for the eight-week core.

## Proposed mathematical core: finite-scenario integer optimization

Let g index service areas and s index scenarios, d[g,s] >= 0 be eligible requests, p[s] >= 0 scenario weights summing to one, and B be the total integer slot capacity. Decision x[g] is the number of slots reserved for g before demand is observed. Define y[g,s] as served requests in each scenario, with 0 <= y[g,s] <= d[g,s] and y[g,s] <= x[g]. Use nonnegative integer x and y and sum(x) <= B. With a positive objective coefficient on serving every request, optimal y equals min(x,d), but recompute min(x,d) independently during evaluation to avoid solver-dependent slack in worst-case objectives.

1. Risk-neutral baseline: maximize sum_s p[s]*sum_g y[g,s].
2. Expected coverage constraint: for each group with positive expected demand, require sum_s p[s]*y[g,s] >= tau * sum_s p[s]*d[g,s]. This ratio of expectations is not the expectation of scenario ratios.
3. Robust scenario fairness: for all (g,s) with d[g,s] > 0, require y[g,s] >= tau*d[g,s]. This ensures a minimum service fraction in the specified design scenarios only. Sweep tau and record infeasibility; do not silently relax constraints.
4. Optional tail-risk method: define L[s] = sum_g(d[g,s]-y[g,s]); minimize the empirical CVaR at confidence alpha, using eta + (1/(1-alpha))*sum_s p[s]*z[s], z[s]>=L[s]-eta and z[s]>=0. Retain explicitly chosen fairness constraints.
5. Optional robust maximization: maximize a lower bound t on served requests in every design scenario, alongside fairness constraints; use a tie-breaker maximizing expected utilization.

No real group labels or individual service decisions are needed. Group definitions and the normative coverage threshold must be declared before evaluation. The scenario fairness constraint gives a guarantee for the input scenario set, not arbitrary unseen demand distributions.

## Evaluation: scientific experiment, not product interface

Compare proportional-to-expected-demand, equal-capacity, greedy marginal expected coverage, unconstrained expected-utility MILP, expected-coverage-fair MILP, scenario-robust-fair MILP. Use a clairvoyant per-scenario oracle only as an unattainable upper bound, not a fair comparison to a deployable policy.

Generate independent design, validation and test sets; share the same held-out scenarios for comparisons. Test scarcity, heterogeneous means, variance, common demand shocks/correlation and distribution shift (e.g., Poisson vs negative binomial). Choose scenario sample sizes transparently as compute permits; quantify sensitivity and use confidence intervals. Log feasibility, MIP gap, seeds and solver version. For each policy report expected served, unserved, capacity utilization, worst-group coverage, group coverage disparity, out-of-sample violation frequency, tail shortfall and runtime. Distinguish groups with zero demand and report coverage only where defined. Compare both expectation-based and realized fairness. Test whether robustness lowers out-of-sample violations, rather than assuming it does.

Plot a Pareto frontier of expected utilization vs worst-group coverage and plot all holdout results. A potential observation is a threshold beyond which equity constraints reduce utilization sharply; a contrary or null result is valid. A novel theorem or superiority claim would require additional literature verification and proof.

## Implementation scope

- Start with NumPy and SciPy `milp` (HiGHS) on CPU.
- Independent correctness check with exhaustive enumeration on small instances; use OR-Tools CP-SAT only after cross-checking integer scaling.
- SimPy optional for the later online extension.
- No XGBoost, neural networks, React, dashboard, cloud services or causal inference in the core study.
- Deliver Python implementation, notebooks, tests, synthetic scenario config, aggregate results and a 6–10 page research report. Eight weeks is an estimate, not a guarantee.

## References (APA 7)

- Averbakh, I., Jiang, H., Samaranayake, S., Wang, A., & Wu, J. (2026). *Promoting fair online resource allocation with indivisible units* [Preprint]. arXiv. https://arxiv.org/abs/2605.03436
- Bertsimas, D., Brown, D. B., & Caramanis, C. (2011). Theory and applications of robust optimization. *SIAM Review, 53*(3), 464–501. https://doi.org/10.1137/080734510
- Bertsimas, D., & Sim, M. (2003). Robust discrete optimization and network flows. *Mathematical Programming, 98*, 49–71. https://www.mit.edu/~dbertsim/papers/Robust%20Optimization/Robust%20Discrete%20optimization%20and%20Network%20Flows.pdf
- Donahue, K., & Kleinberg, J. (2020). Fairness and utilization in allocating resources with uncertain demand. In *Proceedings of the 2020 Conference on Fairness, Accountability, and Transparency*. https://doi.org/10.1145/3351095.3372847
- Elzayn, H., Jabbari, S., Jung, C., Kearns, M., Neel, S., Roth, A., & Schutzman, Z. (2019). Fair algorithms for learning in allocation problems. In *Proceedings of the Conference on Fairness, Accountability, and Transparency*. https://doi.org/10.1145/3287560.3287571
- Gorissen, B. L., Yanıkoğlu, İ., & den Hertog, D. (2015). A practical guide to robust optimization. *Omega, 53*, 124–137. https://doi.org/10.1016/j.omega.2014.12.006
- Karsu, Ö., Elver, İ. E., & Kınık, T. A. (2025). Finding robustly fair solutions in resource allocation. *Omega, 131*, 103208. https://doi.org/10.1016/j.omega.2024.103208
- Kleywegt, A. J., Shapiro, A., & Homem-de-Mello, T. (2002). The sample average approximation method for stochastic discrete optimization. *SIAM Journal on Optimization, 12*(2), 479–502. https://doi.org/10.1137/S1052623499363220
- Lobo, E., Payan, J., Cousins, C., & Zick, Y. (2024). Fair and welfare-efficient constrained multi-matchings under uncertainty. *Advances in Neural Information Processing Systems, 37*. https://arxiv.org/abs/2411.02654
- Manshadi, V., Niazadeh, R., & Rodilitz, S. (2023). Fair dynamic rationing. *Management Science, 69*(11), 6818–6836. https://doi.org/10.1287/mnsc.2023.4700
- Mohajerin Esfahani, P., & Kuhn, D. (2018). Data-driven distributionally robust optimization using the Wasserstein metric: Performance guarantees and tractable reformulations. *Mathematical Programming, 171*, 115–166. https://doi.org/10.1007/s10107-017-1172-1
- Neria, G., & Tzur, M. (2026). Fair and effective dynamic allocation under stochastic supply and demand. *European Journal of Operational Research*. Advance online publication. https://doi.org/10.1016/j.ejor.2026.06.028
- Rockafellar, R. T., & Uryasev, S. (2000). Optimization of conditional value-at-risk. *Journal of Risk, 2*, 21–41. https://www.ise.ufl.edu/uryasev/files/2011/11/CVaR1_JOR.pdf
- Sankararaman, K. A., Srinivasan, A., & Xu, P. (2024). Promoting external and internal equities under ex-ante/ex-post metrics in online resource allocation. *Proceedings of Machine Learning Research, 235*, 43328–43345. https://proceedings.mlr.press/v235/sankararaman24a.html
- Sinclair, S. R., Jain, G., Banerjee, S., & Yu, C. L. (2020). *Sequential fair allocation of limited resources under stochastic demands* [Preprint]. arXiv. https://arxiv.org/abs/2011.14382
- Sinclair, S. R., Jain, G., Banerjee, S., & Yu, C. L. (2022). *Sequential fair allocation: Achieving the optimal envy-efficiency tradeoff curve* [Preprint, v3]. arXiv. https://arxiv.org/abs/2105.05308
- Viviano, D., & Bradic, J. (2024). Fair policy targeting. *Journal of the American Statistical Association, 119*(545), 730–743. https://doi.org/10.1080/01621459.2022.2142591

Source links are provided for personal reading; no additional full articles are mirrored in this update.
