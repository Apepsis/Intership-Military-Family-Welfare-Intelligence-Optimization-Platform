"""Multi-objective allocation: Pareto frontiers, weighted-sum and
epsilon-constraint scalarizations, and sensitivity analysis.

welfare.benchmark already sweeps a single fairness threshold (tau) and plots
worst-group coverage against utilization; this module formalizes and
generalizes that into three independent tools:

  pareto_filter            Generic non-dominated-point filter for any number
                            of objectives (direction given per objective).
  epsilon_constraint_frontier
                            The epsilon-constraint method applied to the two
                            objectives (mean service, coverage floor) ALREADY
                            supported by welfare.model.solve: tau is exactly
                            the epsilon bound on the fairness constraint, so
                            this sweeps tau and reuses the existing,
                            validated MILP rather than a new solver. Includes
                            the discrete "price of fairness" sensitivity
                            (marginal mean-service lost per unit of coverage
                            floor gained) between consecutive frontier points.
  weighted_sum_milp / weighted_sum_frontier
                            A genuinely new three-objective linear MILP
                            (overall coverage ratio, worst-group coverage
                            ratio, regional/group disparity) solved by
                            scalarizing with explicit weights, swept over a
                            weight grid and Pareto-filtered -- demonstrating
                            the method for more than two objectives.

All ratios are per-group coverage E[min(x_g,D_g)]/E[D_g]; groups with zero
mean empirical demand are excluded from ratio-based objectives (coverage of a
group nobody asked anything of is undefined, not zero) and documented as
such, consistent with this project's existing zero-demand-day caveats
(docs/findings.md).
"""
from time import perf_counter

import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix

from ..model import Solution, validate, solve


def pareto_filter(points, directions):
    """Keep only the non-dominated points. `points` is an (n, m) array-like;
    `directions` is a length-m sequence of "max"/"min". A point is dominated
    if another point is at least as good on every objective and strictly
    better on at least one. Returns the boolean keep-mask, O(n^2 * m).
    """
    pts = np.asarray(points, dtype=float)
    n, m = pts.shape
    if len(directions) != m:
        raise ValueError("directions must have one entry per objective column")
    sign = np.array([1.0 if d == "max" else -1.0 if d == "min" else None for d in directions])
    if (sign == None).any():  # noqa: E711
        raise ValueError("each direction must be 'max' or 'min'")
    oriented = pts * sign  # now every objective is "bigger is better"
    keep = np.ones(n, dtype=bool)
    for i in range(n):
        at_least_as_good = (oriented >= oriented[i]).all(axis=1)
        strictly_better = (oriented > oriented[i]).any(axis=1)
        if (at_least_as_good & strictly_better).any():
            keep[i] = False
    return keep


def epsilon_constraint_frontier(d, budget, epsilons, time_limit=30.0):
    """Sweep the coverage-floor epsilon-constraint (mode="expected",
    tau=epsilon) through welfare.model.solve(objective="mean"), returning one
    record per epsilon with the achieved mean objective, the realized
    worst-group coverage ratio, solver status/gap, and (once sorted by
    epsilon) the pairwise sensitivity d(mean_objective)/d(epsilon) -- the
    marginal "price of fairness" of tightening the floor by one unit.
    """
    d = validate(d, budget)
    n, g = d.shape
    mean_d = d.mean(axis=0)
    records = []
    for eps in sorted(set(float(e) for e in epsilons)):
        sol = solve(d, budget, tau=eps, mode="expected", objective="mean", time_limit=time_limit)
        worst_ratio = None
        if sol.slots is not None:
            served = np.minimum(d, sol.slots).mean(axis=0)
            ratios = served[mean_d > 0] / mean_d[mean_d > 0]
            worst_ratio = float(ratios.min()) if len(ratios) else None
        records.append(dict(epsilon=eps, status=sol.status, mean_objective=sol.objective,
                             worst_group_ratio=worst_ratio, slots=sol.slots))
    feasible = [r for r in records if r["status"] == "optimal"]
    feasible.sort(key=lambda r: r["epsilon"])
    for a, b in zip(feasible, feasible[1:]):
        d_eps = b["epsilon"] - a["epsilon"]
        a["price_of_fairness_to_next"] = None if d_eps == 0 else (a["mean_objective"] - b["mean_objective"]) / d_eps
    if feasible:
        feasible[-1]["price_of_fairness_to_next"] = None
    return records


