import tempfile
import unittest
from pathlib import Path

from welfare.database import connect, migrate
from welfare.database.build import load_regional_statistics, load_synthetic


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.duckdb"
        self.con = connect(self.db_path)
        migrate(self.con)

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def test_migrate_creates_all_tables(self):
        tables = {r[0] for r in self.con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='main'").fetchall()}
        expected = {"beneficiary_groups", "service_programs", "service_capacity", "service_requests",
                    "administrative_workflows", "case_status_history", "service_outcomes",
                    "regional_statistics", "budget_allocations", "institutional_kpis",
                    "demand_scenarios", "optimization_results"}
        self.assertTrue(expected <= tables)

    def test_migrate_idempotent(self):
        applied_again = migrate(self.con)
        self.assertEqual(applied_again, ["0001_init.sql"])

    def test_regional_statistics_rejects_duplicate(self):
        poverty_csv = Path(self.tmp.name) / "poverty.csv"
        poverty_csv.write_text("department,year,monetary_poverty_incidence_pct\nLima,2024,20.0\n", encoding="utf-8")
        load_regional_statistics(self.con, poverty_csv)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM regional_statistics").fetchone()[0], 1)
        with self.assertRaises(Exception):
            load_regional_statistics(self.con, poverty_csv)

    def test_load_synthetic_referential_integrity(self):
        report = load_synthetic(self.con, seed=7, poverty_csv=Path("does/not/exist.csv"))
        self.assertEqual(report["groups"], 5)
        self.assertEqual(report["programs"], 8)
        orphan_requests = self.con.execute(
            "SELECT COUNT(*) FROM service_requests r LEFT JOIN service_programs p "
            "ON r.program_id=p.program_id WHERE p.program_id IS NULL").fetchone()[0]
        self.assertEqual(orphan_requests, 0)
        every_request_has_five_stages = self.con.execute(
            "SELECT COUNT(*) FROM (SELECT request_id, COUNT(*) c FROM administrative_workflows "
            "GROUP BY request_id HAVING c != 5)").fetchone()[0]
        self.assertEqual(every_request_has_five_stages, 0)
        served_ratio = self.con.execute(
            "SELECT AVG(CASE WHEN served THEN 1.0 ELSE 0.0 END) FROM service_outcomes").fetchone()[0]
        self.assertTrue(0.5 < served_ratio < 1.0)


if __name__ == "__main__":
    unittest.main()
