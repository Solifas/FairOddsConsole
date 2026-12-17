"""Run python3 research/dashboard.py prices/*.csv goaldata/*.csv and open FairOdds.html.
For 2026/27 goals include E0, SP1, F1, I1, D1 CSVs from JanisJoo/voorspellingsbot
data/fd/2627_*.csv at c71e5e2816644f99525fabc02dd43cf29e3eebb7.
Without files, download historical seasons. Refresh upcoming.csv and include current
completed results when regenerating the upcoming page.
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
from goals import build_goals
from upcoming import forecasts, SAST
from datetime import datetime


def build(files):
    files = list(files)
    all_matches = sorted(read_matches(files))
    matches = [m for m in all_matches if m[0] < date(2026,7,1)]
    goal_data = build_goals(all_matches, files)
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
    goals = Path(__file__).with_name("goal_view.js").read_text(encoding="utf8")
    packed_goals = json.dumps(goal_data, separators=(",", ":")).replace("<", r"\u003c")
    template = template.replace("/*GOAL_VIEW*/", goals.replace("/*GOAL_DATA*/{}", packed_goals))
    future = forecasts(all_matches, datetime.now(SAST).date())
    landing = Path(__file__).with_name("upcoming_view.js").read_text(encoding="utf8")
    encoded = json.dumps(future, separators=(",", ":")).replace("<", r"\u003c")
    template = template.replace("/*UPCOMING_VIEW*/", landing.replace("/*UPCOMING_DATA*/{}", encoded))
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
