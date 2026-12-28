import unittest
import numpy as np
from welfare.model import solve as model_solve
from welfare.optimization.multiobjective import (
    pareto_filter, epsilon_constraint_frontier, weighted_sum_milp, weighted_sum_frontier,
)


class TestParetoFilter(unittest.TestCase):
    def test_simple_2d_case(self):
        pts = [(1, 2), (2, 1), (1, 1), (3, 3), (0, 0)]
        keep = pareto_filter(pts, ["max", "max"])
        np.testing.assert_array_equal(keep, [False, False, False, True, False])

    def test_min_direction(self):
        pts = [(1, 1), (2, 2), (0, 0)]
        keep = pareto_filter(pts, ["min", "min"])
        np.testing.assert_array_equal(keep, [False, False, True])

    def test_rejects_bad_directions(self):
        with self.assertRaises(ValueError):
            pareto_filter([(1, 1)], ["max"])  # 2 columns, only 1 direction given
        with self.assertRaises(ValueError):
            pareto_filter([(1, 1)], ["up", "max"])  # unrecognized direction

    def test_three_objectives(self):
        pts = [(1, 1, 1), (2, 2, 2), (2, 1, 1), (1, 2, 1)]
        keep = pareto_filter(pts, ["max", "max", "max"])
        np.testing.assert_array_equal(keep, [False, True, False, False])


class TestEpsilonConstraintFrontier(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.d = self.rng.integers(0, 20, size=(20, 4))
        self.budget = 30

    def test_higher_epsilon_never_increases_mean_objective(self):
        recs = epsilon_constraint_frontier(self.d, self.budget, epsilons=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
        feasible = [r for r in recs if r["status"] == "optimal"]
        feasible.sort(key=lambda r: r["epsilon"])
        for a, b in zip(feasible, feasible[1:]):
            self.assertLessEqual(b["mean_objective"], a["mean_objective"] + 1e-6)

    def test_epsilon_zero_matches_unconstrained_mean_objective(self):
        recs = epsilon_constraint_frontier(self.d, self.budget, epsilons=[0.0])
        unconstrained = model_solve(self.d, self.budget, objective="mean")
        self.assertAlmostEqual(recs[0]["mean_objective"], unconstrained.objective)

    def test_price_of_fairness_is_nonnegative(self):
        recs = epsilon_constraint_frontier(self.d, self.budget, epsilons=[0.0, 0.3, 0.5])
        for r in recs:
            if r.get("price_of_fairness_to_next") is not None:
                self.assertGreaterEqual(r["price_of_fairness_to_next"], -1e-9)

    def test_infeasible_epsilon_reported_not_hidden(self):
        recs = epsilon_constraint_frontier(self.d, self.budget, epsilons=[0.99])
        self.assertEqual(recs[0]["status"], "infeasible")
        self.assertIsNone(recs[0]["mean_objective"])


class TestWeightedSumMILP(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.d = self.rng.integers(0, 20, size=(20, 4))
        self.budget = 30

    def test_pure_overall_ratio_matches_model_mean_objective(self):
        sol, metrics = weighted_sum_milp(self.d, self.budget, w_overall=1.0, w_worst=0.0, w_disparity=0.0)
        baseline = model_solve(self.d, self.budget, objective="mean")
        np.testing.assert_array_equal(sol.slots, baseline.slots)

    def test_metrics_are_internally_consistent(self):
        sol, metrics = weighted_sum_milp(self.d, self.budget, w_overall=1.0, w_worst=2.0, w_disparity=1.0)
        self.assertEqual(sol.status, "optimal")
        served = np.minimum(self.d, sol.slots).mean(axis=0)
        mean_d = self.d.mean(axis=0)
        ratios = served[mean_d > 0] / mean_d[mean_d > 0]
        self.assertAlmostEqual(metrics["worst_group_ratio"], ratios.min())
        self.assertAlmostEqual(metrics["max_group_ratio"], ratios.max())
        self.assertAlmostEqual(metrics["disparity"], ratios.max() - ratios.min())
        self.assertTrue(0 <= metrics["overall_ratio"] <= 1)

    def test_higher_fairness_weight_reduces_disparity(self):
        _, fair_metrics = weighted_sum_milp(self.d, self.budget, w_overall=1.0, w_worst=0.0, w_disparity=10.0)
        _, unfair_metrics = weighted_sum_milp(self.d, self.budget, w_overall=1.0, w_worst=0.0, w_disparity=0.0)
        self.assertLessEqual(fair_metrics["disparity"], unfair_metrics["disparity"] + 1e-9)


class TestWeightedSumFrontier(unittest.TestCase):
    def test_frontier_is_pareto_consistent(self):
        rng = np.random.default_rng(3)
        d = rng.integers(0, 20, size=(15, 3))
        budget = 20
        grid = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1), (1, 2, 0.5)]
        recs = weighted_sum_frontier(d, budget, grid)
        self.assertGreater(len(recs), 0)
        pts = [(r["overall_ratio"], r["worst_group_ratio"], -r["disparity"]) for r in recs]
        expected = pareto_filter(pts, ["max", "max", "max"])
        np.testing.assert_array_equal([r["pareto_optimal"] for r in recs], expected)


if __name__ == "__main__":
    unittest.main()
