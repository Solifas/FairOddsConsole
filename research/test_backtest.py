from datetime import date, timedelta
from backtest import decay_weight
import unittest
from backtest import forecast, evaluate


class BaselineTests(unittest.TestCase):
    def test_symmetry(self):
        h, d, a = forecast(1.4, 1.4)
        self.assertAlmostEqual(h, a)
        self.assertAlmostEqual(h + d + a, 1)
        self.assertEqual(forecast(0, 0), [0, 1, 0])

    def test_only_previous_dates_count(self):
        def run(score):
            rows = [(1, "E0", "A", "B", 2, 1, [2, 3, 4]),
                    (2, "E0", "C", "D", score, 0, [2, 3, 4]),
                    (2, "E0", "E", "F", 1, 1, [2, 3, 4]),
                    (3, "E0", "C", "D", 1, 0, [2, 3, 4])]
            return list(evaluate(reversed(rows), warmup=1))
        first, second = run(0), run(4)
        self.assertEqual(len(first), 3)
        self.assertAlmostEqual(sum(first[0][5]), 1)
        self.assertAlmostEqual(first[0][5][0], 6 / 13)
        self.assertEqual(first[1][4], second[1][4])
        self.assertNotEqual(first[2][4], second[2][4])

    def test_missing_price_excluded(self):
        rows = [(1, "E0", "A", "B", 1, 1, [2, 3, 4]),
                (2, "E0", "C", "D", 2, 1, [2, 0, 4])]
        self.assertEqual(list(evaluate(rows, warmup=1)), [])




class VariantTests(unittest.TestCase):
    def test_decay(self):
        self.assertEqual(decay_weight(365, 365), 0.5)
        self.assertEqual(decay_weight(730, 365), 0.25)
        with self.assertRaises(ValueError):
            decay_weight(1, 0)

    def predictions(self, goals, **options):
        start = date(2022, 1, 1)
        games = [(0, "A", "B", 5, 1), (365, "C", "B", goals, 1),
                 (365, "A", "D", 0, 0), (372, "C", "E", 1, 1)]
        return [r[4] for r in evaluate([
            (start + timedelta(days=t), "E0", h, a, x, y, [2, 3, 4])
            for t, h, a, x, y in games], warmup=1, **options)]

    def test_decay_weakens_old_win(self):
        self.assertLess(self.predictions(1, half_life=365)[1][0],
                        self.predictions(1)[1][0])

    def test_scoring_against_leaky_defence_counts_less(self):
        self.assertLess(self.predictions(3, adjust=True)[2][0],
                        self.predictions(3)[2][0])

    def test_same_day_isolation(self):
        for options in (dict(half_life=365), dict(adjust=True),
                        dict(half_life=365, adjust=True)):
            one = self.predictions(1, **options)
            two = self.predictions(5, **options)
            self.assertEqual(one[:2], two[:2])
            self.assertNotEqual(one[2], two[2])
