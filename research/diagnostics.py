"""Step 4. python3 research/diagnostics.py prices/*.csv --understat understat.csv
Optional data from raulduk3/half-time-draw-predictor/data/xg/understat_2025.csv.
Use only completed seasons through June 2026. No live forecasts.
"""
import argparse
import csv
import math
import random
from collections import defaultdict
from datetime import date
from statistics import mean

from backtest import evaluate, read_matches
from free_data import CUTOFF, loss, scale
from paper import ALIASES, selection

DIV = {"EPL": "E0", "La liga": "SP1", "Bundesliga": "D1",
       "Serie A": "I1", "Ligue 1": "F1"}
NAMES = {**ALIASES, "AC Milan": "Milan", "Athletic Club": "Ath Bilbao",
         "Atletico Madrid": "Ath Madrid", "Bayer Leverkusen": "Leverkusen",
         "Borussia Dortmund": "Dortmund", "Borussia M.Gladbach": "M'gladbach",
         "Celta Vigo": "Celta", "Eintracht Frankfurt": "Ein Frankfurt",
         "Espanyol": "Espanol", "FC Cologne": "FC Koln", "FC Heidenheim": "Heidenheim",
         "Hamburger SV": "Hamburg", "Mainz 05": "Mainz", "Paris Saint Germain": "Paris SG",
         "Parma Calcio 1913": "Parma", "RasenBallsport Leipzig": "RB Leipzig",
         "Rayo Vallecano": "Vallecano", "Real Betis": "Betis", "Real Oviedo": "Oviedo",
         "Real Sociedad": "Sociedad", "St. Pauli": "St Pauli", "VfB Stuttgart": "Stuttgart"}


def load_xg(path, matches):
    results = {m[:4]: m[4:6] for m in matches}
    history = {}
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["is_result"].lower() != "true":
                continue
            teams = [r[t+"_team"] for t in ("home", "away")]
            key = (date.fromisoformat(r["date"][:10]), DIV[r["league"]],
                   *(NAMES.get(t, t) for t in teams))
            if key[0] >= date(2026, 7, 1):
                continue
            if results.get(key) != (int(r["home_goals"]), int(r["away_goals"])):
                print("Unmatched", key)
                continue
            pair = float(r["home_xg"]), float(r["away_xg"])
            if key in history or not all(math.isfinite(x) and x >= 0 for x in pair):
                raise ValueError(key)
            history[key] = pair
    return history


def mix(a, b, weight):
    return [(1-weight)*x + weight*y for x, y in zip(a, b)]


def interval(deltas):
    """Paired bootstrap by match date, preserving same-day dependence."""
    days = defaultdict(list)
    for day, delta in deltas:
        days[day].append(delta)
    blocks = [(sum(v), len(v)) for v in days.values()]
    rng = random.Random(42)
    estimates = []
    for _ in range(2000):
        sums, counts = zip(*rng.choices(blocks, k=len(blocks)))
        estimates.append(sum(sums)/sum(counts))
    estimates.sort()
    return round(estimates[49], 6), round(estimates[1949], 6)


def report(rows, label):
    if not rows:
        return
    print(label, len(rows), "pred market observed", *(round(mean(col), 4)
          for col in zip(*(r[:3] for r in rows))), "pnl", round(sum(r[3] for r in rows), 2))


def run(files, path):
    matches = sorted(read_matches(files))
    if any(m[0] >= date(2026, 7, 1) for m in matches):
        raise ValueError("Reserved season")
    odds = {m[:4]: m[-1] for m in matches}
    previous = {(d, t) for day, d, h, a, *_ in matches
                if date(2024, 7, 1) <= day < CUTOFF for t in (h, a)}
    history = load_xg(path, matches) if path else {}
    elo = list(evaluate(matches, elo=True, k=40))
    dc = list(evaluate(matches, rho=-.05))
    xdc = list(evaluate(matches, rho=-.05, training_goals=history))
    dev, test = [], []
    for e, d, x in zip(elo, dc, xdc, strict=True):
        if e[:4] != d[:4] or e[:4] != x[:4]:
            raise ValueError("Unpaired fixtures")
        p = mix(d[4], e[4], .75)
        xp = mix(x[4], e[4], .75)
        group = dev if e[0] < CUTOFF else test
        group.append((e[:4], p, e[5], e[6], xp))
    if not dev or not test:
        raise ValueError("Both periods required")
    temp = min((1., .8, .9, 1.1, 1.2, 1.3),
               key=lambda t: sum(loss(scale(p, t), y) for _, p, _, y, _ in dev))
    weight = min((0., .05, .1, .25, .5, .75, 1.),
                 key=lambda w: sum(loss(mix(m, p, w), y) for _, p, m, y, _ in dev))
    print("Development temperature and model weight", temp, weight)
    groups = defaultdict(list)
    errors = defaultdict(list)
    for key, p, m, y, _ in dev + test:
        season = key[0].year - int(key[0].month < 7)
        bet = selection(p, odds[key], y, None)
        if bet:
            i = max(range(3), key=lambda j: p[j]*odds[key][j])
            groups[f"season {season}"].append((p[i], m[i], i == y, bet[0]))
    for e, d in zip(elo, dc, strict=True):
        if e[0] >= CUTOFF:
            baseline = loss(mix(d[4], e[4], .75), e[6])
            for label, forecast in (("remove DC", e), ("remove Elo", d)):
                errors[label].append((e[0], loss(forecast[4], e[6])-baseline))
    for key, p, m, y, xp in test:
        day, div, home, away = key
        market_loss = loss(m, y)
        for label, probs in [("market", m), ("model", p), ("scaled", scale(p, temp)),
                             ("chosen", mix(m, p, weight)), ("10pct", mix(m, p, .1))]:
            errors[label].append((day, loss(probs, y)-market_loss))
        if history:
            for label in ("xG vs model", div):
                errors[label].append((day, loss(xp, y)-loss(p, y)))
        newcomer = any((div, t) not in previous for t in (home, away))
        errors["new team" if newcomer else "returning"].append((day, loss(p, y)-market_loss))
        for i, prob in enumerate(p):
            groups[f"bin {int(prob*10)}"].append((prob, m[i], i == y, 0))
        prices = odds[key]
        bet = selection(p, prices, y, None)
        if bet:
            i = max(range(3), key=lambda j: p[j]*prices[j])
            row = p[i], m[i], i == y, bet[0]
            rank = "draw" if i == 1 else "underdog" if m[i] < m[2-i] else "favoured"
            for label in ("selected", rank, "new" if newcomer else "established"):
                groups[label].append(row)
    print("Market loss", mean(loss(m,y) for _,_,m,y,_ in test))
    for label, values in errors.items():
        print(label, len(values), "loss delta", round(mean(v for _,v in values),6),
              "95%", interval(values),
              f"xG rows {sum(k[1]==label for k in history)}" if label in DIV.values() else "")
    for label in sorted(groups):
        report(groups[label], label)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--understat")
    args = parser.parse_args()
    run(args.files, args.understat)
