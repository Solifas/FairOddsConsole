"""Train on completed prior seasons, then update team features after each day.
Run python3 research/carryover.py prices/*.csv. Threshold fixed at 60%.
"""
from collections import defaultdict
from itertools import groupby
from math import exp, log
from statistics import mean
import sys

from backtest import read_matches

THRESHOLD = .60


def features(previous, current, home, day):
    # A promoted side has no prior top-flight history. Use a modest prior.
    prior = (sum(x[0] for x in previous)+7)/(len(previous)+5) if previous else 1.05
    points = sum(x[0] for x in current)
    venue = [x for x in current if x[3] == home]
    recent = current[-6:]
    def avg(rows, index, base, n):
        return (sum(x[index] for x in rows)+base*n)/(len(rows)+n)
    return ((points+7)/(len(current)+5), prior,
            (points+12*prior)/(len(current)+12),
            avg(recent,0,1.35,3), avg(venue,0,1.35,6),
            avg(current,1,1.35,8), avg(current,2,1.35,8),
            min(10,(day-current[-1][4]).days)/10 if current else 1.)


def examples(matches):
    history = defaultdict(list)
    for day, group in groupby(sorted(matches), key=lambda m: m[0]):
        season = day.year-(day.month < 7)
        pending = []
        for _, div, h, a, x, y, prices in group:
            sides = []
            for team, gf, ga, host in ((h,x,y,True),(a,y,x,False)):
                cur = history[season,div,team]
                sides.append(features(history[season-1,div,team], cur, host, day))
                pending.append((cur,(3 if gf>ga else int(gf==ga),gf,ga,host,day)))
            gap = [v-w for v,w in zip(*sides)]
            yield season,(day,div,h,a),[1.,*gap],0 if x>y else 1 if x==y else 2,prices
        for team, row in pending:
            team.append(row)


def probabilities(x, model):
    weights, draw = model
    z = exp(sum(v*w for v,w in zip(x,weights)))
    total = z+draw+1/z
    return [z/total, draw/total, (1/z)/total]


def fit(rows, width):
    if not rows:
        raise ValueError("Include at least two earlier seasons")
    w, intercept = [0.]*width, 0.
    for _ in range(90):
        gradient = [0.]*width
        bias = 0.
        model = w, exp(intercept)
        for _,_,x,y,_ in rows:
            h,d,a = probabilities(x,model)
            err = h-a-(1-y)
            bias += d-(y==1)
            for j in range(width):
                gradient[j] += err*x[j]
        w = [v-.4*(g/len(rows)+.01*v) for v,g in zip(w,gradient)]
        intercept -= .4*bias/len(rows)
    return w, exp(intercept)


def split(matches, season):
    rows = list(examples(matches))
    first = min(r[0] for r in rows)
    return ([r for r in rows if first < r[0] < season],
            [r for r in rows if r[0] == season])


def predict(matches, season=2025):
    train, test = split(matches, season)
    model = fit(train,9)
    return {key:probabilities(x,model) for _,key,x,_,_ in test}


def report(rows, model):
    all_rows = []
    for _,key,x,y,odds in rows:
        p = probabilities(x,model)
        i = p.index(max(p))
        all_rows.append((max(p), i==y, odds[i]*(i==y)-1, -log(p[y]),
                         odds.index(min(odds))==y))
    for threshold in (0, THRESHOLD):
        selected = [r for r in all_rows if r[0]>=threshold]
        if selected:
            conf,hit,returns,loss,market = zip(*selected)
            print(threshold,len(hit),sum(hit),*[round(v,5) for v in
                  (mean(hit),mean(conf),mean(returns),mean(loss),mean(market))])


if __name__ == "__main__":
    matches = list(read_matches(sys.argv[1:]))
    print("cutoff count wins accuracy confidence ROI logloss market-hit")
    for season in (2024,2025,2026):
        train,test = split(matches,season)
        if test:
            for width in ([2,4,9] if season!=2026 else [9]):
                print(season,width)
                report(test,fit(train,width))


def audit(matches, season, path):
    """Export all fixtures, including those below the fixed cutoff."""
    import csv
    train, test = split(matches, season)
    model = fit(train, 9)
    labels = ["Home", "Draw", "Away"]
    with open(path, "w", newline="", encoding="utf-8-sig") as out:
        writer = csv.writer(out)
        writer.writerow(["Date","League","Home","Away","Home %","Draw %","Away %",
                         "Prediction","At least 60%","Outcome","Correct","Market favourite",
                         "Average odds for prediction","Simulated net units"])
        for _,(day,div,h,a),x,y,prices in test:
            p = probabilities(x, model)
            i = p.index(max(p))
            selected = p[i] >= THRESHOLD
            writer.writerow([day,div,h,a,*(round(100*v,3) for v in p),labels[i],
                             selected,labels[y],i==y,labels[prices.index(min(prices))],
                             prices[i],round(prices[i]*(i==y)-1,2) if selected else ""])
