"""Algorithmic fairness comparison for group-level capacity planning.

Scope boundary (repeats PERUVIAN_INSTITUTIONAL_CONTEXT.md and
docs/architecture.md deliberately, because it is easy to forget while
reading solver code): every function here allocates integer capacity across
`beneficiary_groups` -- aggregate categories such as "active-duty dependents"
or "widowed pension beneficiaries" -- never across individually named or
scored people. This module supports AGGREGATE PLANNING ONLY: comparing how
different fairness criteria split a fixed budget across groups. It contains
no eligibility scoring, no vulnerability scoring, and no ranking of
individuals; any actual case-by-case decision remains an administrative,
human-reviewed act outside this codebase's scope.

Allocation strategies compared:
  equal / proportional   welfare.model.allocate_baseline (unweighted capacity
                          split, heuristic, not fairness-optimal).
  expected / robust      welfare.model.solve's existing MILP with a coverage
                          floor tau, under the empirical mean (expected) or
                          worst observed scenario (robust) -- both already
                          validated in welfare.model, reused unchanged here.
  leximin (max-min)      NEW: lexicographic max-min ("leximin") fairness --
                          first maximize the worst-off group's coverage
                          ratio, then, among all allocations achieving that,
                          maximize the second-worst-off group's ratio, and so
                          on. This is the standard, Pareto-efficient notion
                          of "max-min fair" from network rate allocation and
                          equitable resource allocation (e.g. Bertsekas &
                          Gallager's water-filling; Luss, "Equitable
                          Resource Allocation", 2012) -- stronger than
                          directly maximizing a single min-ratio term (which
                          leaves slack above the worst-off group
                          unspecified and can be Pareto-dominated).
          Algorithm (progressive filling): repeatedly solve a MILP that
          maximizes the minimum coverage ratio among groups not yet fixed,
          subject to every previously fixed group's ratio staying at or
          above its determined floor; any group attaining the round's
          optimum is fixed at that floor and removed from future rounds.
          Terminates in at most g rounds (g = number of groups), each one
          MILP solve, so O(g) MILP solves of the same size as
          welfare.model.solve.

`price_of_fairness` reports the relative efficiency lost by using a fair
allocation instead of the unconstrained mean-service optimum (Bertsimas,
Farias & Trichakis, "The Price of Fairness", Management Science, 2011): PoF
= 1 - fair_objective / optimal_objective. A PoF of 0 means fairness was free
here; nothing is assumed about whether that holds in general.
"""
from time import perf_counter

import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix

from .model import Solution, validate, allocate_baseline, solve


def regional_disparity_metric(x, d):
    """max_g ratio - min_g ratio of per-group coverage E[min(x_g,D_g)]/E[D_g],
    for any allocation x (not only ones produced by this module); groups with
    zero mean demand are excluded (ratio undefined, not zero).
    """
    d = np.asarray(d)
    x = np.asarray(x)
    mean_d = d.mean(axis=0)
    active = mean_d > 0
    if not active.any():
        return None
    served = np.minimum(d, x).mean(axis=0)
    ratios = served[active] / mean_d[active]
    return float(ratios.max() - ratios.min())


def _ratio_milp_base(d, budget):
    """Shared x/y scaffolding (integer group quotas, continuous served-per-
    scenario variables) reused by every MILP in this module; mirrors
    welfare.model.solve's variable layout so results are directly comparable.
    """
    d = validate(d, budget)
    s, g = d.shape
    mean_d = d.mean(axis=0)
    active = mean_d > 0
    base = g + s * g
    lb = np.zeros(base)
    ub = np.full(base, np.inf)
    ub[:g] = budget
    ub[g:base] = d.ravel()
    integ = np.zeros(base, dtype=int)
    integ[:g] = 1
    rows, cols, vals, low, high = [], [], [], [], []

    def add(pairs, lo=-np.inf, hi=np.inf):
        k = len(low)
        for j, v in pairs:
            rows.append(k)
            cols.append(j)
            vals.append(v)
        low.append(lo)
        high.append(hi)

    add([(i, 1) for i in range(g)], hi=float(budget))
    for k in range(s):
        for i in range(g):
            j = g + k * g + i
            add([(j, 1), (i, -1)], hi=0.0)  # y[k,i] <= x_i
    return dict(d=d, s=s, g=g, base=base, lb=lb, ub=ub, integ=integ, active=active, mean_d=mean_d,
                add=add, rows=rows, cols=cols, vals=vals, low=low, high=high)


