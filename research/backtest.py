"""Walk-forward 1X2 baseline for Football-Data CSVs. Python 3.10+."""
import argparse
import csv
import math
from collections import defaultdict
from datetime import datetime
from itertools import groupby

LEAGUES = {"E0", "SP1", "D1", "I1", "F1"}


def read_matches(paths):
    seen = set()
    for path in paths:
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                div = row["Div"].strip()
                if not div:
                    continue
                if div not in LEAGUES:
                    raise ValueError(f"Unsupported division {div}")
                date = row["Date"].strip()
                day = datetime.strptime(date, "%d/%m/%Y" if len(date.split("/")[-1]) == 4 else "%d/%m/%y").date()
                home, away = row["HomeTeam"].strip(), row["AwayTeam"].strip()
                key = day, div, home, away
                if key in seen or not home or not away or home == away:
                    raise ValueError(f"Duplicate or invalid fixture {key}")
                seen.add(key)
                h, a = int(row["FTHG"]), int(row["FTAG"])
                if min(h, a) < 0:
                    raise ValueError(key)
                odds = [float(row["Avg" + k] or 0) for k in "HDA"]
                yield (*key, h, a, odds)


def poisson(rate):
    terms = [math.exp(-rate)]
    for i in range(1, 81):
        terms.append(terms[-1] * rate / i)
        if i > rate and terms[-1] < 1e-14:
            return terms
    raise ValueError("Check goal rates")


def forecast(home_rate, away_rate):
    probs = [0., 0., 0.]
    away = poisson(away_rate)
    for i, p in enumerate(poisson(home_rate)):
        for j, q in enumerate(away):
            probs[0 if i > j else 1 if i == j else 2] += p * q
    return [p / sum(probs) for p in probs]


def evaluate(matches, warmup=100):
    # Each record stores games, home goals and away goals.
    stats = defaultdict(lambda: [0, 0, 0])
    for day, batch in groupby(sorted(matches), key=lambda m: m[0]):
        fixtures = list(batch)
        for _, div, home, away, h, a, odds in fixtures:
            n, hg, ag = stats[div]
            if n < warmup or not all(math.isfinite(o) and o > 1 for o in odds):
                continue
            base_h, base_a = (hg + 1) / (n + 1), (ag + 1) / (n + 1)
            nh, scored, conceded = stats[div, "H", home]
            na, allowed, made = stats[div, "A", away]
            # Shrink each venue-specific rate toward ten league-average games.
            def rate(base, x, y):
                return ((x + 10 * base) / (nh + 10)
                        * (y + 10 * base) / (na + 10) / base)
            model = forecast(rate(base_h, scored, allowed), rate(base_a, conceded, made))
            inverse = [1 / o for o in odds]
            market = [p / sum(inverse) for p in inverse]
            actual = 0 if h > a else 1 if h == a else 2
            yield day, div, home, away, model, market, actual
        # No result updates until every prediction for this day is frozen.
        for _, div, home, away, h, a, _ in fixtures:
            for key in (div, (div, "H", home), (div, "A", away)):
                s = stats[key]
                s[0] += 1
                s[1] += h
                s[2] += a


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    matches = list(read_matches(args.files))
    losses = defaultdict(list)
    for _, div, _, _, model, market, actual in evaluate(matches):
        losses[div].append(tuple(-math.log(max(p[actual], 1e-15)) for p in (model, market)))
    print("Division  Scored/Total  ModelLoss  MarketLoss")
    for div in sorted({m[1] for m in matches}):
        rows = losses[div]
        total = sum(m[1] == div for m in matches)
        means = [round(sum(col) / len(rows), 5) for col in zip(*rows)]
        print(div, f"{len(rows)}/{total}", *means)
    if not losses:
        parser.error("No eligible matches after warmup. Check history and AvgH/D/A.")


if __name__ == "__main__":
    main()
