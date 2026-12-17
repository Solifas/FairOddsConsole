import unittest
import tempfile
from datetime import date
from pathlib import Path

from diagnostics import interval, load_xg, mix, run


class DiagnosticsTests(unittest.TestCase):
    def test_market_only(self):
        market, model = [.4, .3, .3], [.6, .2, .2]
        self.assertEqual(mix(market, model, 0), market)
        self.assertAlmostEqual(sum(mix(market, model, .1)), 1)

    def test_paired_dates(self):
        self.assertEqual(interval([(1, .3), (1, -.1)]), (.1, .1))

    def test_xg_requires_correct_score(self):
        key = date(2025, 9, 1), "D1", "Dortmund", "Hamburg"
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"x.csv"
            p.write_text("date,league,home_team,away_team,home_goals,away_goals,home_xg,away_xg,is_result\n"
                         "2025-09-01,Bundesliga,Borussia Dortmund,Hamburger SV,1,0,1.2,0.5,True\n")
            self.assertEqual(load_xg(p, [(*key, 1, 0)]), {key: (1.2, .5)})
            self.assertEqual(load_xg(p, [(*key, 0, 1)]), {})

    def test_reserved_season(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"reserved.csv"
            p.write_text("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,AvgH,AvgD,AvgA\n"
                         "E0,01/07/2026,A,B,1,0,2,3,4\n")
            with self.assertRaisesRegex(ValueError, "Reserved"):
                run([p], None)
