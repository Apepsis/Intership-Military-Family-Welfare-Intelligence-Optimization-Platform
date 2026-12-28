import tempfile
import unittest
from pathlib import Path

from welfare import kpis
from welfare.database import connect, migrate
from welfare.database.build import load_synthetic


class TestKPIs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmp.name) / "test.duckdb"
        cls.con = connect(cls.db_path)
        migrate(cls.con)
        load_synthetic(cls.con, seed=11, poverty_csv=Path("does/not/exist.csv"))

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def test_service_coverage_rate_bounded(self):
        df = kpis.service_coverage_rate(self.con)
        self.assertGreater(len(df), 0)
        self.assertTrue((df["value"] >= 0).all() and (df["value"] <= 1).all())

    def test_request_resolution_rate_is_complete_for_synthetic_generator(self):
        df = kpis.request_resolution_rate(self.con)
        # Documented limitation: the synthetic generator always resolves every
        # request, so this KPI is trivially 1.0 -- asserted here so a future
        # change to the generator (e.g. adding censored/in-progress cases) is
        # caught by this test failing, rather than silently changing behavior.
        self.assertTrue((df["value"] == 1.0).all())

    def test_administrative_backlog_nonnegative(self):
        df = kpis.administrative_backlog(self.con)
        self.assertTrue((df["value"] >= 0).all())

    def test_sla_compliance_rate_bounded(self):
        df = kpis.sla_compliance_rate(self.con, sla_days=7)
        self.assertTrue((df["value"] >= 0).all() and (df["value"] <= 1).all())

    def test_regional_budget_utilization_empty_without_data(self):
        df = kpis.regional_budget_utilization(self.con)
        self.assertEqual(len(df), 0)

    def test_compute_all_and_persist(self):
        df = kpis.compute_all(self.con)
        self.assertGreater(len(df), 0)
        kpis.persist(self.con, df)
        count = self.con.execute("SELECT COUNT(*) FROM institutional_kpis").fetchone()[0]
        self.assertEqual(count, len(df))

    def test_every_kpi_definition_is_documented(self):
        required_fields = {"numerator", "denominator", "unit", "source", "frequency", "assumptions", "missing_data", "limitations"}
        for name, defn in kpis.KPI_DEFINITIONS.items():
            self.assertTrue(required_fields <= set(defn.keys()), f"{name} missing documentation fields")


if __name__ == "__main__":
    unittest.main()
