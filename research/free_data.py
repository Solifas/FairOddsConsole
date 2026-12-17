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


def compare(files):
    """Compare each change in isolation on identical eligible fixtures."""
    matches = list(read_matches(files))
    variants = {
        "Baseline": {},
        "Decay365": {"half_life": 365},
        "Opponent": {"adjust": True},
        "Combined": {"half_life": 365, "adjust": True},
    }
    scores = {}
    for name, options in variants.items():
        for day, div, home, away, model, market, y in evaluate(matches, **options):
            row = scores.setdefault((day, div, home, away), {})
            row[name] = -math.log(max(model[y], 1e-15))
            row["Market"] = -math.log(market[y])
    if not scores:
        raise ValueError("No eligible matches")
    print("Loaded", len(matches), "Scored", len(scores))
    for recent in (None, False, True):
        print("All dates" if recent is None else "2025/26+" if recent else "Before July 2025")
        print("League N", *variants, "Market")
        for league in sorted(LEAGUES) + ["All"]:
            rows = [row for (day, div, _, _), row in scores.items()
                    if (recent is None or (day >= date(2025, 7, 1)) == recent)
                    and league in (div, "All")]
            if rows:
                print(league, len(rows), *(round(mean(r[k] for r in rows), 6)
                                          for k in [*variants, "Market"]))


if __name__ == "__main__":
    if sys.argv[1:]:
        compare(sys.argv[1:])
    else:
        with tempfile.TemporaryDirectory() as temp:
            run(Path(temp))
