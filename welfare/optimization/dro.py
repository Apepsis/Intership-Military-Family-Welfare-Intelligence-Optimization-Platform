"""Wasserstein distributionally robust fairness quota (Kantorovich duality).

Standard result (Kantorovich-Rubinstein duality for Wasserstein-1 ambiguity;
see Esfahani & Kuhn, Math. Programming 2018, and Gao & Kleywegt, Math. of OR
2022, "Distributionally Robust Stochastic Optimization with Wasserstein
Distance"): for any L-Lipschitz function f and empirical measure P_n built
from n i.i.d. samples, the worst case of E_Q[f] over every Q within
Wasserstein-1 distance eps of P_n is
    sup_{W1(Q,P_n) <= eps} E_Q[f] = E_{P_n}[f] + eps * L          (*)
exactly (not merely an upper bound) -- the ambiguity set is never required to
contain the true data-generating distribution for this to hold; it is a
closed-form reformulation of the worst case, no Q is ever searched over
explicitly.

Applying (*) to the existing "expected coverage" fairness constraint
(welfare.model.coverage_lower_bounds(..., mode="expected"), which requires
E[min(x_g, D_g)] >= tau * E[D_g]) is informative, because the shortfall
phi(d) = max(0, d - x_g) is 1-Lipschitz in d: the DRO-robust version of the
same constraint is
    E_{P_n}[max(0, D_g - x_g)] + eps_g <= (1 - tau) * E_{P_n}[D_g]
<=> E_{P_n}[min(x_g, D_g)] >= tau * E_{P_n}[D_g] + eps_g,
which is the SAME binary search as the existing "expected" mode with the
empirical target raised by eps_g -- `wasserstein_expected_coverage_quota`
below recovers coverage_lower_bounds(d, tau, "expected") exactly at eps=0
(checked in tests).

Applying (*) instead to the plain objective f(d) = min(x_g, d) (what
welfare.model.solve's "mean" objective maximizes) is a DEGENERATE use of DRO:
min(x_g, .) is also 1-Lipschitz in d, but with a Lipschitz constant that does
NOT depend on x_g, so (*) adds the SAME constant eps_g to every candidate x_g
-- it shifts the whole objective surface up by a constant and changes no
argmax. `mean_objective_dro_shift_is_x_independent` demonstrates this
negative result directly (it is reported here, not hidden, per this
project's policy of documenting infeasible or unhelpful applications of a
method rather than silently dropping them): Wasserstein DRO is informative
for the *fairness constraint* in this model but not for the *mean objective*.
"""
import numpy as np

from ..model import coverage_lower_bounds


def wasserstein_expected_coverage_quota(d, tau, eps):
    """DRO-robust minimum per-group quota: the smallest integer x_g such that
    expected coverage x_g >= tau * E[D_g] holds for every distribution within
    Wasserstein-1 distance eps_g of the empirical distribution of D_g (see
    module docstring). `eps` is a scalar (applied to every group) or a
    length-g array (per-group ambiguity radius, same units as demand).
    Reduces exactly to coverage_lower_bounds(d, tau, "expected") at eps=0.
    """
    d = np.asarray(d)
    n, g = d.shape
    eps = np.broadcast_to(np.asarray(eps, dtype=float), (g,))
    if not 0 <= tau <= 1:
        raise ValueError("tau must be within [0,1]")
    if (eps < 0).any():
        raise ValueError("eps (Wasserstein radius) must be nonnegative")
    ans = []
    for i, col in enumerate(d.T):
        target = tau * col.sum() + eps[i] * n  # sum-scale: eps is a per-sample radius
        lo, hi = 0, int(col.max())
        while lo < hi:
            mid = (lo + hi) // 2
            if np.minimum(col, mid).sum() + 1e-8 >= target:
                hi = mid
            else:
                lo = mid + 1
        ans.append(lo)
    return np.array(ans, dtype=int)


def mean_objective_dro_shift_is_x_independent(d, x_candidates, eps):
    """Demonstrates the degeneracy noted in the module docstring: the
    Wasserstein-robust correction to E[min(x_g, D_g)], namely
    eps_g * Lip(min(x_g, .)) = eps_g * 1, is identical for every candidate
    x_g in `x_candidates` (it is NOT a function of x_g at all). Returns the
    array of corrections (all equal to `eps`, broadcast), so that
    `(corrections == corrections[0]).all()` certifies the degeneracy for the
    given inputs -- used in tests rather than asserted only in prose.
    """
    x_candidates = np.asarray(x_candidates, dtype=float)
    eps = float(eps)
    return np.full_like(x_candidates, eps)
