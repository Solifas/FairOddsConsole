"""Run a free five-season evaluation with no API key or third-party packages."""
import math
import sys
import time
import tempfile
from pathlib import Path
from urllib.request import urlopen
from datetime import date
from statistics import mean
from backtest import LEAGUES, evaluate, read_matches


def download(season, div):
    for host in ("www.football-data.co.uk", "football-data.co.uk"):
        url = f"https://{host}/mmz4281/{season}/{div}.csv"
        try:
            with urlopen(url, timeout=30) as response:
                raw = response.read()
                if b"AvgH" in raw and b"FTHG" in raw:
                    return raw
        except OSError as exc:
            print(url, exc)
            time.sleep(1)
    raise RuntimeError(f"Download failed for {season}")


def run(folder):
    files = []
    for season in ("2122", "2223", "2324", "2425", "2526"):
        for div in sorted(LEAGUES):
            path = folder / f"{season}-{div}.csv"
            raw = download(season, div)
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252")
            path.write_text(text, encoding="utf-8")
            files.append(path)
            time.sleep(0.5)
    compare(files)


CUTOFF = date(2025, 7, 1)


def scale(probs, temperature):
    weights = [p ** (1 / temperature) for p in probs]
    return [w / sum(weights) for w in weights]


def loss(p, y):
    return -math.log(max(p[y], 1e-15))


def metrics(rows):
    """Log loss, multiclass Brier, 10-bin top-label ECE, signed confidence gap."""
    bins = [[0, 0.] for _ in range(10)]
    losses = brier = 0.
    for p, y in rows:
        losses += loss(p, y)
        brier += sum((v - (i == y)) ** 2 for i, v in enumerate(p))
        confidence = max(p)
        bucket = bins[min(int(confidence * 10), 9)]
        bucket[0] += 1
        bucket[1] += confidence - (p.index(confidence) == y)
    n = len(rows)
    return (losses / n, brier / n, sum(abs(g) for _, g in bins) / n,
            sum(g for _, g in bins) / n)


def compare(files):
    matches = list(read_matches(files))
    variants = {
        "Baseline": {}, "Opponent": {"adjust": True},
        "Combined": {"half_life": 365, "adjust": True},
        "Elo": {"elo": True},
        **{f"Decay{days}": {"half_life": days} for days in (90, 180, 365, 730)},
        **{f"DC{rho}": {"rho": rho} for rho in (-0.1, -0.05, 0.05)},
    }
    scores = {}
    for name, options in variants.items():
        for day, div, home, away, model, market, y in evaluate(matches, **options):
            row = scores.setdefault((day, div, home, away, y), {})
            row[name] = model
            row["Market"] = market
    if not scores or any(len(r) != len(variants)+1 for r in scores.values()):
        raise ValueError("Expected common nonempty fixtures")
    print("Loaded", len(matches), "Scored", len(scores))
    for name in ("Baseline", "Elo"):
        dev = [(r[name], k[-1]) for k, r in scores.items() if k[0] < CUTOFF]
        if dev:
            temp = min((1., .7, .8, .9, 1.1, 1.2, 1.3),
                       key=lambda t: sum(loss(scale(p, t), y) for p, y in dev))
            print(name, "development temperature", temp)
            for r in scores.values():
                r[name + "_scaled"] = scale(r[name], temp)
    for recent in (False, True):
        sample = [(k, r) for k, r in scores.items() if (k[0] >= CUTOFF) == recent]
        if not sample:
            continue
        print("July 2025 onwards" if recent else "Development", len(sample))
        print("Model LogLoss Brier ECE ConfidenceMinusAccuracy")
        for name in sample[0][1]:
            print(name, *(round(v, 6) for v in metrics([(r[name], k[-1]) for k, r in sample])))
        print("League N Baseline Elo Market (log loss)")
        for league in sorted(LEAGUES):
            group = [(r, k[-1]) for k, r in sample if k[1] == league]
            if group:
                print(league, len(group), *(round(mean(loss(r[m], y) for r, y in group), 6)
                                             for m in ("Baseline", "Elo", "Market")))


if __name__ == "__main__":
    if sys.argv[1:]:
        compare(sys.argv[1:])
    else:
        with tempfile.TemporaryDirectory() as temp:
            run(Path(temp))
