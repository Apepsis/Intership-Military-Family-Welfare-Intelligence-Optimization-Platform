import unittest
import numpy as np
from welfare.optimization.robust import exposure, worst_case_unmet, corner_scenarios, solve_budgeted_robust


class TestExposure(unittest.TestCase):
    def test_bounds(self):
        rng = np.random.default_rng(0)
        d_hat = rng.integers(0, 50, size=10)
        dev = rng.integers(0, 20, size=10)
        x = rng.integers(0, 60, size=10)
        e = exposure(x, d_hat, dev)
        self.assertTrue((e >= 0).all())
        self.assertTrue((e <= dev).all())

    def test_zero_when_fully_covered(self):
        # x already covers the worst case d_hat+dev -> no exposure.
        d_hat, dev = np.array([10]), np.array([5])
        self.assertEqual(exposure(np.array([15]), d_hat, dev)[0], 0)

    def test_full_when_x_below_nominal(self):
        d_hat, dev = np.array([10]), np.array([5])
        self.assertEqual(exposure(np.array([3]), d_hat, dev)[0], 5)


class TestWorstCaseUnmetMatchesEnumeration(unittest.TestCase):
    def test_matches_corner_scenario_enumeration_for_arbitrary_x(self):
        rng = np.random.default_rng(5)
        for _ in range(10):
            g = rng.integers(2, 6)
            d_hat = rng.integers(0, 30, size=g)
            dev = rng.integers(0, 15, size=g)
            x = rng.integers(0, 40, size=g)
            gamma = int(rng.integers(0, g + 1))
            wcu = worst_case_unmet(x, d_hat, dev, gamma)
            scen = corner_scenarios(d_hat, dev, gamma)
            enum_max_unmet = np.maximum(0, scen - x).sum(axis=1).max()
            self.assertAlmostEqual(wcu, enum_max_unmet)

    def test_gamma_zero_is_nominal_unmet(self):
        d_hat, dev, x = np.array([10, 5]), np.array([3, 2]), np.array([8, 8])
        self.assertAlmostEqual(worst_case_unmet(x, d_hat, dev, 0), float(np.maximum(0, d_hat - x).sum()))

    def test_fractional_gamma_interpolates_monotonically(self):
        d_hat, dev, x = np.array([10, 20, 5]), np.array([5, 5, 5]), np.array([5, 10, 5])
        vals = [worst_case_unmet(x, d_hat, dev, g) for g in (0, 0.5, 1, 1.5, 2, 3)]
        self.assertTrue(all(a <= b + 1e-9 for a, b in zip(vals, vals[1:])))

    def test_rejects_out_of_range_gamma(self):
        with self.assertRaises(ValueError):
            worst_case_unmet(np.array([1, 2]), np.array([1, 1]), np.array([1, 1]), gamma=3)


class TestSolveBudgetedRobust(unittest.TestCase):
    def test_optimal_and_internally_consistent(self):
        d_hat, dev = np.array([10, 20, 5, 15]), np.array([3, 8, 2, 5])
        sol, unmet = solve_budgeted_robust(d_hat, dev, budget=40, gamma=2)
        self.assertEqual(sol.status, "optimal")
        self.assertLessEqual(int(sol.slots.sum()), 40)
        self.assertAlmostEqual(unmet, worst_case_unmet(sol.slots, d_hat, dev, 2))

    def test_gamma_zero_matches_deterministic_nominal_problem(self):
        # With gamma=0 there is exactly one corner scenario (D=d_hat): the robust
        # solution should serve demand optimally under the nominal values alone.
        d_hat, dev = np.array([10, 20, 5]), np.array([4, 4, 4])
        sol, _ = solve_budgeted_robust(d_hat, dev, budget=35, gamma=0)
        self.assertEqual(sol.status, "optimal")
        self.assertEqual(sol.objective, float(np.minimum(sol.slots, d_hat).sum()))

    def test_more_budget_gamma_never_improves_worst_case_served(self):
        d_hat, dev = np.array([10, 20, 5, 8]), np.array([3, 8, 2, 4])
        sol_low, _ = solve_budgeted_robust(d_hat, dev, budget=43, gamma=0)
        sol_high, _ = solve_budgeted_robust(d_hat, dev, budget=43, gamma=4)
        self.assertLessEqual(sol_high.objective, sol_low.objective + 1e-9)

    def test_rejects_huge_combinatorial_enumeration(self):
        d_hat = np.zeros(40, dtype=int)
        dev = np.zeros(40, dtype=int)
        with self.assertRaises(ValueError):
            corner_scenarios(d_hat, dev, gamma=20, max_scenarios=1000)


if __name__ == "__main__":
    unittest.main()
