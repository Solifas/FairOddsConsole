"""Run python3 research/dashboard.py prices/*.csv and open FairOdds.html.
Without files, download the five seasons using the existing free_data loader.
"""
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

from backtest import evaluate, read_matches
from free_data import download
from ratings import build_ratings
from strength import predict


def build(files):
    matches = sorted(read_matches(files))
    if any(m[0] >= date(2026, 7, 1) for m in matches):
        raise ValueError("Reserved season")
    raw = {m[:4]: m[4:] for m in matches}
    strengths = predict(matches)
    rows = []
    for e, d in zip(evaluate(matches, elo=True, k=40),
                    evaluate(matches, rho=-.05), strict=True):
        assert e[:4] == d[:4]
        if e[0] >= date(2025, 7, 1):
            h, a, odds = raw[e[:4]]
            rows.append([e[0].isoformat(), *e[1:4], e[4], d[4], odds, h, a, strengths[e[:4]]])
    if not rows:
        raise ValueError("Include 2025/26 and earlier training data")
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    engine = Path(__file__).with_name("strategy.js").read_text(encoding="utf8")
    template = template.replace("/*STRATEGY*/", engine)
    info, _ = build_ratings(matches)
    view = Path(__file__).with_name("team_view.js").read_text(encoding="utf8")
    packed = json.dumps(info, separators=(",", ":")).replace("<", r"\u003c")
    template = template.replace("/*TEAM_VIEW*/", view.replace("/*RATINGS*/{}", packed))
    payload = json.dumps(rows, separators=(",", ":")).replace("<", r"\u003c")
    Path("FairOdds.html").write_text(template.replace("/*DATA*/[]", payload), encoding="utf8")
    print("FairOdds.html generated with", len(rows), "matches")


if __name__ == "__main__":
    if sys.argv[1:]:
        build(sys.argv[1:])
    else:
        from backtest import LEAGUES
        with tempfile.TemporaryDirectory() as folder:
            for season in ("2122", "2223", "2324", "2425", "2526"):
                for div in sorted(LEAGUES):
                    raw = download(season, div)
                    try:
                        text = raw.decode("utf-8-sig")
                    except UnicodeDecodeError:
                        text = raw.decode("cp1252")
                    (Path(folder)/f"{season}{div}.csv").write_text(text, encoding="utf8")
            build(Path(folder).glob("*.csv"))
