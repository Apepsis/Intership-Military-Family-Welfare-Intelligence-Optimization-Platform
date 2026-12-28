import unittest
import numpy as np
from welfare.online import allocate_online,run
from welfare.data import synthetic

class OnlineTests(unittest.TestCase):
    def test_allocation_invariants(self):
        d=np.array([4,1,9]);order=[2,1,0];f=np.array([5.,4.,4.])
        for mode in ("fcfs","projected_proportional","guardrail"):
            x=allocate_online(d,order,8,f,mode)
            self.assertTrue((x<=d).all());self.assertLessEqual(x.sum(),8)
    def test_no_future_realization_leakage(self):
        for mode in ("fcfs","projected_proportional","guardrail"):
            a=allocate_online([4,1,9],[0,1,2],8,[4,4,4],mode)
            b=allocate_online([4,90,1],[0,1,2],8,[4,4,4],mode)
            self.assertEqual(a[0],b[0])
    def test_reproducibility(self):
        train=synthetic(60,1);test=synthetic(40,2)
        self.assertEqual(run(train,test,50),run(train,test,50))
if __name__=="__main__":unittest.main()
