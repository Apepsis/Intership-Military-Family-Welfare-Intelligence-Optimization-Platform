import itertools
import unittest
import numpy as np
from welfare.optimization.stochastic import (
    monte_carlo_evaluate, chance_constrained_quota_marginal, joint_chance_constrained,
)


class TestMonteCarlo(unittest.TestCase):
    def test_matches_analytic_for_deterministic_demand(self):
        # D is a constant 5 with probability 1: E[min(x,D)] = min(x,5) exactly.
        x = np.array([3.0, 8.0])
        res = monte_carlo_evaluate(x, lambda rng: np.array([5.0, 5.0]), n_draws=200, seed=0)
        self.assertAlmostEqual(res["mean_served"], 8.0)
        self.assertAlmostEqual(res["mean_unmet"], 2.0)

    def test_rejects_over_budget_allocation(self):
        with self.assertRaises(ValueError):
            monte_carlo_evaluate(np.array([10.0]), lambda rng: np.array([1.0]), n_draws=10, budget=5)

    def test_ci_widens_with_fewer_draws(self):
        rng_sampler = lambda rng: rng.poisson(10, size=3)
        x = np.array([8.0, 8.0, 8.0])
        wide = monte_carlo_evaluate(x, rng_sampler, n_draws=30, seed=1)
        narrow = monte_carlo_evaluate(x, rng_sampler, n_draws=5000, seed=1)
        width_wide = wide["mean_served_ci95"][1] - wide["mean_served_ci95"][0]
        width_narrow = narrow["mean_served_ci95"][1] - narrow["mean_served_ci95"][0]
        self.assertGreater(width_wide, width_narrow)


class TestMarginalChanceConstraint(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(3)
        self.d = self.rng.poisson(10, size=(50, 4))

    def test_epsilon_zero_matches_robust_max(self):
        q = chance_constrained_quota_marginal(self.d, tau=0.8, epsilon=0.0)
        expected = np.ceil(0.8 * self.d.max(axis=0) - 1e-9).astype(int)
        np.testing.assert_array_equal(q, expected)

    def test_quota_is_monotone_in_epsilon(self):
        # A looser (larger) violation allowance can only lower or keep the quota.
        q_tight = chance_constrained_quota_marginal(self.d, tau=0.8, epsilon=0.02)
        q_loose = chance_constrained_quota_marginal(self.d, tau=0.8, epsilon=0.3)
        self.assertTrue((q_loose <= q_tight).all())

    def test_quota_achieves_declared_coverage_empirically(self):
        tau, epsilon = 0.7, 0.2
        q = chance_constrained_quota_marginal(self.d, tau, epsilon)
        for g in range(self.d.shape[1]):
            violation_rate = (q[g] < tau * self.d[:, g]).mean()
            self.assertLessEqual(violation_rate, epsilon + 1e-9)

    def test_rejects_invalid_parameters(self):
        with self.assertRaises(ValueError):
            chance_constrained_quota_marginal(self.d, tau=1.5, epsilon=0.1)
        with self.assertRaises(ValueError):
            chance_constrained_quota_marginal(self.d, tau=0.5, epsilon=1.0)


class TestJointChanceConstrainedMILP(unittest.TestCase):
    def test_against_brute_force_enumeration(self):
        rng = np.random.default_rng(7)
        d = rng.integers(0, 6, size=(6, 2))
        budget, tau, epsilon = 6, 0.6, 0.2
        max_violations = int(np.floor(epsilon * d.shape[0]))
        sol, violated = joint_chance_constrained(d, budget, tau, epsilon)
        self.assertEqual(sol.status, "optimal")

        def feasible(x):
            viol = (np.array(x)[None, :] < tau * d).any(axis=1).sum()
            return viol <= max_violations

        best = min(
            (sum(x) for x in itertools.product(range(budget + 1), repeat=2)
             if sum(x) <= budget and feasible(x)),
            default=None,
        )
        self.assertIsNotNone(best)
        self.assertEqual(int(sol.slots.sum()), best)
        self.assertTrue(feasible(sol.slots))

    def test_infeasible_when_violation_budget_too_small_and_demand_unbounded(self):
        d = np.array([[0, 100], [0, 100], [0, 100]])
        sol, _ = joint_chance_constrained(d, budget=1, tau=1.0, epsilon=0.0)
        self.assertEqual(sol.status, "infeasible")


if __name__ == "__main__":
    unittest.main()
