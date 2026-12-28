"""Budgeted ("Gamma") robust optimization (Bertsimas & Sim, 2004).

welfare.model's "robust" fairness mode takes the worst case over a given FINITE
set of empirical scenarios -- it says nothing about demand values that were
never observed. This module adds a complementary, continuous-uncertainty
notion of robustness: each group's demand can deviate from a nominal estimate
d_hat_g by up to dev_g, but AT MOST `gamma` groups may deviate to their full
extent at once (gamma in [0, g] controls the adversary's budget -- gamma=0 is
the nominal/deterministic case, gamma=g lets every group deviate
simultaneously, i.e. box uncertainty). This is the classic "price of
robustness" device: it avoids the excess conservatism of assuming every group
is simultaneously at its worst case, without needing probabilities.

Derivation (exact, not an approximation). Only upward deviation can increase
unmet demand (unmet_g = max(0, D_g - x_g) is non-decreasing in D_g), so the
adversary never benefits from deviating downward. For a fixed integer
allocation x, raising group g's demand from d_hat_g to d_hat_g + dev_g changes
its unmet demand by exactly
    exposure_g(x) = clip(d_hat_g + dev_g - x_g, 0, dev_g)
(0 if x_g already covers the worst case, dev_g if x_g doesn't even cover the
nominal demand, linear in between). Maximizing the separable, convex,
non-decreasing sum of per-group unmet demand over Bertsimas & Sim's polytope
{0 <= delta_g <= dev_g, sum_g delta_g/dev_g <= gamma} is attained at a vertex:
floor(gamma) groups fully deviating plus one group deviating by the
fractional remainder (Bertsimas & Sim, 2004, Prop. 1). So the exact worst-case
total unmet demand is
    nominal_unmet(x) + top_floor(gamma)_sum(exposure(x)) + frac(gamma) * (next largest exposure(x)).
`worst_case_unmet` computes this directly -- no solver needed, and valid for
continuous gamma -- and is used both to evaluate any existing allocation
(from welfare.model's greedy/solve/allocate_baseline) and, in
`solve_budgeted_robust`, to verify the chosen allocation's worst case.

`solve_budgeted_robust` restricts to INTEGER gamma so the adversary's demand
realizations are the finite set of C(g, gamma) "corner" scenarios (each: a
size-gamma subset of groups at d_hat+dev, the rest at d_hat); it enumerates
them and reuses welfare.model.solve(scenarios, budget, objective="worst") --
the already-tested exact worst-case-over-SCENARIOS MILP -- rather than
re-deriving a second solver. That MILP maximizes the minimum total served
across corner scenarios (model.py's standard "worst" semantics). Note this is
equivalent to minimizing worst_case_unmet only when every dev_g is equal
(then every corner scenario has the same total demand, so minimizing served
and maximizing unmet pick the same scenario); with heterogeneous dev_g the
two are generally different but both legitimate robust criteria -- the exact
identity that always holds regardless of x, dev or which criterion was
optimized, and is what the tests check, is worst_case_unmet(x, ...) == max
over the enumerated corner scenarios of (scenario.sum() - served(x,
scenario)). Complexity: O(C(g, gamma)) scenarios, each O(g)-dimensional;
enumeration is refused above `max_scenarios` and the caller is told to use
`worst_case_unmet` to evaluate a candidate allocation directly instead (for
larger g, optimizing the max-unmet criterion exactly would need a genuine
robust-counterpart MILP embedding, which is more involved and not
implemented here).
"""
from itertools import combinations
from math import comb

import numpy as np

from ..model import solve


def exposure(x, d_hat, dev):
    """Per-group worst-case increase in unmet demand if group g is one of the
    groups chosen to deviate fully (see module docstring); 0 <= exposure_g <=
    dev_g always.
    """
    x, d_hat, dev = np.asarray(x, float), np.asarray(d_hat, float), np.asarray(dev, float)
    return np.clip(d_hat + dev - x, 0.0, dev)


def worst_case_unmet(x, d_hat, dev, gamma):
    """Exact worst-case total unmet demand for allocation x under budgeted
    (gamma, continuous) uncertainty. See module docstring for the derivation.
    """
    x, d_hat, dev = np.asarray(x, float), np.asarray(d_hat, float), np.asarray(dev, float)
    g = len(x)
    if not 0 <= gamma <= g:
        raise ValueError(f"gamma must be in [0, {g}]")
    nominal_unmet = float(np.maximum(0.0, d_hat - x).sum())
    e = np.sort(exposure(x, d_hat, dev))[::-1]
    k = int(np.floor(gamma))
    extra = float(e[:k].sum())
    frac = gamma - k
    if frac > 1e-12 and k < g:
        extra += frac * e[k]
    return nominal_unmet + extra


def corner_scenarios(d_hat, dev, gamma, max_scenarios=200_000):
    """The C(g, gamma) demand vectors realizing every way to pick `gamma`
    (integer) groups to deviate to d_hat + dev, the rest staying at d_hat.
    gamma must be a nonnegative integer <= g (the fractional-budget case has
    no finite exact scenario set; use `worst_case_unmet` for that instead).
    """
    d_hat, dev = np.asarray(d_hat, dtype=np.int64), np.asarray(dev, dtype=np.int64)
    g = len(d_hat)
    if gamma != int(gamma) or not 0 <= gamma <= g:
        raise ValueError("corner_scenarios requires an integer gamma in [0, g]")
    gamma = int(gamma)
    n_scen = comb(g, gamma)
    if n_scen > max_scenarios:
        raise ValueError(
            f"C({g},{gamma})={n_scen} exceeds max_scenarios={max_scenarios}; "
            "use worst_case_unmet(x, ...) to evaluate a specific allocation instead "
            "of enumerating every corner scenario."
        )
    scenarios = np.tile(d_hat, (n_scen, 1))
    for row, subset in enumerate(combinations(range(g), gamma)):
        for idx in subset:
            scenarios[row, idx] = d_hat[idx] + dev[idx]
    return scenarios


def solve_budgeted_robust(d_hat, dev, budget, gamma, time_limit=30.0, max_scenarios=200_000):
    """Integer allocation maximizing the worst case over Bertsimas-Sim's
    integer-gamma corner scenarios, by reduction to welfare.model.solve's
    already-validated worst-case-over-scenarios MILP. Returns the Solution
    plus the closed-form worst_case_unmet of the chosen allocation (should
    equal total_worst_case_demand - solution.objective; checked in tests).
    """
    scenarios = corner_scenarios(d_hat, dev, gamma, max_scenarios)
    sol = solve(scenarios, budget, objective="worst", time_limit=time_limit)
    sol.name = f"budgeted_robust_gamma{gamma}"
    unmet = None if sol.slots is None else worst_case_unmet(sol.slots, d_hat, dev, gamma)
    return sol, unmet
