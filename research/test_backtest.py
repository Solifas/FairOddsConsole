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
