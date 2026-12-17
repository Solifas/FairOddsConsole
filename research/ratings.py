"""Team strength from completed results. Run python3 research/ratings.py prices/*.csv."""
import math
import sys
from collections import defaultdict, deque
from datetime import date
from itertools import groupby
from statistics import mean

from backtest import elo_probs, evaluate, read_matches

CUTOFF = date(2025, 7, 1)
FACTORS = ["Elo", "Attack", "Defence", "Recent form", "Venue record"]
SCALE = 400 / math.log(10)


class Team:
    def __init__(self):
        self.elo = 0.
        self.games = deque(maxlen=38)
        self.last = None

    def features(self, home):
        n = len(self.games)
        recent = list(self.games)[-6:]
        venue = [a+d for a, d, h in self.games if home == h]
        return (self.elo / 200,
                sum(a for a, _, _ in self.games)/(n+10),
                sum(d for _, d, _ in self.games)/(n+10),
                sum(a+d for a, d, _ in recent)/(len(recent)+4),
                sum(venue)/(len(venue)+8))

    def update(self, day, home, scored, allowed, base, opp_base, gap, change):
        # Opponent Elo pre-match, excluding home advantage. A stronger
        # opponent lowers the scoring target and raises expected concessions.
        adjustment = max(-.6, min(.6, gap/600))
        self.games.append((scored-base+adjustment, opp_base+adjustment-allowed, home))
        self.elo += change
        self.last = day


def dot(w, x):
    return sum(a*b for a, b in zip(w, x))


def fit(samples):
    """Nonnegative ridge-regularised Davidson likelihood. Fixed before 2025/26."""
    if not samples:
        raise ValueError("Training requires scored fixtures before July 2025")
    weights = [1., 0., 0., 0., 0.]
    for _ in range(80):
        grad = [0.] * len(weights)
        for x, y in samples:
            p = elo_probs(60 + SCALE * dot(weights, x))
            residual = p[0] + p[1]/2 - (1-y/2)
            for i, v in enumerate(x):
                grad[i] += residual*v
        weights = [max(0., w-1.5*(g/len(samples)+.006*w))
                   for w, g in zip(weights, grad)]
    return weights


def replay(matches):
    teams = defaultdict(Team)
    leagues = defaultdict(lambda: [0, 0, 0])
    for day, batch in groupby(sorted(matches), key=lambda m: m[0]):
        if day >= date(2026, 7, 1):
            raise ValueError("Reserved season")
        pending = []
        for _, div, home, away, h, a, odds in batch:
            n, hg, ag = leagues[div]
            hb, ab = (hg+14)/(n+10), (ag+11)/(n+10)
            pair = [teams[div, t] for t in (home, away)]
            for team in pair:
                if team.last and (day-team.last).days > 240:
                    team.elo *= .5
                    team.games.clear()
                    team.last = None
            left, right = pair
            gap = left.elo-right.elo
            p = elo_probs(gap+60)
            y = 0 if h > a else 1 if h == a else 2
            change = 20*(1-y/2-p[0]-p[1]/2)
            x = tuple(u-v for u,v in zip(left.features(True), right.features(False)))
            valid = n >= 100 and all(math.isfinite(o) and o > 1 for o in odds)
            pending.append((div, home, away, h, a, hb, ab, gap, change, x, y, valid))
        for div, home, away, h, a, hb, ab, gap, change, x, y, valid in pending:
            left, right = teams[div, home], teams[div, away]
            left.update(day, True, h, a, hb, ab, -gap, change)
            right.update(day, False, a, h, ab, hb, gap, -change)
            for i, num in enumerate((1, h, a)):
                leagues[div][i] += num
            yield (day, div, home, away), x, y, valid, left, right


def build_ratings(matches):
    train, history, predictions = [], {}, {}
    weights = None
    for key, x, y, valid, left, right in replay(matches):
        day, div, home, away = key
        if day < CUTOFF:
            if valid:
                train.append((x, y))
            continue
        if weights is None:
            weights = fit(train)
        if valid:
            predictions[key] = elo_probs(60 + SCALE * dot(weights, x))
        for name, team, other, venue in ((home,left,away,"H"),(away,right,home,"A")):
            ha = [[round(SCALE*w*v, 2) for w,v in zip(weights, team.features(side))]
                  for side in (True, False)]
            history.setdefault(div, {}).setdefault(name, []).append(
                [day.isoformat(), other, venue, len(team.games), *ha])
    if weights is None:
        raise ValueError("Missing 2025/26 fixtures")
    return {"history":history, "weights":weights, "labels":FACTORS}, predictions


if __name__ == "__main__":
    matches = list(read_matches(sys.argv[1:]))
    payload, predictions = build_ratings(matches)
    print(payload["weights"], sum(len(t) for t in payload["history"].values()))
    scores = defaultdict(list)
    for e,d in zip(evaluate(matches, elo=True, k=40), evaluate(matches, rho=-.05), strict=True):
        if e[0] < CUTOFF:
            continue
        y = e[6]
        row = [-math.log(v) for v in (predictions.pop(e[:4])[y],
                .75*e[4][y]+.25*d[4][y], e[5][y])]
        for k in (e[1], "All"):
            scores[k].append(row)
    assert not predictions
    for league, rows in scores.items():
        print(league, len(rows), *map(mean, zip(*rows)))
