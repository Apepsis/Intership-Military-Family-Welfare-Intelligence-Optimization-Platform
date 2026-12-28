import csv
import itertools
import tempfile
import unittest
from pathlib import Path
import numpy as np
from welfare.model import validate,coverage_lower_bounds,greedy,solve,allocate_baseline
from welfare.metrics import evaluate,paired_ci
from welfare.data import synthetic,load_panel,split_panel
from welfare.acquire import day,norm

class TestModels(unittest.TestCase):
    def setUp(self):
        self.d=np.array([[3,1],[1,4],[2,3]])
        self.b=4
    def test_invalid(self):
        for d in ([[1,-1]],[[1.5,2]],[[float("nan"),2]],[]):
            with self.assertRaises(ValueError): validate(d,3)
        with self.assertRaises(ValueError): validate(self.d,-1)
    def test_baseline_capacity(self):
        for m in ("equal","proportional"):
            x=allocate_baseline(self.d,self.b,m).slots
            self.assertEqual(x.sum(),self.b)
    def test_exact_greedy_and_milp_against_enumeration(self):
        for mode in ("none","expected","robust"):
            tau=.25
            lower=coverage_lower_bounds(self.d,tau,mode)
            feasible=[np.array(x) for x in itertools.product(range(self.b+1),repeat=2) if sum(x)<=self.b and (np.array(x)>=lower).all()]
            opt=max(np.minimum(self.d,x).sum() for x in feasible)
            for res in (greedy(self.d,self.b,tau,mode),solve(self.d,self.b,tau,mode)):
                self.assertEqual(res.status,"optimal")
                self.assertEqual(np.minimum(self.d,res.slots).sum(),opt)
    def test_random_exact(self):
        rng=np.random.default_rng(4)
        for _ in range(12):
            d=rng.integers(0,7,size=(4,3));b=8
            for mode in ("expected","robust"):
                a=greedy(d,b,.4,mode);c=solve(d,b,.4,mode)
                self.assertEqual(a.status,c.status)
                if a.slots is not None:
                    self.assertEqual(np.minimum(d,a.slots).sum(),np.minimum(d,c.slots).sum())
    def test_infeasible_robust(self):
        self.assertEqual(greedy(self.d,1,.9,"robust").status,"infeasible")
        self.assertEqual(solve(self.d,1,.9,"robust").status,"infeasible")
    def test_cvar_worst_against_enumeration(self):
        xs=[np.array(x) for x in itertools.product(range(5),repeat=2) if sum(x)<=4]
        a=solve(self.d,4,objective="cvar",alpha=.8)
        b=solve(self.d,4,objective="worst")
        self.assertEqual(a.status,"optimal");self.assertEqual(b.status,"optimal")
        self.assertAlmostEqual(evaluate(self.d,a.slots,4,alpha=.8)["cvar_unserved"],min(evaluate(self.d,x,4,alpha=.8)["cvar_unserved"] for x in xs))
        self.assertEqual(np.minimum(self.d,b.slots).sum(axis=1).min(),max(np.minimum(self.d,x).sum(axis=1).min() for x in xs))
    def test_worst_zero_day_tie_break(self):
        d=np.array([[0,0],[4,3],[2,5]])
        a=solve(d,4,objective="worst")
        self.assertEqual(a.status,"optimal")
        self.assertEqual(a.objective,0.)
        self.assertEqual(np.minimum(d,a.slots).sum(),np.minimum(d,greedy(d,4).slots).sum())
    def test_zero_demand_and_budget(self):
        m=evaluate(np.zeros((2,2),dtype=int),[0,0],0)
        self.assertIsNone(m["overall_coverage"]);self.assertIsNone(m["violation_rate"])
        self.assertEqual(m["mean_unserved"],0)
    def test_metrics(self):
        m=evaluate(self.d,[2,2],4,.5)
        self.assertAlmostEqual(m["mean_served"],10/3)
        self.assertAlmostEqual(m["violation_rate"],0)
        self.assertEqual(paired_ci([4,4],[2,2]),[2.,2.,2.])
    def test_scenario_reproducibility(self):
        for regime in ("poisson","overdispersed","correlated","shift"):
            np.testing.assert_array_equal(synthetic(30,8,regime),synthetic(30,8,regime))
    def test_panel_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.csv"
            with path.open("w",newline="",encoding="utf-8") as f:
                w=csv.writer(f);w.writerow(["date","group","demand"])
                for i in range(1,25):
                    for g in ("A","B"):w.writerow([f"2024-01-{i:02}",g,i])
            ds,gs,a=load_panel(path)
            self.assertEqual(a.shape,(24,2));self.assertEqual(sum(len(x) for x in split_panel(a)),24)
            with path.open("a",encoding="utf-8") as f:f.write("2024-01-01,A,1\n")
            with self.assertRaises(ValueError):load_panel(path)
    def test_date_normalization(self):
        self.assertEqual(day("31/01/2024").isoformat(),"2024-01-31")
        self.assertEqual(day("2024-02-01T00:00:00.000").isoformat(),"2024-02-01")
        self.assertEqual(norm(" CÓDIGO Distrito Centro "),"codigo distrito centro")
if __name__=="__main__": unittest.main()
