import unittest
from datetime import date, datetime
from upcoming import forecasts, goal_rates, SAST


class UpcomingTests(unittest.TestCase):
    def setUp(self):
        self.day = date(2026,12,17)
        self.history = [(date(y,9,1),"E0","A","B",1,0,[2,3,4]) for y in (2024,2025,2026)]
        self.schedule = [(datetime(2026,12,d,18,tzinfo=SAST),"E0","A","B")
                         for d in (16,20)]

    def test_future_result_cannot_leak(self):
        before = forecasts(self.history,self.day,self.schedule)
        later = (date(2026,12,20),"E0","A","B",0,5,[8,2,3])
        self.assertEqual(before,forecasts(self.history+[later],self.day,self.schedule))
        self.assertEqual(len(before["rows"]),1)
        row = before["rows"][0]
        self.assertAlmostEqual(sum(row[4]),1)
        self.assertTrue(all(0<=p<=1 for p in row[6]))

    def test_unknown_team(self):
        with self.assertRaises(ValueError):
            forecasts(self.history,self.day,[(self.schedule[1][0],"E0","A","Z")])

    def test_goal_rates(self):
        self.assertEqual(goal_rates([("A","B",1,1)],"A","B"),[1,1])
