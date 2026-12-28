import itertools
import unittest
import numpy as np
from welfare.model import coverage_lower_bounds
from welfare.optimization.dro import wasserstein_expected_coverage_quota, mean_objective_dro_shift_is_x_independent


def _brute_force_wasserstein_sup(d, x, eps, grid_step=0.02):
    """Grid-search verification of the closed-form Kantorovich-Rubinstein duality
    claim sup_{W1(Q,P)<=eps} E_Q[max(0,.-x)] = E_P[max(0,.-x)] + eps, for a tiny
    (2-atom) empirical measure: enumerate every way of moving each atom d_i to a
    grid point y_i, keep only moves within the W1 (average |y_i-d_i|) budget, and
    take the best max(0,y-x) mean. A grid search can only UNDERESTIMATE the true
    continuous supremum (it searches a subset of all feasible moves), so this is a
    one-sided check: the closed form must be >= the grid optimum, and close to it
    for a fine enough grid.
    """
    n = len(d)
    radius = eps * n + 0.3
    grid = np.arange(-radius, radius + 1e-9, grid_step)
    best = -np.inf
    for combo in itertools.product(grid, repeat=n):
        shift = np.array(combo)
        if np.abs(shift).mean() <= eps + 1e-9:
            val = np.maximum(0.0, d + shift - x).mean()
            best = max(best, val)
    return best


class TestKantorovichDualityClosedForm(unittest.TestCase):
    def test_closed_form_matches_brute_force_grid_search(self):
        cases = [
            (np.array([5.0, 6.0]), 5.0, 0.3),
            (np.array([2.0, 8.0]), 4.0, 0.5),
            (np.array([10.0, 1.0]), 7.0, 0.2),
            (np.array([3.0, 3.0]), 3.0, 0.4),
        ]
        for d, x, eps in cases:
            closed_form = np.maximum(0.0, d - x).mean() + eps
            grid_optimum = _brute_force_wasserstein_sup(d, x, eps)
            self.assertGreaterEqual(closed_form + 1e-6, grid_optimum)
            self.assertAlmostEqual(closed_form, grid_optimum, places=2)


class TestWassersteinExpectedCoverageQuota(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(2)
        self.d = self.rng.integers(0, 20, size=(30, 4))

    def test_eps_zero_matches_existing_expected_mode_exactly(self):
        q0 = wasserstein_expected_coverage_quota(self.d, 0.7, eps=0.0)
        qe = coverage_lower_bounds(self.d, 0.7, "expected")
        np.testing.assert_array_equal(q0, qe)

    def test_quota_nondecreasing_in_eps(self):
        q_small = wasserstein_expected_coverage_quota(self.d, 0.7, eps=0.5)
        q_large = wasserstein_expected_coverage_quota(self.d, 0.7, eps=3.0)
        self.assertTrue((q_large >= q_small).all())

    def test_per_group_eps_array(self):
        g = self.d.shape[1]
        eps = np.array([0.0, 1.0, 2.0, 0.0])
        q = wasserstein_expected_coverage_quota(self.d, 0.7, eps)
        q0 = wasserstein_expected_coverage_quota(self.d, 0.7, eps=0.0)
        self.assertEqual(q[0], q0[0])
        self.assertEqual(q[3], q0[3])
        self.assertGreaterEqual(q[1], q0[1])
        self.assertGreaterEqual(q[2], q0[2])

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            wasserstein_expected_coverage_quota(self.d, 1.5, eps=0.0)
        with self.assertRaises(ValueError):
            wasserstein_expected_coverage_quota(self.d, 0.5, eps=-1.0)

    def test_achieves_declared_robust_coverage_target(self):
        tau, eps = 0.6, 1.5
        q = wasserstein_expected_coverage_quota(self.d, tau, eps)
        n = self.d.shape[0]
        for i, col in enumerate(self.d.T):
            self.assertGreaterEqual(np.minimum(col, q[i]).sum() + 1e-6, tau * col.sum() + eps * n)


class TestMeanObjectiveDegeneracy(unittest.TestCase):
    def test_correction_is_constant_across_candidate_allocations(self):
        d = np.random.default_rng(1).integers(0, 20, size=(10, 3))
        corrections = mean_objective_dro_shift_is_x_independent(d, np.array([0, 5, 10, 50, 1000]), eps=1.7)
        self.assertTrue((corrections == corrections[0]).all())
        self.assertAlmostEqual(corrections[0], 1.7)


if __name__ == "__main__":
    unittest.main()
