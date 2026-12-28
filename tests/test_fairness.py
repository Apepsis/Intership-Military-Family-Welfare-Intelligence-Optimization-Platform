import itertools
import unittest
import numpy as np
from welfare.model import solve as model_solve, allocate_baseline
from welfare.fairness import (
    regional_disparity_metric, leximin_fair_allocation, price_of_fairness, compare_fairness_strategies,
)


def _worst_ratio(x, d):
    mean_d = d.mean(axis=0)
    served = np.minimum(d, x).mean(axis=0)
    return (served / mean_d).min()


class TestRegionalDisparityMetric(unittest.TestCase):
    def test_zero_when_all_groups_equally_covered(self):
        d = np.array([[10, 10], [10, 10]])
        x = np.array([5, 5])
        self.assertAlmostEqual(regional_disparity_metric(x, d), 0.0)

    def test_positive_when_unequal(self):
        d = np.array([[10, 10], [10, 10]])
        x = np.array([10, 2])
        self.assertGreater(regional_disparity_metric(x, d), 0.0)

    def test_none_when_no_group_has_demand(self):
        d = np.zeros((3, 2), dtype=int)
        self.assertIsNone(regional_disparity_metric(np.array([1, 1]), d))


class TestLeximinFairAllocation(unittest.TestCase):
    def test_dominates_worst_ratio_of_brute_force_search(self):
        # Small enough to enumerate every integer allocation exactly.
        d = np.array([[8, 2], [3, 9], [6, 4]])
        budget = 8
        sol, ratios, rounds = leximin_fair_allocation(d, budget)
        self.assertEqual(sol.status, "optimal")
        self.assertLessEqual(int(sol.slots.sum()), budget)
        best_brute_force = max(
            _worst_ratio(np.array(x), d)
            for x in itertools.product(range(budget + 1), repeat=2) if sum(x) <= budget
        )
        self.assertAlmostEqual(_worst_ratio(sol.slots, d), best_brute_force)

    def test_beats_or_matches_equal_and_proportional_on_worst_ratio(self):
        rng = np.random.default_rng(4)
        d = rng.integers(0, 20, size=(25, 5))
        budget = 40
        sol, _, _ = leximin_fair_allocation(d, budget)
        leximin_worst = _worst_ratio(sol.slots, d)
        for method in ("equal", "proportional"):
            baseline = allocate_baseline(d, budget, method)
            self.assertGreaterEqual(leximin_worst, _worst_ratio(baseline.slots, d) - 1e-9)

    def test_respects_budget_and_is_deterministic(self):
        rng = np.random.default_rng(9)
        d = rng.integers(0, 15, size=(10, 3))
        budget = 15
        sol1, r1, _ = leximin_fair_allocation(d, budget)
        sol2, r2, _ = leximin_fair_allocation(d, budget)
        self.assertLessEqual(int(sol1.slots.sum()), budget)
        np.testing.assert_array_equal(sol1.slots, sol2.slots)

    def test_zero_demand_groups_fall_back_to_equal_split(self):
        d = np.zeros((5, 3), dtype=int)
        sol, ratios, rounds = leximin_fair_allocation(d, 9)
        self.assertEqual(int(sol.slots.sum()), 9)
        self.assertIsNone(ratios)
        self.assertEqual(rounds, 0)


class TestPriceOfFairness(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(7)
        self.d = self.rng.integers(0, 20, size=(20, 4))
        self.budget = 30

    def test_zero_when_fair_solution_is_the_unconstrained_optimum(self):
        optimal = model_solve(self.d, self.budget, objective="mean")
        pof = price_of_fairness(self.d, self.budget, fair_solution=optimal)
        self.assertAlmostEqual(pof, 0.0, places=6)

    def test_nonnegative_for_a_constrained_solution(self):
        constrained = model_solve(self.d, self.budget, tau=0.3, mode="expected", objective="mean")
        self.assertEqual(constrained.status, "optimal")
        pof = price_of_fairness(self.d, self.budget, fair_solution=constrained)
        self.assertGreaterEqual(pof, -1e-9)

    def test_requires_fair_solution_or_tau(self):
        with self.assertRaises(ValueError):
            price_of_fairness(self.d, self.budget)


class TestCompareFairnessStrategies(unittest.TestCase):
    def test_returns_all_strategies_with_consistent_fields(self):
        rng = np.random.default_rng(1)
        d = rng.integers(0, 20, size=(20, 4))
        recs = compare_fairness_strategies(d, 30, tau=0.5)
        names = [r["name"] for r in recs]
        self.assertEqual(names, ["equal", "proportional", "expected_coverage", "robust_coverage", "leximin_max_min"])
        for r in recs:
            if r["status"] in ("optimal", "feasible", "limit"):
                self.assertIsNotNone(r["mean_objective"])
                self.assertIsNotNone(r["worst_group_ratio"])

    def test_leximin_has_best_or_tied_worst_group_ratio_among_strategies(self):
        rng = np.random.default_rng(2)
        d = rng.integers(0, 20, size=(20, 4))
        recs = compare_fairness_strategies(d, 30, tau=0.5)
        leximin = next(r for r in recs if r["name"] == "leximin_max_min")
        for r in recs:
            if r["worst_group_ratio"] is not None:
                self.assertGreaterEqual(leximin["worst_group_ratio"], r["worst_group_ratio"] - 1e-9)


if __name__ == "__main__":
    unittest.main()
