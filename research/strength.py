"""V1. Only season league points and games played determine the gap.
python3 research/strength.py prices/*.csv
"""
from collections import defaultdict
from datetime import date
from itertools import groupby
from math import exp, log
from statistics import mean
import sys

from backtest import read_matches

CUT = date(2025, 7, 1)


def weight(record):
    points, games = record
    return (points + 7) / (games + 5)


def snapshots(matches):
    table = defaultdict(lambda: [0, 0])
    for day, group in groupby(sorted(matches), key=lambda m: m[0]):
        if day >= date(2026, 7, 1):
            raise ValueError("Reserved season")
        season = day.year - (day.month < 7)
        pending = []
        for _, league, home, away, h, a, _ in group:
            left, right = (table[season, league, t] for t in (home, away))
            y = 0 if h > a else 1 if h == a else 2
            yield (day, league, home, away), tuple(left), tuple(right), y
            pending.extend([(left, (3,1,0)[y]), (right, (0,1,3)[y])])
        for record, points in pending:
            record[0] += points
            record[1] += 1


def probabilities(gap, slope, draw):
    # Symmetric three-outcome model with no venue effect.
    z = exp(slope*gap)
    total = z + draw + 1/z
    return [z/total, draw/total, (1/z)/total]


def fit(samples):
    if not samples:
        raise ValueError("Provide earlier seasons to estimate the probability curve")
    slope, intercept = 0., 0.
    for _ in range(80):
        ds = di = 0.
        draw = exp(intercept)
        for gap, y in samples:
            h, d, a = probabilities(gap, slope, draw)
            ds += gap*(h-a-(1-y))
            di += d-(y == 1)
        slope = max(0., slope-ds/len(samples))
        intercept -= di/len(samples)
    return slope, exp(intercept)


def predict(matches):
    samples, result = [], {}
    params = None
    for key, left, right, y in snapshots(matches):
        gap = weight(left)-weight(right)
        if key[0] < CUT:
            samples.append((gap, y))
        else:
            if params is None:
                params = fit(samples)
            result[key] = [probabilities(gap, *params), left, right]
    return result


if __name__ == "__main__":
    matches = list(read_matches(sys.argv[1:]))
    predictions = predict(matches)
    scores = defaultdict(list)
    for day, league, home, away, h, a, odds in matches:
        if day < CUT:
            continue
        p, left, right = predictions[day, league, home, away]
        y = 0 if h>a else 1 if h==a else 2
        for key in (league, "All"):
            scores[key].append(-log(p[y]))
        if {home,away} == {"Arsenal","Wolves"}:
            print(day, home, left, away, right, p, h, a)
    for key, values in scores.items():
        print(key, len(values), mean(values))
