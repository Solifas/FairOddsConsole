import math
import unittest
from datetime import date
from goals import markets, outcomes, LABELS
from backtest import evaluate


class GoalsTests(unittest.TestCase):
    def test_poisson(self):
        p = markets(1.8, 1.2)
        self.assertEqual(len(p), len(LABELS))
        self.assertAlmostEqual(p[2], 1-8.5*math.exp(-3))
        self.assertAlmostEqual(p[5], p[6]*p[7])
        self.assertAlmostEqual(p[8]+p[7], 1)
        self.assertAlmostEqual(sum(p[10:13]), 2)
        self.assertTrue(all(0 <= v <= 1 for v in p))

    def test_settlement(self):
        self.assertEqual(outcomes(0,0), [False]*8+[True]*4+[False]*3)
        self.assertEqual(outcomes(2,1), [True]*3+[False]*2+[True]*3+
                         [False,False,True,False,True,True,False])

    def test_no_leakage(self):
        def rates(x):
            fixture = (date(2025,8,1),'E0','A','B',x,1,[3]*3)
            return next(evaluate([fixture],warmup=0,include_rates=True))[-1]
        self.assertEqual(rates(0), rates(5))
