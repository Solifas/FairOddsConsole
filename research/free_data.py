"""Run a free five-season evaluation with no API key or third-party packages."""
import math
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
    matches = list(read_matches(files))
    results = list(evaluate(matches))
    print("Loaded", len(matches), "Scored", len(results))
    for recent in (False, True):
        print("2025/26" if recent else "2021/22 to 2024/25")
        print("League N ModelLoss MarketLoss")
        for league in sorted(LEAGUES) + ["All"]:
            pairs = [(-math.log(m[y]), -math.log(b[y]))
                     for day, div, _, _, m, b, y in results
                     if (day >= date(2025, 7, 1)) == recent and league in (div, "All")]
            if not pairs:
                raise ValueError(f"No eligible matches for {league}")
            print(league, len(pairs), *(round(mean(v), 6) for v in zip(*pairs)))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp))
