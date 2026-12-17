import unittest
from datetime import date
from strength import weight, probabilities, snapshots, predict


class StrengthTests(unittest.TestCase):
    def test_order_and_symmetry(self):
        self.assertGreater(weight((33,15)), weight((2,15)))
        p = probabilities(1, .8, .7)
        self.assertAlmostEqual(sum(p), 1)
        self.assertEqual(p[0], probabilities(-1, .8, .7)[2])
        self.assertGreater(p[0], probabilities(0, .8, .7)[0])

    def test_season_and_day(self):
        rows = [(date(y,8,d),'E0','A',team,1,0,[3]*3)
                for y,d,team in [(2024,1,'B'),(2024,1,'C'),(2024,2,'D'),(2025,1,'B')]]
        self.assertEqual([l for _,l,_,_ in snapshots(rows)],[(0,0),(0,0),(6,2),(0,0)])

    def test_result_and_prices_cannot_move_current_forecast(self):
        def run(goals):
            return predict([(date(2024,8,1),'E0','A','B',1,1,[3]*3),
                            (date(2025,8,1),'E0','A','B',goals,1,[goals+2]*3)])
        self.assertEqual(run(0),run(3))
