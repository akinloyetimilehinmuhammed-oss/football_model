"""Fit the model, backtest it, predict upcoming games, track results, build the payload."""
from datetime import timedelta

from . import config
from .markets import (KEYS, MARKETS, accuracy, blend, calibration, fit_blend, market_fair,
                      settle_bet, summarise, value_pick)
from .model import FootballModel, h2h_factor, h2h_games, markets, outcomes
from .sources import load_json, save_json

BACKTEST_WEEKS = 12


def _r(x, d=3):
    return None if x is None else round(float(x), d)


def label(code):
    c = config.COMPS[code]
    return f'{c["region"]} {c["name"]}'


def predict(model, g, all_games, with_h2h=True):
    lh, la = model.goals(g["comp"], g["hk"], g["ak"])
    meet = []
    if with_h2h:
        meet = h2h_games(all_games, g["hk"], g["ak"], g["date"])
        fh, fa = h2h_factor(model, meet, g["hk"])
        lh, la = lh * fh, la * fa
    p = markets(lh, la, model.ht_share.get(g["comp"], 0.445), model.rho,
                cards=model.counts("cards", g["comp"], g["hk"], g["ak"]),
                corners=model.counts("corners", g["comp"], g["hk"], g["ak"]),
                has_ht=model.has_ht.get(g["comp"], config.COMPS[g["comp"]].get("uk") is not None))
    return lh, la, p, meet


def _brief(g):
    return {"d": g["date"].strftime("%d %b %y"), "c": label(g["comp"]), "h": g["home"], "a": g["away"],
            "s": f'{g["hg"]}-{g["ag"]}', "ht": f'{g["hthg"]}-{g["htag"]}' if g.get("hthg") is not None else "",
            "cr": (g["hc"] + g["ac"]) if g.get("hc") is not None else None,
            "cd": f'{g["hy"]}-{g["ay"]}' if g.get("hy") is not None else ""}


def _form(fin, key, before, n=6):
    out = []
    for g in reversed(fin):
        if g["date"] >= before:
            continue
        if key in (g["hk"], g["ak"]):
            home = g["hk"] == key
            gf, ga = (g["hg"], g["ag"]) if home else (g["ag"], g["hg"])
            out.append({"d": g["date"].strftime("%d %b"), "o": g["away"] if home else g["home"],
                        "v": "H" if home else "A", "r": "W" if gf > ga else ("D" if gf == ga else "L"),
                        "s": f"{gf}-{ga}"})
            if len(out) == n:
                break
    return out


def _base_rates(model, now):
    """How often each market happens in each competition (last year), for comparison."""
    recs = {}
    for g in model.train:
        if g["date"] >= now - timedelta(days=365):
            recs.setdefault(g["comp"], []).append(outcomes(g))
    glob = {}
    for k in KEYS:
        ys = [o[k] for rs in recs.values() for o in rs if k in o]
        glob[k] = sum(ys) / len(ys) if ys else None
    out = {}
    for c, rs in recs.items():
        out[c] = {}
        for k in KEYS:
            ys = [o[k] for o in rs if k in o]
            if glob.get(k) is None:
                continue
            out[c][k] = round((sum(ys) + 30 * glob[k]) / (len(ys) + 30), 3)
    return out, glob


