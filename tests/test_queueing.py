import unittest
import numpy as np
from welfare.simulation.queueing import (
    mm1, mmc, erlang_c, general_service, variable_arrival, administrative_pipeline, PIPELINE_STAGES,
)


class TestErlangC(unittest.TestCase):
    def test_rejects_unstable_queue(self):
        with self.assertRaises(ValueError):
            erlang_c(arrival_rate=10.0, service_rate=1.0, servers=2)

    def test_single_server_matches_mm1_formula(self):
        # Erlang-C with c=1 must reduce to the plain M/M/1 Wq formula.
        lam, mu = 3.0, 4.0
        e = erlang_c(lam, mu, 1)
        rho = lam / mu
        self.assertAlmostEqual(e["Wq"], rho / (mu - lam), places=9)


class TestMM1(unittest.TestCase):
    def test_rejects_unstable(self):
        with self.assertRaises(ValueError):
            mm1(arrival_rate=5.0, service_rate=4.0, sim_time=10)

    def test_long_run_matches_theory_within_tolerance(self):
        r = mm1(arrival_rate=3.0, service_rate=4.0, sim_time=50_000, warmup=500, seed=1)
        self.assertAlmostEqual(r.mean_wait, r.theoretical["Wq"], delta=0.05)
        self.assertAlmostEqual(r.mean_queue_length, r.theoretical["Lq"], delta=0.15)
        self.assertAlmostEqual(r.utilization, r.theoretical["rho"], delta=0.02)

    def test_throughput_near_arrival_rate_in_stable_system(self):
        r = mm1(arrival_rate=3.0, service_rate=4.0, sim_time=30_000, warmup=500, seed=2)
        self.assertAlmostEqual(r.throughput, 3.0, delta=0.1)

    def test_deterministic_given_seed(self):
        r1 = mm1(2.0, 3.0, sim_time=5000, seed=42)
        r2 = mm1(2.0, 3.0, sim_time=5000, seed=42)
        self.assertEqual(r1.mean_wait, r2.mean_wait)
        self.assertEqual(r1.n_completions, r2.n_completions)


class TestMMc(unittest.TestCase):
    def test_matches_erlang_c_within_tolerance(self):
        r = mmc(arrival_rate=8.0, service_rate=3.0, servers=3, sim_time=50_000, warmup=500, seed=3)
        self.assertAlmostEqual(r.mean_wait, r.theoretical["Wq"], delta=0.05)
        self.assertAlmostEqual(r.utilization, r.theoretical["rho"], delta=0.02)

    def test_more_servers_reduces_wait(self):
        r_few = mmc(arrival_rate=8.0, service_rate=3.0, servers=3, sim_time=50_000, warmup=1000, seed=4)
        r_many = mmc(arrival_rate=8.0, service_rate=3.0, servers=6, sim_time=50_000, warmup=1000, seed=4)
        self.assertLess(r_many.mean_wait, r_few.mean_wait)


class TestGeneralService(unittest.TestCase):
    def test_deterministic_service_matches_pollaczek_khinchine(self):
        mu = 4.0
        mean_s = 1.0 / mu
        r = general_service(arrival_rate=3.0, service_time_sampler=lambda rng: mean_s, servers=1,
                             sim_time=50_000, warmup=500, seed=5, service_mean=mean_s, service_m2=mean_s ** 2)
        self.assertAlmostEqual(r.mean_wait, r.theoretical["Wq"], delta=0.03)

    def test_md1_waits_less_than_mm1_same_mean(self):
        # Pollaczek-Khinchine: lower service-time variance (deterministic) strictly
        # reduces mean wait relative to exponential service at the same mean rate.
        mu = 4.0
        rng_mm1 = mm1(arrival_rate=3.0, service_rate=mu, sim_time=30_000, warmup=500, seed=6)
        r_md1 = general_service(arrival_rate=3.0, service_time_sampler=lambda rng: 1.0 / mu, servers=1,
                                 sim_time=30_000, warmup=500, seed=6, service_mean=1 / mu, service_m2=(1 / mu) ** 2)
        self.assertLess(r_md1.mean_wait, rng_mm1.mean_wait)

    def test_no_theoretical_without_moments_or_for_c_greater_than_1(self):
        r = general_service(arrival_rate=1.0, service_time_sampler=lambda rng: rng.uniform(0.1, 0.5), servers=2,
                             sim_time=1000, seed=7)
        self.assertEqual(r.theoretical, {})


