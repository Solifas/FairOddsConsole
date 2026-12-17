"""Run python3 research/paper.py prices/*.csv [--xg xg/*.csv].
Football-Data AvgH/D/A for entry, AvgCH/CD/CA for closing comparison only.
Optional EPL Understat CSVs from frederiknielsen01/Bachelor-Project-FKLN-KU
data-backup/understat/{2021..2025}.csv. Only post-match training uses xG.
"""
import argparse
import csv
import math
import random
from collections import defaultdict
from datetime import date
from statistics import mean

from backtest import evaluate, read_matches
from free_data import CUTOFF, loss

ALIASES = {"Newcastle United": "Newcastle", "Manchester United": "Man United",
           "Manchester City": "Man City", "Nottingham Forest": "Nott'm Forest",
           "Wolverhampton Wanderers": "Wolves"}


def xg_history(files, matches):
    fixtures = {m[:4]: m[4:6] for m in matches if m[1] == "E0"}
    history = {}
    for path in files:
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                teams = [row[t+"_team"] for t in ("home", "away")]
                key = (date.fromisoformat(row["date"][:10]), "E0",
                       *(ALIASES.get(t, t) for t in teams))
                if any(not row[t+s] for t in ("home", "away") for s in ("_goals", "_xg")):
                    continue
                goals = tuple(int(row[t+"_goals"]) for t in ("home", "away"))
                values = tuple(float(row[t+"_xg"]) for t in ("home", "away"))
                if key in history or not all(math.isfinite(x) and x >= 0 for x in values):
                    raise ValueError(key)
                if fixtures.get(key) == goals:
                    history[key] = values
                else:
                    print("Excluded mismatched xG", key)
    print("Matched EPL xG", len(history), "of", len(fixtures))
    return history


def closing(files):
    result = {}
    for path in files:
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if not row["Div"].strip():
                    continue
                d, m, y = map(int, row["Date"].split("/"))
                key = (date(y if y >= 100 else 2000+y, m, d), row["Div"],
                       row["HomeTeam"], row["AwayTeam"])
                odds = [float(row.get("AvgC"+i) or 0) for i in "HDA"]
                if all(math.isfinite(o) and o > 1 for o in odds):
                    result[key] = odds
    return result


def selection(probs, prices, actual, close):
    values = [p*o-1 for p, o in zip(probs, prices)]
    i = values.index(max(values))
    if values[i] <= .02:
        return None
    profit = prices[i]-1 if i == actual else -1
    # Raw price movement. This includes any shift in bookmaker margin.
    return profit, prices[i]/close[i]-1 if close else None


def summary(bets):
    """Fixture order within dates is lexical. Drawdown uses day-end equity."""
    if not bets:
        return {"bets": 0}
    days = defaultdict(list)
    streak = worst = 0
    for day, pnl, _ in bets:
        days[day].append(pnl)
        streak = streak+1 if pnl < 0 else 0
        worst = max(streak, worst)
    equity = peak = dd = 0
    blocks = []
    for values in days.values():
        equity += sum(values)
        peak = max(peak, equity)
        dd = max(dd, peak-equity)
        blocks.append((sum(values), len(values)))
    rng = random.Random(42)
    roi = []
    for _ in range(2000):
        profits, counts = zip(*rng.choices(blocks, k=len(blocks)))
        roi.append(sum(profits)/sum(counts))
    roi.sort()
    moves = [c for _, _, c in bets if c is not None]
    return dict(bets=len(bets), pnl=round(equity, 3), roi=round(equity/len(bets), 5),
                ci95=(round(roi[49], 5), round(roi[1949], 5)), drawdown=round(dd, 3),
                losing_run=worst, clv=round(mean(moves), 5) if moves else None,
                closes=len(moves))


def run(files, xg):
    matches = sorted(read_matches(files))
    prices = {m[:4]: m[-1] for m in matches}
    closes = closing(files)
    if any(m[0] >= date(2026, 7, 1) for m in matches):
        raise ValueError("Reserve 2026/27 for future validation")
    models = {}

    def add(name, **options):
        rows = list(evaluate(matches, **options))
        if [r[:4] for r in rows] != keys:
            raise ValueError("Fixture mismatch")
        models[name] = [r[4] for r in rows]

    base = list(evaluate(matches))
    keys = [r[:4] for r in base]
    actual = [r[-1] for r in base]
    dev = [i for i, key in enumerate(keys) if key[0] < CUTOFF]
    recent = [i for i, key in enumerate(keys) if key[0] >= CUTOFF]

    def score(name, indices):
        return mean(loss(models[name][i], actual[i]) for i in indices)

    models["Market"] = [r[5] for r in base]
    models["Poisson"] = [r[4] for r in base]
    add("DC", rho=-.05)
    for k in (10, 20, 30, 40):
        for home in (40, 60, 80):
            add(f"Elo{k}/{home}", elo=True, k=k, home_bonus=home)
    best = min((m for m in models if m.startswith("Elo")), key=lambda m: score(m, dev))
    print("Development Elo winner", best)
    for other in ("Poisson", "DC"):
        for w in (.25, .5, .75):
            models[f"{other}+{w}Elo"] = [
                [w*a+(1-w)*b for a, b in zip(p, q)]
                for p, q in zip(models[best], models[other])]
    winner = min((m for m in models if m != "Market"), key=lambda m: score(m, dev))
    print("Selected on development log loss", winner)
    for name in models:
        print(name, *(round(score(name, ids), 6) for ids in (dev, recent)))
    if xg:
        history = xg_history(xg, matches)
        if not history:
            raise ValueError("No xG matches")
        add("xG", training_goals=history)
        for name in dict.fromkeys(["Poisson", "xG", winner, "Market"]):
            print("EPL", name, *(round(score(name, [i for i in ids if keys[i][1]=="E0"]), 6)
                                 for ids in (dev, recent)))
    for name in dict.fromkeys([winner, "Elo20/60", "Poisson"]):
        for ids in (dev, recent):
            bets = []
            for i in ids:
                key = keys[i]
                bet = selection(models[name][i], prices[key], actual[i], closes.get(key))
                if bet:
                    bets.append((key[0], *bet))
            print(name, len(ids), summary(bets))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--xg", nargs="+")
    args = parser.parse_args()
    run(args.files, args.xg)
