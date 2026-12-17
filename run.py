"""Run the football model: download, merge, predict, write docs/index.html.

  python run.py                 everything
  python run.py --comps E0,D1   only some competitions (quick test)
  python run.py --demo          made-up data, no internet needed
"""
import argparse
import time
from datetime import datetime, timezone

from fball import config, dashboard
from fball.merge import merge
from fball.pipeline import build
from fball.sources import fetch_all


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--comps", help="comma-separated competition codes, e.g. E0,SP1,UCL")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--no-refresh", action="store_true", help="reuse downloaded files")
    a = ap.parse_args()
    if a.demo:
        import demo
        demo.run_demo()
        return
    t0 = time.time()
    now = datetime.now(timezone.utc)
    comps = [c.strip().upper() for c in a.comps.split(",")] if a.comps else None
    if comps:
        bad = [c for c in comps if c not in config.COMPS]
        if bad:
            raise SystemExit(f"Unknown codes: {bad}. Codes are listed in fball/config.py")
    print("Downloading results, fixtures and odds...")
    rows = fetch_all(now, comps, refresh=not a.no_refresh)
    games = merge(rows)
    print(f"  {len(rows)} rows from all sources -> {len(games)} games after merging")
    print("Fitting the model and backtesting...")
    payload = build(games, now)
    path = dashboard.write(payload, config.ROOT / "docs" / "index.html")
    comps_up = len({g["comp"] for g in payload["games"]})
    print(f"Done in {time.time() - t0:.0f}s. {len(payload['games'])} upcoming games in {comps_up} competitions -> {path}")


if __name__ == "__main__":
    main()
