import unittest
from datetime import date, timedelta

from backtest import evaluate
from paper import selection, summary


class PaperTests(unittest.TestCase):
    def test_close_only_affects_price_comparison(self):
        p, odds = [.5, .3, .2], [2.2, 3.5, 4]
        win, move = selection(p, odds, 0, [2, 3, 4])
        self.assertAlmostEqual(win, 1.2)
        self.assertAlmostEqual(move, .1)
        self.assertEqual(selection(p, odds, 1, None), (-1, None))
        self.assertIsNone(selection(p, [2, 3, 4], 0, None))

    def test_daily_drawdown(self):
        report = summary([(1, 2, None), (1, -1, None), (2, -1, None),
                          (3, -1, None), (4, 3, None)])
        self.assertEqual(report["drawdown"], 2)
        self.assertEqual(report["losing_run"], 3)
        self.assertEqual(report["roi"], .4)
        self.assertIsNone(report["clv"])
        self.assertEqual(summary([]), {"bets": 0})

    def test_xg_changes_future_only(self):
        day = date(2023, 1, 1)
        games = [(day+timedelta(days=i), "E0", "A", "B", 1, 0, [3]*3)
                 for i in (0, 7)]
        base = list(evaluate(games, 0))
        other = list(evaluate(games, 0, training_goals={games[0][:4]: (.1, 3)}))
        self.assertEqual(base[0], other[0])
        self.assertNotEqual(base[1][4], other[1][4])
        self.assertEqual(base[1][-1], other[1][-1])

    def test_elo_parameters(self):
        games = [(i, "E0", "A", "B", 1, 0, [3]*3) for i in (0, 1)]
        def probs(**kw):
            return [row[4][0] for row in evaluate(games, 0, elo=True, **kw)]
        self.assertGreater(probs(home_bonus=80)[0], probs()[0])
        self.assertGreater(probs(k=40)[1], probs()[1])
