# Football predictions

Free data, combined from four sources:
- **football-data.co.uk**: results, half-time, cards, corners and Bet365/market odds (main European + 16 extra leagues; updated twice a week)
- **ESPN** (unofficial public feed): fresh results, fixtures, goal order and cards for 60+ competitions
- **football-data.org** (optional free key): top 12 competitions
- **OpenLigaDB**: German leagues

## Run on your laptop
```
py -m pip install -r requirements.txt
py run.py --comps E0      (quick test with the Premier League)
py run.py                 (everything; the first run takes 10-20 minutes)
```
Open `docs/index.html`.

## Phone dashboard (GitHub)
1. New public repo `football-model`, upload everything in this folder (keep the `.github` folder).
2. Settings → Pages → Source: **GitHub Actions**.
3. Optional: Settings → Secrets and variables → Actions → New secret `FOOTBALL_DATA_KEY` (free key from football-data.org).
4. Actions → football-predictions → Run workflow. It then runs 6 times a day (before 12am, 4am, 8am, 12pm, 4pm, 8pm UK time).

Competition codes and settings are in `fball/config.py`.
