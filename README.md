# Fair Odds Console

Console application that fetches fixtures and odds from API-Football, models expected goals via a Poisson process, converts model probabilities into fair odds, and highlights positive-edge markets.

## Prerequisites
- .NET 8 SDK
- API-Football key available as environment variable `API_FOOTBALL_KEY`

## Running
```bash
# restore & run (uses bundled .NET 8 SDK pinned to runtime pack 8.0.8)
export API_FOOTBALL_KEY="<your key>"
DOTNET_ROOT=$PWD/.dotnet8 PATH=$DOTNET_ROOT:$PATH DOTNET_CLI_HOME=$PWD/.dotnet dotnet build
DOTNET_ROOT=$PWD/.dotnet8 PATH=$DOTNET_ROOT:$PATH DOTNET_CLI_HOME=$PWD/.dotnet dotnet run
```

The app fetches fixtures in the next 24 hours, retrieves odds for each fixture, prints modeled probabilities and fair prices, and lists only markets with an edge greater than 0.02.

## Notes
- `NuGet.Config` clears external feeds to avoid network calls; no external packages are required.
- If you prefer a global SDK, install .NET 8 locally and remove/ignore `.dotnet8`.

## Historical research (separate from the live console)

Python 3.10+, standard library only. From the repository root run
`python3 -m unittest discover -s research`.

Place completed-season [Football-Data](https://www.football-data.co.uk/downloadm.php)
CSVs in a local data folder. Use UTF-8, day/month/year dates and columns
Div, Date, HomeTeam, AwayTeam, FTHG, FTAG, AvgH, AvgD, AvgA.
Supported divisions are E0 (England), SP1 (Spain), D1 (Germany), I1 (Italy)
and F1 (France). Run `python3 research/backtest.py data/*.csv` in Bash.

The first 100 games per division train the model. Later games use only earlier
calendar dates. Venue-specific scoring and conceding rates use ten games of
league-average smoothing and all prior seasons supplied, without time decay.
Missing prices exclude a game from scoring but its result still trains future dates.
The market baseline normalizes reciprocal average pre-closing odds.
Lower 1X2 log loss is better. Average prices are not guaranteed executable.
This comparison does not estimate profit. Keep a final season aside when tuning.
