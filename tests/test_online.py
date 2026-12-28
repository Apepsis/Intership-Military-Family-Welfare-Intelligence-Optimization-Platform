import unittest
import numpy as np
from welfare.online import allocate_online,run,panel_metrics
from welfare.data import synthetic

ALL_MODES=("fcfs","projected_proportional","guardrail","forecast_based","learning_augmented")

class OnlineTests(unittest.TestCase):
    def test_allocation_invariants(self):
        d=np.array([4,1,9]);order=[2,1,0];f=np.array([5.,4.,4.])
        for mode in ALL_MODES:
            x=allocate_online(d,order,8,f,mode)
            self.assertTrue((x<=d).all());self.assertLessEqual(x.sum(),8)
    def test_no_future_realization_leakage(self):
        for mode in ALL_MODES:
            a=allocate_online([4,1,9],[0,1,2],8,[4,4,4],mode)
            b=allocate_online([4,90,1],[0,1,2],8,[4,4,4],mode)
            self.assertEqual(a[0],b[0])
    def test_reproducibility(self):
        train=synthetic(60,1);test=synthetic(40,2)
        self.assertEqual(run(train,test,50),run(train,test,50))
    def test_learning_augmented_trust_zero_matches_fcfs(self):
        d=np.array([4,1,9]);order=[2,1,0];f=np.array([5.,4.,4.])
        a=allocate_online(d,order,8,f,"fcfs")
        b=allocate_online(d,order,8,f,"learning_augmented",trust=0.0)
        np.testing.assert_array_equal(a,b)
    def test_learning_augmented_trust_one_matches_forecast_based(self):
        d=np.array([4,1,9]);order=[2,1,0];f=np.array([5.,4.,4.])
        a=allocate_online(d,order,8,f,"forecast_based")
        b=allocate_online(d,order,8,f,"learning_augmented",trust=1.0)
        np.testing.assert_array_equal(a,b)
    def test_rejects_invalid_trust(self):
        with self.assertRaises(ValueError):
            allocate_online([4,1,9],[0,1,2],8,[4,4,4],"learning_augmented",trust=1.5)
    def test_forecast_based_quota_sums_to_budget_or_demand(self):
        # With abundant demand everywhere, the forecast-based policy should exhaust its
        # fixed per-group quota (which itself sums to exactly the budget).
        d=np.array([100,100,100]);order=[0,1,2];f=np.array([1.,1.,1.])
        x=allocate_online(d,order,9,f,"forecast_based")
        self.assertEqual(x.sum(),9)

class PanelMetricsTests(unittest.TestCase):
    def test_competitive_ratio_is_one_when_served_matches_oracle(self):
        d=np.array([[3,2],[4,1]]);served=np.array([[3,2],[4,1]])  # oracle=min(total,b)=5 each row, matched
        m=panel_metrics(d,served,5)
        self.assertAlmostEqual(m["mean_competitive_ratio_vs_oracle"],1.0)
        self.assertAlmostEqual(m["mean_regret_vs_oracle"],0.0)
    def test_competitive_ratio_and_regret_bounded_for_any_real_policy_output(self):
        # Use actual allocate_online outputs (guaranteed <= demand and <= budget per
        # instance by its own assertion) rather than a fabricated served array, so the
        # oracle bound (min(total demand, budget)) is a meaningful comparison.
        rng=np.random.default_rng(0)
        d=rng.integers(0,20,size=(30,4));budget=15
        orders=[rng.permutation(4) for _ in d]
        f=d.mean(axis=0)
        served=np.array([allocate_online(row,o,budget,f,"fcfs") for row,o in zip(d,orders)])
        m=panel_metrics(d,served,budget)
        self.assertGreaterEqual(m["worst_case_competitive_ratio_vs_oracle"],0.0)
        self.assertLessEqual(m["mean_competitive_ratio_vs_oracle"],1.0+1e-9)
        self.assertGreaterEqual(m["mean_regret_vs_oracle"],-1e-9)
    def test_run_includes_new_policies(self):
        train=synthetic(60,1);test=synthetic(40,2)
        out=run(train,test,50)
        for mode in ALL_MODES:
            self.assertIn(mode,out)
            self.assertIn("mean_competitive_ratio_vs_oracle",out[mode])

if __name__=="__main__":unittest.main()