class TestVariableArrival(unittest.TestCase):
    def test_runs_and_respects_upper_bound_rate(self):
        rate_fn = lambda t: 2.0 + 1.5 * np.sin(2 * np.pi * t / 24)
        r = variable_arrival(rate_fn, rate_upper_bound=3.6, service_time_sampler=lambda rng: rng.exponential(0.25),
                              servers=1, sim_time=2000, warmup=50, seed=8)
        self.assertGreater(r.n_arrivals, 0)
        self.assertEqual(r.theoretical, {})

    def test_deterministic_given_seed(self):
        rate_fn = lambda t: 2.0
        r1 = variable_arrival(rate_fn, 2.0, lambda rng: 0.3, 1, sim_time=500, seed=9)
        r2 = variable_arrival(rate_fn, 2.0, lambda rng: 0.3, 1, sim_time=500, seed=9)
        self.assertEqual(r1.n_arrivals, r2.n_arrivals)
        self.assertEqual(r1.mean_wait, r2.mean_wait)


class TestAdministrativePipeline(unittest.TestCase):
    def test_rejects_wrong_stage_count(self):
        with self.assertRaises(ValueError):
            administrative_pipeline(1.0, [1, 2, 3], [1, 1, 1], sim_time=100)

    def test_runs_and_reports_all_stages(self):
        pipe = administrative_pipeline(arrival_rate=2.0, stage_service_rates=[5, 4, 6, 3, 5],
                                        stage_servers=[1, 1, 2, 1, 1], sim_time=5000, warmup=200, seed=10)
        self.assertEqual(set(pipe["stages"].keys()), set(PIPELINE_STAGES))
        self.assertIn(pipe["bottleneck"], PIPELINE_STAGES)
        self.assertGreater(pipe["end_to_end_sojourn"], 0)

    def test_end_to_end_sojourn_exceeds_any_single_stage_wait(self):
        pipe = administrative_pipeline(arrival_rate=2.0, stage_service_rates=[5, 4, 6, 3, 5],
                                        stage_servers=[1, 1, 2, 1, 1], sim_time=5000, warmup=200, seed=11)
        max_stage_wait = max(s["mean_wait"] for s in pipe["stages"].values())
        self.assertGreaterEqual(pipe["end_to_end_sojourn"], max_stage_wait)

    def test_bottleneck_is_the_highest_utilization_stage(self):
        pipe = administrative_pipeline(arrival_rate=2.0, stage_service_rates=[5, 4, 6, 3, 5],
                                        stage_servers=[1, 1, 2, 1, 1], sim_time=5000, warmup=200, seed=12)
        utils = {name: s["utilization"] for name, s in pipe["stages"].items()}
        self.assertEqual(pipe["bottleneck"], max(utils, key=utils.get))

    def test_deterministic_given_seed(self):
        kwargs = dict(arrival_rate=2.0, stage_service_rates=[5, 4, 6, 3, 5], stage_servers=[1, 1, 2, 1, 1],
                      sim_time=2000, warmup=100, seed=13)
        p1 = administrative_pipeline(**kwargs)
        p2 = administrative_pipeline(**kwargs)
        self.assertEqual(p1["end_to_end_sojourn"], p2["end_to_end_sojourn"])
        self.assertEqual(p1["bottleneck"], p2["bottleneck"])


if __name__ == "__main__":
    unittest.main()
