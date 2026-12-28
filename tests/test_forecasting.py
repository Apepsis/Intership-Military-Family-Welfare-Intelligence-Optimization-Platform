import unittest
import numpy as np
from welfare import forecasting as fc


class TestForecasting(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        t = np.arange(120)
        self.series = np.clip(10 + 3 * np.sin(2 * np.pi * t / 7) + rng.poisson(2, size=120), 0, None).astype(float)

    def test_methods_reject_short_series(self):
        for fn in (fc.historical_mean, fc.naive, fc.seasonal_naive, fc.moving_average, fc.exponential_smoothing):
            with self.assertRaises(ValueError):
                fn(np.array([1.0, 2.0]), 1)

    def test_naive_returns_last_value(self):
        self.assertEqual(fc.naive(self.series, 3).tolist(), [self.series[-1]] * 3)

    def test_seasonal_naive_uses_season_lag(self):
        out = fc.seasonal_naive(self.series, horizon=1, season=7)
        self.assertEqual(out[0], self.series[-7])

    def test_rolling_origin_backtest_no_leakage(self):
        """Forecasts at an origin must not change if future values are mutated."""
        bt1 = fc.rolling_origin_backtest(self.series, fc.naive, min_train=40, horizon=1, step=10)
        mutated = self.series.copy()
        mutated[-1] = 10_000.0  # corrupt the very last observation
        bt2 = fc.rolling_origin_backtest(mutated, fc.naive, min_train=40, horizon=1, step=10)
        # All origins except possibly the last window should produce identical forecasts.
        pd_eq = (bt1["forecast"].iloc[:-1] == bt2["forecast"].iloc[:-1]).all()
        self.assertTrue(pd_eq)

    def test_evaluate_methods_reports_skill_vs_naive(self):
        df = fc.evaluate_methods(self.series, methods={"naive": fc.naive, "seasonal_naive": fc.seasonal_naive},
                                  min_train=40, horizon=1, step=10)
        self.assertIn("skill_vs_naive", df.columns)
        naive_row = df[df.method == "naive"].iloc[0]
        self.assertEqual(naive_row["skill_vs_naive"], 0.0)

    def test_poisson_regression_runs_and_is_nonnegative_in_expectation(self):
        preds = fc.poisson_regression(self.series, horizon=5)
        self.assertEqual(len(preds), 5)
        self.assertTrue((preds > 0).all())

    def test_poisson_regression_interval_contains_point_forecast(self):
        lo, hi = fc.poisson_regression_interval(self.series, horizon=3, coverage=0.90)
        point = fc.poisson_regression(self.series, horizon=3)
        self.assertTrue((lo <= point + 1e-6).all() and (point - 1e-6 <= hi).all())

    def test_sarima_runs(self):
        preds = fc.sarima(self.series, horizon=3)
        self.assertEqual(len(preds), 3)

    def test_gradient_boosting_runs(self):
        preds, importances = fc.gradient_boosting(self.series, horizon=3)
        self.assertEqual(len(preds), 3)
        self.assertEqual(len(importances), 8)  # 7 lags + 1 day-of-week feature

    def test_empirical_interval_widens_with_more_variable_residuals(self):
        tight = fc.empirical_interval(10.0, np.array([-1, 0, 1, -1, 1]))
        wide = fc.empirical_interval(10.0, np.array([-10, 0, 10, -10, 10]))
        self.assertGreater(wide[1] - wide[0], tight[1] - tight[0])


if __name__ == "__main__":
    unittest.main()
