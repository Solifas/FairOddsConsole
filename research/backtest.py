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


def forecast(home_rate, away_rate, rho=0.):
    probs = [0., 0., 0.]
    away = poisson(away_rate)
    for i, p in enumerate(poisson(home_rate)):
        for j, q in enumerate(away):
            probs[0 if i > j else 1 if i == j else 2] += p * q
    # Dixon-Coles changes only 00, 01, 10, 11. Their signed changes
    # have equal magnitude, so aggregate directly into H/D/A.
    if rho:
        if min(1-home_rate*away_rate*rho, 1+home_rate*rho,
               1+away_rate*rho, 1-rho) < 0 or not math.isfinite(rho):
            raise ValueError("Invalid Dixon-Coles factor")
        delta = rho * home_rate * away_rate * math.exp(-home_rate-away_rate)
        probs[0] += delta
        probs[1] -= 2 * delta
        probs[2] += delta
    return [p / sum(probs) for p in probs]


def elo_probs(gap):
    """Davidson draw extension. Gap includes the home advantage."""
    ratio = 10 ** (gap / 400)
    weights = [ratio, 0.7 * math.sqrt(ratio), 1.]
    return [w / sum(weights) for w in weights]


def decay_weight(days, half_life):
    if half_life is None:
        return 1.0
    if not math.isfinite(half_life) or half_life <= 0:
        raise ValueError("half_life must be positive and finite")
    return 2 ** (-days / half_life)


def evaluate(matches, warmup=100, *, half_life=None, adjust=False, rho=0., elo=False,
             k=20, home_bonus=60, training_goals=None, include_rates=False):
    """Optional calendar-day decay and opponent-weighted game counts.

    Keep raw fixture counts for eligibility. Each venue record stores two
    exposures and two goal totals in home-goals, away-goals order.
    """
    if include_rates and elo:
        raise ValueError("Elo has no goal rates")
    decay_weight(0, half_life)
    if elo and (rho or half_life or adjust):
        raise ValueError("Elo is an independent benchmark")
    ratings = defaultdict(float)
    totals = defaultdict(lambda: [0, 0, 0])
    teams = defaultdict(lambda: [0., 0., 0., 0.])
    last = {}
    for day, batch in groupby(sorted(matches), key=lambda m: m[0]):
        pending = []
        updates = defaultdict(float)
        for _, div, home, away, h, a, odds in batch:
            n, hg, ag = totals[div]
            bases = ((hg + 1) / (n + 1), (ag + 1) / (n + 1))
            keys = ((div, "H", home), (div, "A", away))
            strengths = []
            for key in keys:
                record = teams[key]
                if half_life is not None and key in last:
                    weight = decay_weight((day - last[key]).days, half_life)
                    record[:] = [v * weight for v in record]
                last[key] = day
                strengths.append(tuple(
                    (record[i + 2] + 10 * base) / (record[i] + 10) / base
                    for i, base in enumerate(bases)))
            history = (training_goals or {}).get((day, div, home, away), (h, a))
            pending.append((div, keys, strengths, *history))
            if elo:
                model = elo_probs(ratings[div, home] - ratings[div, away] + home_bonus)
                result = 1 if h > a else 0.5 if h == a else 0
                change = k * (result - model[0] - model[1] / 2)
                updates[div, home] += change
                updates[div, away] -= change
            if n < warmup or not all(math.isfinite(o) and o > 1 for o in odds):
                continue
            if not elo:
                rates = [b * x * y for b, x, y in zip(bases, *strengths)]
                model = forecast(*rates, rho=rho)
            inverse = [1 / o for o in odds]
            market = [p / sum(inverse) for p in inverse]
            actual = 0 if h > a else 1 if h == a else 2
            row = day, div, home, away, model, market, actual
            yield (*row, rates) if include_rates else row

        for team, change in updates.items():
            ratings[team] += change
        for div, keys, strengths, h, a in pending:
            totals[div][0] += 1
            totals[div][1] += h
            totals[div][2] += a
            for key, opponent in zip(keys, reversed(strengths)):
                record = teams[key]
                # Facing a strong attack increases expected goals conceded.
                # Facing a tight defence reduces expected goals scored.
                for i, goals in enumerate((h, a)):
                    record[i] += opponent[i] if adjust else 1
                    record[i + 2] += goals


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