def build(games, now):
    fin = [g for g in games if g["status"] == "FT" and g.get("hg") is not None]
    model = FootballModel(games, now)
    if not model.ok:
        raise SystemExit("Not enough finished games to fit the model yet.")
    base, base_glob = _base_rates(model, now)

    # ---- backtest: refit every week, predict the following week's games
    bt = []
    start = now - timedelta(weeks=BACKTEST_WEEKS)
    t = start
    while t < now:
        m = FootballModel(games, t)
        if m.ok:
            week = [g for g in fin if t <= g["date"] < min(now, t + timedelta(days=7))]
            for g in week:
                if not (m.knows(g["hk"]) and m.knows(g["ak"])):
                    continue
                lh, la, p, _ = predict(m, g, fin, with_h2h=False)
                bt.append({"g": g, "p": p, "o": outcomes(g), "lh": lh, "la": la})
        t += timedelta(days=7)
    print(f"  backtest: {len(bt)} games over {BACKTEST_WEEKS} weeks")

    # blend weight for over/under 2.5, learned from backtest games with odds
    blend_info = fit_blend([(r["p"]["o2.5"], market_fair(r["g"]["odds"]), r["o"].get("o2.5"))
                            for r in bt if "o2.5" in r["o"]])
    w = blend_info["w"]

    # backtest betting record (Bet365 prices before kick-off, closing prices for CLV)
    bt_bets = []
    for r in bt:
        g = r["g"]
        pb = blend(r["p"]["o2.5"], market_fair(g["odds"]), w)
        vp = value_pick(pb, g["odds"])
        if vp and vp["value"]:
            s = settle_bet(vp, r["o"].get("o2.5"), g["close"])
            if s:
                bt_bets.append({**s, "comp": g["comp"]})

    # ---- upcoming games
    history = load_json("predictions_history.json", {}) or {}
    horizon = now + timedelta(days=config.DAYS_AHEAD)
    up = [g for g in games if g["status"] == "NS" and now - timedelta(hours=2) <= g["date"] <= horizon]
    out_games = []
    for g in up:
        known_h, known_a = model.knows(g["hk"]), model.knows(g["ak"])
        rec = {"id": g["id"], "comp": g["comp"], "date": g["date"].isoformat(),
               "home": g["home"], "away": g["away"]}
        if not (known_h or known_a):
            rec["nodata"] = True
            out_games.append(rec)
            continue
        lh, la, p, meet = predict(model, g, fin)
        fair = market_fair(g["odds"])
        p_raw25 = p["o2.5"]
        p["o2.5"] = blend(p_raw25, fair, w)
        vp = value_pick(p["o2.5"], g["odds"])
        cards = model.counts("cards", g["comp"], g["hk"], g["ak"])
        corners = model.counts("corners", g["comp"], g["hk"], g["ak"])
        rec.update({
            "known": known_h and known_a,
            "xg": [_r(lh, 2), _r(la, 2)],
            "p": {k: _r(v) for k, v in p.items()},
            "raw25": _r(p_raw25),
            "base": base.get(g["comp"], {}),
            "odds": {k: v for k, v in g["odds"].items()},
            "pick": vp,
            "xc": [_r(cards[0], 2), _r(cards[1], 2)] if cards else None,
            "xk": [_r(corners[0], 2), _r(corners[1], 2)] if corners else None,
            "h2h": [_brief(x) for x in meet],
            "fh": _form(fin, g["hk"], g["date"]), "fa": _form(fin, g["ak"], g["date"]),
        })
        out_games.append(rec)
        prev = history.get(g["id"], {})
        bets = dict(prev.get("bets") or {})
        if vp and vp["value"] and "o2.5" not in bets:
            bets["o2.5"] = {k: vp[k] for k in ("side", "odd", "p", "ev")}
        history[g["id"]] = {"comp": g["comp"], "date": rec["date"], "home": g["home"], "away": g["away"],
                            "p": rec["p"], "xg": rec["xg"], "odds": rec["odds"], "bets": bets,
                            "open": prev.get("open") or rec["odds"],
                            "made": prev.get("made", now.isoformat()), "updated": now.isoformat()}

    # ---- live record: earlier predictions whose games have finished
    by_id = {g["id"]: g for g in fin}
    live, live_bets = [], []
    for gid, h in history.items():
        g = by_id.get(gid)
        if not g:
            continue
        o = outcomes(g)
        h["result"] = {"hg": g["hg"], "ag": g["ag"]}
        live.append((h["p"], o, h, gid))
        b = (h.get("bets") or {}).get("o2.5")
        if b:
            s = settle_bet(b, o.get("o2.5"), g["close"])
            if s:
                live_bets.append({**s, "comp": h["comp"], "date": h["date"]})
                h["bet_result"] = s
    cutoff = (now - timedelta(days=45)).isoformat()
    history = {k: v for k, v in history.items() if "result" in v or v["date"] >= cutoff}
    save_json("predictions_history.json", history)

    # ---- past days
    past_from = now - timedelta(days=config.PAST_DAYS)
    past = {}
    for r in bt:
        g = r["g"]
        if g["date"] >= past_from:
            past[g["id"]] = {"src": "replay", "p": {k: _r(v) for k, v in r["p"].items()}}
    for p_, o, h, gid in live:
        if gid in history and h["date"] >= past_from.isoformat():
            past[gid] = {"src": "live", "p": p_, "bet": h.get("bets", {}).get("o2.5"),
                         "bet_result": h.get("bet_result")}
    past_list = []
    for gid, v in past.items():
        g = by_id.get(gid)
        if not g:
            continue
        past_list.append({"id": gid, "comp": g["comp"], "date": g["date"].isoformat(),
                          "home": g["home"], "away": g["away"], "o": outcomes(g),
                          "score": f'{g["hg"]}-{g["ag"]}',
                          "ht": f'{g["hthg"]}-{g["htag"]}' if g.get("hthg") is not None else "",
                          "corners": (g["hc"] + g["ac"]) if g.get("hc") is not None else None,
                          "cards": f'{g["hy"]}-{g["ay"]}' if g.get("hy") is not None else "", **v})
    past_list.sort(key=lambda r: r["date"])

    # ---- accuracy
    def picked_pairs(recs):
        pairs = []
        for p, o in recs:
            for k in KEYS:
                if k in p and k in o:
                    q = p[k]
                    pairs.append((max(q, 1 - q), int((q >= 0.5) == (o[k] == 1))))
        return pairs
    bt_recs = [(r["p"], r["o"]) for r in bt]
    live_recs = [(p_, o) for p_, o, _, _ in live]
    comps_used = sorted({g["comp"] for g in fin if g["date"] >= now - timedelta(days=60)} |
                        {g["comp"] for g in up})
    leagues = []
    for c in comps_used:
        cc = model.cidx.get(c)
        leagues.append({
            "code": c, "label": label(c), "games": sum(1 for g in model.train if g["comp"] == c),
            "upcoming": sum(1 for g in up if g["comp"] == c),
            "goals": _r(sum(g["hg"] + g["ag"] for g in model.train if g["comp"] == c) /
                        max(1, sum(1 for g in model.train if g["comp"] == c)), 2),
            "home_adv": None if cc is None else _r(model.home[cc], 2),
            "ht": bool(model.has_ht.get(c)),
            "cards": bool(model.cards and c in model.cards["comps"]),
            "corners": bool(model.corners and c in model.corners["comps"]),
            "bt": accuracy([(r["p"], r["o"]) for r in bt if r["g"]["comp"] == c]).get("o2.5"),
        })

    out_games.sort(key=lambda r: r["date"])
    return {
        "generated": now.isoformat(),
        "meta": {c: {"name": v["name"], "region": v["region"], "flag": v["flag"]}
                 for c, v in config.COMPS.items()},
        "markets": [{"k": k, "g": gname, "y": y, "n": n} for k, gname, y, n in
                    MARKETS],
        "games": out_games,
        "past": past_list,
        "past_days": config.PAST_DAYS,
        "leagues": leagues,
        "base_glob": {k: _r(v) for k, v in base_glob.items()},
        "settings": {"min_ev": config.MIN_EV, "proven_n": config.PROVEN_MIN_BETS},
        "accuracy": {
            "backtest": accuracy(bt_recs), "backtest_n": len(bt),
            "live": accuracy(live_recs), "live_n": len(live),
            "calib_bt": calibration(picked_pairs(bt_recs)),
            "calib_live": calibration(picked_pairs(live_recs)),
            "profit_bt": summarise(bt_bets),
            "profit_live": summarise(live_bets),
            "blend": blend_info,
        },
    }
