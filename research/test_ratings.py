import unittest
from datetime import date, timedelta
from ratings import Team, fit, replay


class TeamTests(unittest.TestCase):
    def test_cold_start_and_venue(self):
        team = Team()
        self.assertEqual(sum(team.features(True)), 0)
        team.update(date.today(), True, 3, 0, 1.4, 1.1, 0, 10)
        self.assertGreater(team.features(True)[-1], 0)
        self.assertEqual(team.features(False)[-1], 0)

    def test_strong_opponent_credit(self):
        teams = [Team(), Team()]
        for team, gap in zip(teams, [-100, 100]):
            team.update(date.today(), True, 1, 1, 1.4, 1.1, gap, 0)
        self.assertGreater(teams[1].features(True)[1], teams[0].features(True)[1])

    def test_same_day_and_league_isolation(self):
        games = [(date(2024,1,1)+timedelta(days=day), league, "A", rival, 2, 0, [3]*3)
                 for day, league, rival in [(0,"E0","B"),(0,"E0","C"),(1,"D1","B"),(1,"E0","D")]]
        features = [row[1] for row in replay(games)]
        self.assertEqual(features[:3], [(0,)*5]*3)
        self.assertGreater(features[-1][0], 0)

    def test_nonnegative_weights(self):
        w = fit([((1,-1,0,0,0), 0)])
        self.assertGreater(w[0], 0)
        self.assertEqual(w[1], 0)

    def test_reserved(self):
        with self.assertRaises(ValueError):
            list(replay([(date(2026,7,1),"D1","A","B",2,0,[3]*3)]))
