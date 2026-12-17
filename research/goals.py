"""Historical independent Poisson markets. Prices only used after forecasting."""
import csv
import math
from datetime import date, datetime
from backtest import evaluate, forecast, poisson

LABELS = [f"Over {i}.5 goals" for i in range(5)] + [
    "Both teams score", "Home scores", "Away scores", "Home clean sheet",
    "Away clean sheet", "Home or draw", "Away or draw", "Either team wins",
    "Home scores 2+", "Away scores 2+"]


def markets(h, a):
    home, draw, away = forecast(h, a)
    x, y = math.exp(-h), math.exp(-a)
    total = poisson(h+a)
    return [max(0., 1-sum(total[:i+1])) for i in range(5)] + [
        (1-x)*(1-y), 1-x, 1-y, y, x, 1-away, 1-home, 1-draw,
        1-x*(1+h), 1-y*(1+a)]


def outcomes(h, a):
    return [h+a>i for i in range(5)] + [
        min(h,a)>0, h>0, a>0, a==0, h==0, h>=a, a>=h, h!=a, h>=2, a>=2]


def build_goals(matches, files):
    prices = {}
    for path in files:
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if not row.get("Div") or not row.get("Avg>2.5") or not row.get("Avg<2.5"):
                    continue
                pair = [float(row["Avg"+side+"2.5"]) for side in "><"]
                if all(math.isfinite(x) and x>1 for x in pair):
                    day = datetime.strptime(row["Date"], "%d/%m/%Y").date()
                    prices[day,row["Div"],row["HomeTeam"],row["AwayTeam"]] = pair
    scores = {m[:4]:m[4:6] for m in matches}
    rows = []
    for day, div, home, away, _, _, _, rates in evaluate(matches, include_rates=True):
        if day < date(2025,7,1):
            continue
        key = day, div, home, away
        result = scores[key]
        rows.append([day.isoformat(), div, home, away, rates, markets(*rates),
                     outcomes(*result), prices.get(key), result])
    return {"labels": LABELS, "rows": rows[::-1]}
