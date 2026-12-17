"""Made-up leagues in the same formats as the real sources, to test everything offline."""
import math
import random
from datetime import datetime, timedelta, timezone

import numpy as np

from fball import config, dashboard
from fball.merge import merge
from fball.pipeline import build

rng = np.random.default_rng(7)
random.seed(7)

WORLD = {  # comp: (n teams, sources, avg goals per side)
    "E0": (12, ("uk", "espn"), 1.4), "E1": (12, ("uk", "espn"), 1.25),
    "D1": (10, ("uk", "espn", "oldb"), 1.55), "USA": (10, ("uk", "espn"), 1.45),
    "KSA": (8, ("espn",), 1.4), "UCL": (0, ("espn",), 1.45),
}
CITIES = ["North", "South", "East", "West", "River", "Hill", "Lake", "Port", "Bay", "Park", "Glen", "Ash"]


def names(comp, i):
    base = f"{CITIES[i % 12]} {comp} {'United' if i % 2 else 'City'}"
    short = base.replace("United", "Utd")
    return {"uk": short, "espn": base + " FC", "oldb": "1. " + base, "fd": base}


def make(today):
    teams = {}
    for comp, (n, srcs, g) in WORLD.items():
        for i in range(n):
            lvl = {"E0": 0.25, "E1": 0.0, "D1": 0.2, "USA": -0.1, "KSA": -0.15}[comp]
            teams[(comp, i)] = {"att": rng.normal(lvl, 0.25), "dfn": rng.normal(-lvl, 0.2),
                                "card": rng.normal(0, 0.2), "corn": rng.normal(0, 0.15),
                                "espn_id": f"{comp}{i}"}
    rows = []
    start = today - timedelta(days=500)
    for comp, (n, srcs, gl) in WORLD.items():
        if comp == "UCL":
            continue
        d = start
        while d < today + timedelta(days=7):
            order = list(range(n)); random.shuffle(order)
            for k in range(0, n, 2):
                rows += game(comp, order[k], order[k + 1], comp, order[k], comp, order[k + 1], d, srcs, gl, teams, today)
            d += timedelta(days=4)
    # Champions League: top teams of E0 and D1
    d = start + timedelta(days=20)
    while d < today + timedelta(days=7):
        hc, ac = random.choice([("E0", "D1"), ("D1", "E0"), ("E0", "E0"), ("D1", "D1")])
        hi, ai = random.randrange(4), random.randrange(4)
        if (hc, hi) != (ac, ai):
            rows += game("UCL", hi, ai, hc, hi, ac, ai, d, ("espn",), 1.45, teams, today)
        d += timedelta(days=9)
    return rows


def game(comp, hi, ai, hc, hidx, ac, aidx, d, srcs, gl, teams, today):
    H, A = teams[(hc, hidx)], teams[(ac, aidx)]
    when = d.replace(hour=random.choice([12, 15, 17, 19]), minute=0) + timedelta(hours=random.randrange(0, 3) * 24)
    lh = math.exp(math.log(gl) + 0.15 + H["att"] - A["dfn"])
    la = math.exp(math.log(gl) + A["att"] - H["dfn"])
    played = when < today - timedelta(hours=2)
    rec = {"comp": comp, "date": when, "odds": {}, "close": {}}
    if played:
        h1, a1 = rng.poisson(lh * 0.45), rng.poisson(la * 0.45)
        h2, a2 = rng.poisson(lh * 0.55), rng.poisson(la * 0.55)
        hg, ag = h1 + h2, a1 + a2
        seq = list("H" * hg + "A" * ag); random.shuffle(seq)
        rec.update(status="FT", hg=int(hg), ag=int(ag), hthg=int(h1), htag=int(a1), seq="".join(seq),
                   hy=int(rng.poisson(1.9 * math.exp(H["card"]))), ay=int(rng.poisson(2.1 * math.exp(A["card"]))),
                   hc=int(rng.negative_binomial(20, 20 / (20 + 5.4 * math.exp(H["corn"])))),
                   ac=int(rng.negative_binomial(20, 20 / (20 + 4.4 * math.exp(A["corn"])))))
    else:
        rec["status"] = "NS"
    # Bet365-style over/under 2.5 odds around the true chance, sharper at close
    from fball.model import score_grid
    def ou(noise):
        g = score_grid(lh * math.exp(noise), la * math.exp(noise))
        t = np.add.outer(np.arange(g.shape[0]), np.arange(g.shape[0]))
        po = float(g[t > 2.5].sum())
        return round(1 / (po * 1.06), 2), round(1 / ((1 - po) * 1.06), 2), round(1 / (po * 1.03), 2), round(1 / ((1 - po) * 1.03), 2)
    o, u, ao, au = ou(rng.normal(0, 0.12))
    rec["odds"] = {"o25": o, "u25": u, "avgo25": ao, "avgu25": au, "maxo25": round(ao * 1.02, 2), "maxu25": round(au * 1.02, 2)}
    if played:
        o, u, ao, au = ou(rng.normal(0, 0.05))
        rec["close"] = {"o25": o, "u25": u, "avgo25": ao, "avgu25": au}
    out = []
    for s in srcs:
        if comp == "UCL" or s == "espn" or s == "oldb" or s == "uk":
            r = dict(rec)
            r["src"] = s
            r["home"], r["away"] = names(hc, hidx)[s], names(ac, aidx)[s]
            if s == "uk":
                r.pop("seq", None)
            else:
                r["odds"], r["close"] = {}, {}
                for k in ("hc", "ac"):
                    r.pop(k, None)
                if s == "oldb":
                    r.pop("hy", None); r.pop("ay", None)
            if s == "espn":
                r["espn_home_id"], r["espn_away_id"] = teams[(hc, hidx)]["espn_id"], teams[(ac, aidx)]["espn_id"]
                r["date"] = when
            if s == "uk":
                r["date"] = when.replace(minute=0)
                if comp == "USA":
                    for k in ("hthg", "htag", "hy", "ay", "hc", "ac"):
                        r.pop(k, None)
            out.append(r)
    return out


def run_demo(days=10):
    config.DATA_DIR = config.ROOT / "demo_data"
    config.DATA_DIR.mkdir(exist_ok=True)
    for f in config.DATA_DIR.glob("*.json"):
        f.unlink()
    today = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows_all = make(today)
    payload = None
    for d in range(days, -1, -1):
        now = today - timedelta(days=d)
        rows = []
        for r in rows_all:
            r2 = dict(r)
            if r2["date"] >= now - timedelta(hours=2):
                r2["status"] = "NS"
                for k in ("hg", "ag", "hthg", "htag", "seq", "hy", "ay", "hc", "ac"):
                    r2.pop(k, None)
                r2["close"] = {}
            rows.append(r2)
        games = merge(rows)
        payload = build(games, now)
    payload["demo"] = True
    path = dashboard.write(payload, config.ROOT / "docs" / "demo.html")
    print(f"Demo done: {len(payload['games'])} upcoming games -> {path}")
    return payload


if __name__ == "__main__":
    run_demo()
