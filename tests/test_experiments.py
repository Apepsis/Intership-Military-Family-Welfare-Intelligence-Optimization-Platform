import tempfile
import unittest
from pathlib import Path

import numpy as np

from experiments.datasets import load_dataset
from experiments.run_experiment import run_config
from welfare.database import connect, migrate
from welfare.database.build import load_synthetic


class TestLoadDataset(unittest.TestCase):
    def test_synthetic(self):
        d = load_dataset("synthetic", dict(n=30, seed=1, regime="poisson", groups=3))
        self.assertEqual(d.shape, (30, 3))

    def test_madrid_and_nyc(self):
        for source in ("madrid", "nyc"):
            d = load_dataset(source)
            self.assertEqual(d.ndim, 2)
            self.assertGreater(d.shape[0], 0)

    def test_unknown_source_rejected(self):
        with self.assertRaises(ValueError):
            load_dataset("not_a_real_source")

    def test_peru_db_missing_file_raises_clear_error(self):
        with self.assertRaises(FileNotFoundError):
            load_dataset("peru_db", dict(db_path="does/not/exist.duckdb"))

    def test_peru_db_against_isolated_temp_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.duckdb"
            con = connect(db_path)
            migrate(con)
            load_synthetic(con, seed=3, poverty_csv=Path("does/not/exist.csv"))
            con.close()
            d = load_dataset("peru_db", dict(db_path=db_path, program_id=1))
            self.assertEqual(d.ndim, 2)
            self.assertTrue((d >= 0).all())


class TestRunConfig(unittest.TestCase):
    def _config(self, exp_type, extra_experiment=None):
        return dict(
            name=f"test_{exp_type}", seed=11,
            dataset=dict(source="synthetic", params=dict(n=40, regime="poisson", groups=3)),
            experiment=dict(type=exp_type, budget_fraction=0.7, params=extra_experiment or {}),
        )

    def test_baseline_comparison_runs(self):
        out = run_config(self._config("baseline_comparison"))
        names = [r["name"] for r in out["result"]]
        self.assertIn("leximin_max_min", names)

    def test_sensitivity_runs(self):
        out = run_config(self._config("sensitivity", dict(epsilons=[0.0, 0.3])))
        self.assertEqual(len(out["result"]), 2)

    def test_ablation_runs(self):
        out = run_config(self._config("ablation"))
        self.assertIn("baseline", out["result"])
        self.assertIn("variants", out["result"])

    def test_stress_runs(self):
        out = run_config(self._config("stress"))
        self.assertIn("negative_budget_must_be_rejected", out["result"])

    def test_bootstrap_runs(self):
        out = run_config(self._config("bootstrap", dict(n_boot=200)))
        self.assertIn("iid", out["result"])
        self.assertIn("block", out["result"])

    def test_unknown_experiment_type_rejected(self):
        with self.assertRaises(ValueError):
            run_config(self._config("not_a_real_type"))

    def test_reproducible_given_same_seed(self):
        cfg = self._config("baseline_comparison")
        out1 = run_config(cfg)
        out2 = run_config(cfg)
        self.assertEqual(out1["dataset_shape"], out2["dataset_shape"])
        self.assertEqual(
            [r["mean_objective"] for r in out1["result"]],
            [r["mean_objective"] for r in out2["result"]],
        )


if __name__ == "__main__":
    unittest.main()