def _group_ratio_coeffs(arrs, i):
    """Linear coefficients (as (column, weight) pairs) for group i's coverage
    ratio in terms of the y variables, i.e. (1/(s*mean_d_i)) * sum_k y[k,i].
    """
    s, g = arrs["s"], arrs["g"]
    coef = 1.0 / (s * arrs["mean_d"][i])
    return [(g + k * g + i, coef) for k in range(s)]


def leximin_fair_allocation(d, budget, time_limit=30.0, tol=1e-6):
    """Lexicographic max-min fair integer allocation (see module docstring).
    Returns (Solution, per_group_ratio array, rounds) where `rounds` is the
    number of progressive-filling iterations actually run (<= number of
    active groups), reported for complexity transparency.
    """
    t = perf_counter()
    arrs = _ratio_milp_base(d, budget)
    g, base = arrs["g"], arrs["base"]
    active_idx = [i for i in range(g) if arrs["active"][i]]
    if not active_idx:
        # No group has any empirical demand: fairness ratios are undefined
        # everywhere, so there is nothing to equalize; fall back to an equal split.
        fallback = allocate_baseline(d, budget, "equal")
        return Solution("leximin", fallback.slots, "feasible", perf_counter() - t), None, 0
    locked_floor = {}  # group index -> fixed ratio floor
    remaining = list(active_idx)
    rounds = 0
    statuses = {0: "optimal", 1: "limit", 2: "infeasible", 3: "unbounded", 4: "error"}
    final_status = "optimal"
    last_x = None

    while remaining:
        rounds += 1
        n = base + 1
        m_idx = base
        c = np.zeros(n)
        c[m_idx] = -1.0
        lb = np.concatenate([arrs["lb"], [0.0]])
        ub = np.concatenate([arrs["ub"], [1.0]])
        integ = np.concatenate([arrs["integ"], [0]])
        rows, cols, vals, low, high = list(arrs["rows"]), list(arrs["cols"]), list(arrs["vals"]), \
            list(arrs["low"]), list(arrs["high"])

        def add(pairs, lo=-np.inf, hi=np.inf, rows=rows, cols=cols, vals=vals, low=low, high=high):
            k = len(low)
            for j, v in pairs:
                rows.append(k)
                cols.append(j)
                vals.append(v)
            low.append(lo)
            high.append(hi)

        for i in remaining:
            add([(m_idx, 1.0)] + [(j, -w) for j, w in _group_ratio_coeffs(arrs, i)], hi=0.0)  # m <= ratio_i
        for i, floor in locked_floor.items():
            add([(j, w) for j, w in _group_ratio_coeffs(arrs, i)], lo=float(floor))  # ratio_i >= floor

        A = coo_matrix((vals, (rows, cols)), shape=(len(low), n)).tocsr()
        res = milp(c, integrality=integ, bounds=Bounds(lb, ub), constraints=LinearConstraint(A, low, high),
                   options={"time_limit": float(time_limit), "mip_rel_gap": 1e-7})
        status = statuses.get(res.status, "error")
        if res.x is None:
            final_status = status
            break
        final_status = status  # "limit" (time cap hit) still yields a usable incumbent
        x_round = np.rint(res.x[:g]).astype(int)
        m_val = float(res.x[m_idx])
        served = np.minimum(arrs["d"], x_round).mean(axis=0)
        ratios = {i: served[i] / arrs["mean_d"][i] for i in remaining}
        newly_locked = [i for i in remaining if ratios[i] <= m_val + tol]
        if not newly_locked:
            newly_locked = [min(remaining, key=lambda i: ratios[i])]
        for i in newly_locked:
            locked_floor[i] = m_val
        remaining = [i for i in remaining if i not in newly_locked]
        last_x = x_round

    if last_x is None:
        return Solution("leximin", None, final_status, perf_counter() - t), None, rounds
    x = last_x
    served = np.minimum(arrs["d"], x).mean(axis=0)
    per_group_ratio = np.full(g, np.nan)
    per_group_ratio[arrs["active"]] = served[arrs["active"]] / arrs["mean_d"][arrs["active"]]
    sol = Solution("leximin", x, final_status, perf_counter() - t, 0.0,
                   float(np.minimum(arrs["d"], x).sum(axis=1).mean()))
    return sol, per_group_ratio, rounds


