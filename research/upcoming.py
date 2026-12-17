"""Generate a forecast snapshot from actual completed games and a schedule.
Schedule source for December 2026: EdwinPuertas/soccer-scanner data/*/matches.csv.
January Ligue 1 times: https://ligue1.com/fr/articles/l1_article_5979-
Refresh upcoming.csv with timezone-aware kickoffs and Football-Data names.
"""
import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from carryover import features, split, fit, probabilities
from goals import markets

SAST = timezone(timedelta(hours=2))


def read_schedule(path):
    with open(path, encoding="utf8") as f:
        for r in csv.DictReader(f):
            stamp = datetime.fromisoformat(r["kickoff"])
            if stamp.tzinfo is None:
                raise ValueError("Include a UTC offset")
            yield stamp.astimezone(SAST), r["league"], r["home"], r["away"]


def goal_rates(games, host, visitor):
    rates = []
    for idx in (2, 3):
        base = (sum(g[idx] for g in games)+1)/(len(games)+1)
        def smoothed(side, team):
            goals = [g[idx] for g in games if g[side] == team]
            return (sum(goals)+10*base)/(len(goals)+10)
        rates.append(smoothed(0, host)*smoothed(1, visitor)/base)
    return rates


def forecasts(matches, as_of, schedule=None):
    # Upcoming games never update history, even when a club appears twice.
    completed = sorted(m for m in matches if m[0] < as_of)
    season = as_of.year-(as_of.month < 7)
    train, current = split(completed, season)
    result = {"asOf":as_of.isoformat(), "through":{}, "rows":[]}
    if not current or not train:
        return result
    model = fit(train, 9)
    hist, games = defaultdict(list), defaultdict(list)
    for day, league, h, a, x, y, _ in completed:
        year = day.year-(day.month < 7)
        games[league].append((h,a,x,y))
        result["through"][league] = day.isoformat()
        for club, gf, ga, home in ((h,x,y,True),(a,y,x,False)):
            hist[year,league,club].append((3 if gf>ga else int(gf==ga),gf,ga,home,day))
    if schedule is None:
        schedule = read_schedule(Path(__file__).with_name("upcoming.csv"))
    seen = set()
    for stamp, league, h, a in sorted(schedule):
        day = stamp.date()
        if day < as_of or day.year-(day.month < 7) != season:
            continue
        if (league,h,a) in seen or h == a:
            raise ValueError("Repeated or invalid fixture")
        seen.add((league,h,a))
        sides = []
        for club, host in ((h,True),(a,False)):
            recent = hist[season,league,club]
            if not recent:
                raise ValueError(f"Unknown current-season club: {league} {club}")
            sides.append(features(hist[season-1,league,club], recent, host, day))
        p = probabilities([1.,*(x-y for x,y in zip(*sides))], model)
        rates = goal_rates(games[league], h, a)
        result["rows"].append([stamp.isoformat(timespec="minutes"),league,h,a,p,rates,markets(*rates)])
    return result
