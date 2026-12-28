"""Stochastic optimization: SAA framing, Monte Carlo evaluation, chance constraints.

Sample Average Approximation (SAA). welfare.model.solve(d, budget, objective="mean")
already *is* an SAA solver: d's S rows are S i.i.d. demand scenarios (empirical or
simulated), and the "mean" objective maximizes (1/S) * sum_k served(x, d[k]), the
sample-average estimate of E[served(x, D)]. This module adds what plain SAA does
not give you: (a) out-of-sample Monte Carlo evaluation of a fixed allocation under
a *parametric* demand model (not just the S scenarios it was fit on), with a
bootstrap confidence interval; and (b) chance-constrained quotas, both the
marginal (per-group, closed-form) and joint (shared-violation-budget, MILP) forms.

Complexity: SAA with S scenarios and g groups solves one MILP with O(g + S*g)
variables (see welfare.model.solve) -- linear in S, so large S is the practical
limit, not solver intractability. Monte Carlo evaluation is O(1) per simulated
scenario (no re-optimization). The marginal chance-constrained quota is O(S log S)
per group (one sort). The joint chance-constrained MILP adds one binary variable
per scenario, so O(g + S) variables total -- still linear in S, but a harder MILP
than SAA's because of the extra binaries.
"""
from dataclasses import dataclass
from time import perf_counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from ..model import Solution, validate


def monte_carlo_evaluate(x, demand_sampler, n_draws=2000, seed=0, budget=None):
    """Out-of-sample evaluation of a fixed integer allocation `x` under demand
    draws from `demand_sampler(rng) -> 1D array of length len(x)`, a model the
    allocation was NOT fit on (unlike the S empirical/training scenarios SAA
    uses). Returns mean/median served, a 95% bootstrap CI on mean served, and
    the empirical CVaR_10% of unmet demand -- out-of-sample risk, not the
    in-sample SAA objective.
    """
    x = np.asarray(x, dtype=float)
    if budget is not None and x.sum() > budget + 1e-9:
        raise ValueError("allocation exceeds budget")
    rng = np.random.default_rng(seed)
    draws = np.array([demand_sampler(rng) for _ in range(n_draws)])
    if draws.shape[1] != len(x):
        raise ValueError("demand_sampler output dimension mismatch")
    served = np.minimum(draws, x).sum(axis=1)
    unmet = draws.sum(axis=1) - served
    boot = np.array([rng.choice(served, size=n_draws, replace=True).mean() for _ in range(1000)])
    q = 0.10
    k = int(np.floor(q * n_draws))
    ordered = np.sort(unmet)[::-1]
    cvar10 = float(ordered[:k].mean()) if k > 0 else float(ordered[0])
    return dict(
        n_draws=n_draws, mean_served=float(served.mean()), median_served=float(np.median(served)),
        mean_served_ci95=[float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))],
        mean_unmet=float(unmet.mean()), cvar10_unmet=cvar10,
    )


def chance_constrained_quota_marginal(d, tau, epsilon):
    """Minimal per-group integer quota x_g such that
        P(x_g >= tau * D_g) >= 1 - epsilon
    holds under the empirical distribution of D_g (column g of d): x_g is the
    ceiling of tau times the empirical (1-epsilon) quantile of d[:, g]. This is
    a MARGINAL chance constraint (each group's violation probability is
    controlled independently); it reduces exactly to welfare.model's "robust"
    mode's ceil(tau * max(d[:,g])) when epsilon=0 (the 100th percentile is the
    max), which is asserted in tests.
    """
    d = np.asarray(d)
    if not 0 <= epsilon < 1:
        raise ValueError("epsilon must be in [0,1)")
    if not 0 <= tau <= 1:
        raise ValueError("tau must be in [0,1]")
    q = np.quantile(d, 1 - epsilon, axis=0, method="higher")
    return np.ceil(tau * q - 1e-9).astype(int)


def joint_chance_constrained(d, budget, tau, epsilon, time_limit=30.0):
    """Minimal-total-quota integer allocation x such that the FRACTION of
    scenarios in which ANY group's coverage falls below tau is at most epsilon:
        (1/S) * |{k : exists g with x_g < tau * d[k,g]}| <= epsilon.

    Unlike the marginal version, one shared "violation budget" of
    floor(epsilon*S) scenarios covers all groups jointly -- a scenario k only
    needs ONE violating group to be charged against the budget, so this is
    typically a tighter requirement per violating scenario but allows pooling
    slack across groups. MILP: minimize sum(x) subject to
        x_g + tau*d[k,g]*z_k >= tau*d[k,g]   for every g, k   (exact, no big-M:
                                                                 z_k in {0,1} and
                                                                 the coefficient
                                                                 equals the RHS)
        sum_k z_k <= floor(epsilon * S)
        x_g <= budget, x integer, z binary.
    O(g + S) variables, O(g*S) constraints -- solved with HiGHS via
    scipy.optimize.milp, status/gap always reported (never silently relaxed).
    """
    d = validate(d, budget)
    if not 0 <= epsilon < 1 or not 0 <= tau <= 1:
        raise ValueError("invalid tau/epsilon")
    t = perf_counter()
    s, g = d.shape
    max_violations = int(np.floor(epsilon * s))
    n = g + s
    c = np.zeros(n)
    c[:g] = 1.0  # minimize total quota
    lb = np.zeros(n)
    ub = np.concatenate([np.full(g, float(budget)), np.ones(s)])
    integ = np.concatenate([np.ones(g, dtype=int), np.ones(s, dtype=int)])

    rows, cols, vals, low, high = [], [], [], [], []

    def add(pairs, lo=-np.inf, hi=np.inf):
        k = len(low)
        for j, v in pairs:
            rows.append(k)
            cols.append(j)
            vals.append(v)
        low.append(lo)
        high.append(hi)

    for k_scn in range(s):
        for gi in range(g):
            rhs = float(tau * d[k_scn, gi])
            add([(gi, 1.0), (g + k_scn, rhs)], lo=rhs)
    add([(g + k_scn, 1.0) for k_scn in range(s)], hi=float(max_violations))

    A = coo_matrix((vals, (rows, cols)), shape=(len(low), n)).tocsr()
    res = milp(c, integrality=integ, bounds=Bounds(lb, ub), constraints=LinearConstraint(A, low, high),
               options={"time_limit": float(time_limit), "mip_rel_gap": 1e-7})
    statuses = {0: "optimal", 1: "limit", 2: "infeasible", 3: "unbounded", 4: "error"}
    status = statuses.get(res.status, "error")
    x, violated = None, None
    if res.x is not None:
        raw = res.x[:g]
        x = np.rint(raw).astype(int)
        violated = int(np.rint(res.x[g:].sum()))
        if x.sum() > budget or violated > max_violations:
            status = "invalid_solution"
    return Solution(f"joint_chance_tau{tau}_eps{epsilon}", x, status, perf_counter() - t,
                     getattr(res, "mip_gap", None), None if x is None else float(x.sum())), violated