def price_of_fairness(d, budget, fair_solution=None, tau=None, mode="expected", time_limit=30.0):
    """PoF = 1 - fair_objective/optimal_objective (Bertsimas, Farias &
    Trichakis, 2011). Pass either a precomputed `fair_solution` (e.g. from
    leximin_fair_allocation) or (tau, mode) to have welfare.model.solve
    compute the fairness-constrained allocation. optimal_objective is always
    the unconstrained mean-service MILP (welfare.model.solve, mode="none").
    """
    optimal = solve(d, budget, objective="mean", time_limit=time_limit)
    if optimal.status != "optimal" or optimal.objective in (None, 0):
        return None
    if fair_solution is None:
        if tau is None:
            raise ValueError("pass either fair_solution or tau")
        fair_solution = solve(d, budget, tau=tau, mode=mode, objective="mean", time_limit=time_limit)
    if fair_solution.status != "optimal" or fair_solution.objective is None:
        return None
    return 1.0 - fair_solution.objective / optimal.objective


def compare_fairness_strategies(d, budget, tau=0.5, time_limit=30.0):
    """Run every strategy named in the module docstring on the same (d,
    budget) and return one comparison record per strategy: name, status,
    utilization, mean_objective, worst_group_ratio, disparity, and
    price_of_fairness relative to the unconstrained mean-service optimum.
    Intended for experiments/benchmark reporting (welfare.benchmark-style),
    not for any per-case decision.
    """
    d = validate(d, budget)
    optimal = solve(d, budget, objective="mean", time_limit=time_limit)
    records = []

    def record(name, sol):
        if sol.slots is None:
            records.append(dict(name=name, status=sol.status, utilization=None, mean_objective=None,
                                 worst_group_ratio=None, disparity=None, price_of_fairness=None))
            return
        mean_d = d.mean(axis=0)
        active = mean_d > 0
        served = np.minimum(d, sol.slots).mean(axis=0)
        ratios = served[active] / mean_d[active]
        mean_obj = float(np.minimum(d, sol.slots).sum(axis=1).mean())
        pof = None if not optimal.objective else 1.0 - mean_obj / optimal.objective
        records.append(dict(name=name, status=sol.status, utilization=float(sol.slots.sum() / budget),
                             mean_objective=mean_obj, worst_group_ratio=float(ratios.min()) if len(ratios) else None,
                             disparity=regional_disparity_metric(sol.slots, d), price_of_fairness=pof))

    record("equal", allocate_baseline(d, budget, "equal"))
    record("proportional", allocate_baseline(d, budget, "proportional"))
    record("expected_coverage", solve(d, budget, tau=tau, mode="expected", objective="mean", time_limit=time_limit))
    record("robust_coverage", solve(d, budget, tau=tau, mode="robust", objective="mean", time_limit=time_limit))
    leximin_sol, leximin_ratios, rounds = leximin_fair_allocation(d, budget, time_limit=time_limit)
    record("leximin_max_min", leximin_sol)
    if records[-1]["status"] in ("optimal", "feasible", "limit"):
        records[-1]["leximin_rounds"] = rounds
    return records