def _coverage_ratio_milp_arrays(d, budget):
    d = validate(d, budget)
    s, g = d.shape
    mean_d = d.mean(axis=0)
    active = mean_d > 0  # groups with nonzero empirical demand; ratio undefined otherwise
    base = g + s * g
    n = base + 2  # + worst_ratio (w), max_ratio (M)
    w_idx, m_idx = base, base + 1
    lb = np.zeros(n)
    ub = np.full(n, np.inf)
    ub[:g] = budget
    ub[g:base] = d.ravel()
    ub[w_idx] = ub[m_idx] = 1.0
    integ = np.zeros(n, dtype=int)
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
    for i in range(g):
        if not active[i]:
            continue
        coef = 1.0 / (s * mean_d[i])
        ys = [(g + k * g + i, coef) for k in range(s)]
        add([(w_idx, 1.0)] + [(j, -v) for j, v in ys], hi=0.0)  # w <= ratio_i
        add([(m_idx, -1.0)] + ys, hi=0.0)                        # M >= ratio_i
    A = coo_matrix((vals, (rows, cols)), shape=(len(low), n)).tocsr()
    constraints = LinearConstraint(A, low, high)
    overall_coef = np.zeros(n)
    overall_coef[g:base] = 1.0 / float(d.sum()) if d.sum() > 0 else 0.0
    return dict(d=d, s=s, g=g, n=n, base=base, w_idx=w_idx, m_idx=m_idx, lb=lb, ub=ub,
                integ=integ, constraints=constraints, overall_coef=overall_coef, active=active, mean_d=mean_d)


def weighted_sum_milp(d, budget, w_overall=1.0, w_worst=1.0, w_disparity=1.0, time_limit=30.0):
    """Three-objective weighted-sum MILP: maximize
        w_overall * overall_coverage_ratio + w_worst * worst_group_ratio
        - w_disparity * (max_group_ratio - worst_group_ratio)
    over integer group quotas x with sum(x) <= budget. overall/worst/max
    ratios are all linear in the same served-demand variables welfare.model
    uses, so this is solved directly with scipy.optimize.milp/HiGHS, not by
    calling welfare.model.solve (which only exposes one objective at a
    time). Weights are not normalized for you -- callers building a frontier
    should sweep a weight simplex themselves (see weighted_sum_frontier).
    """
    t = perf_counter()
    arrs = _coverage_ratio_milp_arrays(d, budget)
    g, n, base, w_idx, m_idx = arrs["g"], arrs["n"], arrs["base"], arrs["w_idx"], arrs["m_idx"]
    c = np.zeros(n)
    c[:base] = -arrs["overall_coef"][:base] * w_overall
    c[w_idx] = -(w_worst + w_disparity)
    c[m_idx] = w_disparity
    res = milp(c, integrality=arrs["integ"], bounds=Bounds(arrs["lb"], arrs["ub"]), constraints=arrs["constraints"],
               options={"time_limit": float(time_limit), "mip_rel_gap": 1e-7})
    statuses = {0: "optimal", 1: "limit", 2: "infeasible", 3: "unbounded", 4: "error"}
    status = statuses.get(res.status, "error")
    x, metrics = None, None
    if res.x is not None:
        raw = res.x[:g]
        rounded = np.rint(raw).astype(int)
        if np.max(np.abs(raw - rounded)) <= 1e-5 and rounded.sum() <= budget:
            x = rounded
            served = np.minimum(arrs["d"], x).mean(axis=0)  # per-group mean served across scenarios
            active_ratios = served[arrs["active"]] / arrs["mean_d"][arrs["active"]]
            total_mean_demand = arrs["mean_d"].sum()  # mean per-scenario total demand, same scale as served.sum()
            metrics = dict(
                overall_ratio=float(served.sum() / total_mean_demand) if total_mean_demand > 0 else None,
                worst_group_ratio=float(active_ratios.min()) if len(active_ratios) else None,
                max_group_ratio=float(active_ratios.max()) if len(active_ratios) else None,
            )
            if metrics["max_group_ratio"] is not None:
                metrics["disparity"] = metrics["max_group_ratio"] - metrics["worst_group_ratio"]
        else:
            status = "invalid_solution"
    gap = getattr(res, "mip_gap", None)
    sol = Solution(f"weighted_sum_{w_overall}_{w_worst}_{w_disparity}", x, status, perf_counter() - t,
                   None if gap is None or not np.isfinite(gap) else float(gap),
                   None if x is None else float(-res.fun))
    return sol, metrics


def weighted_sum_frontier(d, budget, weight_grid, time_limit=30.0):
    """Solve weighted_sum_milp for every (w_overall, w_worst, w_disparity) in
    `weight_grid`, then Pareto-filter the achieved (overall_ratio,
    worst_group_ratio, -disparity) triples -- a genuine >=3-objective
    frontier, not merely the 2-objective tau-sweep already in
    welfare.benchmark.
    """
    records = []
    for w_overall, w_worst, w_disparity in weight_grid:
        sol, metrics = weighted_sum_milp(d, budget, w_overall, w_worst, w_disparity, time_limit)
        if sol.status == "optimal" and metrics is not None:
            records.append(dict(weights=(w_overall, w_worst, w_disparity), slots=sol.slots, **metrics))
    if not records:
        return records
    pts = [(r["overall_ratio"], r["worst_group_ratio"], -r["disparity"]) for r in records]
    keep = pareto_filter(pts, ["max", "max", "max"])
    for r, k in zip(records, keep):
        r["pareto_optimal"] = bool(k)
    return records
