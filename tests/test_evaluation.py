import unittest
import numpy as np
from welfare.evaluation.bootstrap import block_bootstrap_ci, iid_bootstrap_ci, optimal_block_length
from welfare.evaluation.complexity import profile_runtime, fit_power_law
from welfare.evaluation.ablation import run_ablation
from welfare.evaluation.stress import run_stress_battery, default_stress_scenarios
from welfare.model import solve


def _simulate_ar1(n, rho, sigma, seed):
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    innov_sd = sigma * np.sqrt(1 - rho ** 2)
    x[0] = rng.normal(0, sigma)
    for t in range(1, n):
        x[t] = rho * x[t - 1] + rng.normal(0, innov_sd)
    return x


class TestBootstrap(unittest.TestCase):
    def test_block_bootstrap_ci_wider_than_iid_for_autocorrelated_series(self):
        # i.i.d. resampling destroys autocorrelation and systematically underestimates
        # the variance of the mean for a positively-autocorrelated AR(1) series; the
        # block bootstrap should recover substantially more of the true variance,
        # producing a visibly wider (more honest) interval on the same data.
        x = _simulate_ar1(300, rho=0.7, sigma=1.0, seed=0)
        iid = iid_bootstrap_ci(x, n_boot=1500, seed=1)
        block = block_bootstrap_ci(x, n_boot=1500, seed=1)
        self.assertGreater(block["hi"] - block["lo"], iid["hi"] - iid["lo"])

    def test_point_estimates_match_the_statistic_on_original_series(self):
        x = np.arange(20, dtype=float)
        self.assertAlmostEqual(block_bootstrap_ci(x, n_boot=200)["point"], x.mean())
        self.assertAlmostEqual(iid_bootstrap_ci(x, n_boot=200)["point"], x.mean())

    def test_no_difference_for_iid_data_within_noise(self):
        # For genuinely independent data there is no autocorrelation to lose, so the
        # two methods should agree roughly (loose tolerance: both are stochastic).
        rng = np.random.default_rng(2)
        x = rng.normal(size=500)
        iid = iid_bootstrap_ci(x, n_boot=1000, seed=3)
        block = block_bootstrap_ci(x, n_boot=1000, seed=3)
        ratio = (block["hi"] - block["lo"]) / (iid["hi"] - iid["lo"])
        self.assertTrue(0.5 < ratio < 2.0)

    def test_rejects_too_short_series(self):
        with self.assertRaises(ValueError):
            block_bootstrap_ci([1, 2], n_boot=10)
        with self.assertRaises(ValueError):
            iid_bootstrap_ci([1], n_boot=10)

    def test_rejects_invalid_ci(self):
        with self.assertRaises(ValueError):
            block_bootstrap_ci(np.arange(20.0), ci=1.5)

    def test_optimal_block_length_grows_with_n(self):
        self.assertLessEqual(optimal_block_length(8), optimal_block_length(1000))


class TestComplexity(unittest.TestCase):
    def test_profile_runtime_returns_one_record_per_size(self):
        records = profile_runtime(lambda n: (n ** 2,), sizes=[1, 2, 3], make_args=lambda s: (s,))
        self.assertEqual([r["size"] for r in records], [1, 2, 3])
        self.assertTrue(all(r["seconds"] >= 0 for r in records))

    def test_fit_power_law_recovers_known_exponent(self):
        # A function that sleeps/works proportional to size^2 should fit exponent ~2.
        import time
        def quadratic_work(n):
            x = 0.0
            for _ in range(n * n * 200):
                x += 1
            return x
        records = profile_runtime(quadratic_work, sizes=[5, 10, 20, 40], make_args=lambda s: (s,), n_repeats=2)
        fit = fit_power_law(records)
        self.assertAlmostEqual(fit["exponent"], 2.0, delta=0.5)
        self.assertGreater(fit["r_squared"], 0.8)

    def test_fit_power_law_requires_enough_points(self):
        with self.assertRaises(ValueError):
            fit_power_law([dict(size=1, seconds=0.1), dict(size=2, seconds=0.2)])


class TestAblation(unittest.TestCase):
    def test_reports_delta_for_each_variant(self):
        rng = np.random.default_rng(0)
        d = rng.integers(0, 20, size=(20, 4))
        budget = 30
        baseline_kwargs = dict(d=d, budget=budget, tau=0.3, mode="expected", objective="mean")
        variants = dict(no_fairness=dict(tau=0.0, mode="none"))
        result = run_ablation(solve, baseline_kwargs, variants, metric=lambda r: r.objective)
        self.assertIn("no_fairness", result["variants"])
        v = result["variants"]["no_fairness"]
        self.assertIsNotNone(v["delta"])
        # Removing a binding fairness constraint can only help (or not change) the
        # mean-service objective.
        self.assertGreaterEqual(v["delta"], -1e-9)

    def test_handles_none_metric_without_crashing(self):
        rng = np.random.default_rng(0)
        d = rng.integers(0, 20, size=(20, 4))
        baseline_kwargs = dict(d=d, budget=5, tau=0.99, mode="expected", objective="mean")  # likely infeasible
        result = run_ablation(solve, baseline_kwargs, {"same": {}}, metric=lambda r: r.objective)
        self.assertIsNone(result["variants"]["same"]["relative_delta"]) if result["baseline"]["value"] is None else None


class TestStressBattery(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.d = self.rng.integers(0, 20, size=(20, 4))
        self.budget = 30

    def test_all_scenarios_run_without_unexpected_crash(self):
        battery = run_stress_battery(solve, self.d, self.budget, extra_kwargs=dict(objective="mean"))
        for name, rec in battery.items():
            self.assertFalse(rec["mismatch"], f"{name}: raised={rec['raised']} expect_error={rec['expect_error']}")

    def test_negative_budget_is_rejected(self):
        battery = run_stress_battery(solve, self.d, self.budget, extra_kwargs=dict(objective="mean"))
        self.assertTrue(battery["negative_budget_must_be_rejected"]["raised"])

    def test_zero_budget_yields_trivial_zero_objective(self):
        battery = run_stress_battery(solve, self.d, self.budget, extra_kwargs=dict(objective="mean"))
        self.assertEqual(battery["zero_budget"]["status"], "optimal")
        self.assertAlmostEqual(battery["zero_budget"]["objective"], 0.0)

    def test_default_scenarios_cover_expected_names(self):
        scenarios = default_stress_scenarios(self.d, self.budget)
        self.assertIn("negative_budget_must_be_rejected", scenarios)
        self.assertIn("zero_demand", scenarios)


if __name__ == "__main__":
    unittest.main()
