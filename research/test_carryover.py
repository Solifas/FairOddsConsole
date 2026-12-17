import unittest
from datetime import date
from carryover import examples, probabilities


class CarryoverTests(unittest.TestCase):
    def test_prior_and_same_day(self):
        matches = [(date(y,8,day),"E0","A",op,2,0,[2,3,4])
                   for y,day,op in [(2025,1,"B"),(2026,1,"C"),(2026,1,"D"),(2026,2,"E")]]
        rows = list(examples(matches))
        self.assertEqual(rows[1][2],rows[2][2])
        self.assertGreater(rows[1][2][2],0)
        self.assertGreater(rows[3][2][1],0)

    def test_prices_and_scores_do_not_change_pregame_inputs(self):
        def x(goals):
            return list(examples([(date(2026,9,1),"E0","A","B",goals,1,[goals+2]*3)]))[0][2]
        self.assertEqual(x(0),x(4))

    def test_distribution(self):
        p = probabilities([1,1],([.2,.4],.7))
        self.assertAlmostEqual(sum(p),1)
        self.assertGreater(p[0],p[2])
