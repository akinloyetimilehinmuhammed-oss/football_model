"""Market list, accuracy statistics, value picks and profit tracking."""
import math

from . import config

# key, group, "yes" label, "no" label
MARKETS = [
    ("o1.5", "Goals", "Over 1.5", "Under 1.5"),
    ("o2.5", "Goals", "Over 2.5", "Under 2.5"),
    ("o3.5", "Goals", "Over 3.5", "Under 3.5"),
    ("gg", "Goals", "GG (both score)", "NG (not both)"),
    ("h1o0.5", "1st half", "1st half over 0.5", "1st half under 0.5"),
    ("h1o1.5", "1st half", "1st half over 1.5", "1st half under 1.5"),
    ("h2o0.5", "2nd half", "2nd half over 0.5", "2nd half under 0.5"),
    ("h2o1.5", "2nd half", "2nd half over 1.5", "2nd half under 1.5"),
    ("ho0.5", "Team goals", "{H} over 0.5", "{H} under 0.5"),
    ("ho1.5", "Team goals", "{H} over 1.5", "{H} under 1.5"),
    ("ao0.5", "Team goals", "{A} over 0.5", "{A} under 0.5"),
    ("ao1.5", "Team goals", "{A} over 1.5", "{A} under 1.5"),
    ("hwtn", "Win to nil", "{H} win to nil", "{H} win to nil: no"),
    ("awtn", "Win to nil", "{A} win to nil", "{A} win to nil: no"),
    ("run3", "3 in a row", "Any team 3 goals in a row", "No team 3 in a row"),
    ("hrun3", "3 in a row", "{H} 3 goals in a row", "{H} 3 in a row: no"),
    ("arun3", "3 in a row", "{A} 3 goals in a row", "{A} 3 in a row: no"),
    ("bc1", "Cards", "Both teams get a card", "Not both teams carded"),
    ("bc2", "Cards", "Both teams 2+ cards", "Not both 2+ cards"),
    ("co6.5", "Corners", "Corners over 6.5", "Corners under 6.5"),
    ("co7.5", "Corners", "Corners over 7.5", "Corners under 7.5"),
    ("co8.5", "Corners", "Corners over 8.5", "Corners under 8.5"),
    ("co9.5", "Corners", "Corners over 9.5", "Corners under 9.5"),
    ("co10.5", "Corners", "Corners over 10.5", "Corners under 10.5"),
]
KEYS = [m[0] for m in MARKETS]


def fair_over(odds, pre="o25", under="u25"):
    o, u = odds.get(pre), odds.get(under)
    if not o or not u:
        return None
    return (1 / o) / (1 / o + 1 / u)


def market_fair(odds):
    """Fair chance of over 2.5 from the market average (margin removed), else Bet365."""
    return fair_over(odds, "avgo25", "avgu25") or fair_over(odds, "o25", "u25")


def blend(p_model, fair, w):
    if fair is None:
        return p_model
    return w * p_model + (1 - w) * fair


def fit_blend(records):
    """records: (p_model, fair, outcome). Best model weight by log-loss."""
    rows = [r for r in records if r[1] is not None]
    if len(rows) < config.BLEND_MIN_RECORDS:
        return {"w": config.BLEND_WEIGHT, "n": len(rows), "source": "default"}
    best = None
    for i in range(21):
        w = i / 20
        ll = 0.0
        for p, f, y in rows:
            q = min(max(w * p + (1 - w) * f, 1e-4), 1 - 1e-4)
            ll -= math.log(q if y else 1 - q)
        if best is None or ll < best[1]:
            best = (w, ll)
    return {"w": best[0], "n": len(rows), "source": "fitted"}


def value_pick(p_over, odds):
    """Better side of over/under 2.5 at Bet365 prices."""
    o, u = odds.get("o25"), odds.get("u25")
    if not o or not u:
        return None
    evo, evu = p_over * o - 1, (1 - p_over) * u - 1
    side = "over" if evo >= evu else "under"
    return {"mk": "o2.5", "side": side, "odd": o if side == "over" else u,
            "p": round(p_over if side == "over" else 1 - p_over, 4),
            "ev": round(max(evo, evu), 4), "value": max(evo, evu) >= config.MIN_EV,
            "best": odds.get("maxo25" if side == "over" else "maxu25")}


def settle_bet(b, outcome_over, close):
    if outcome_over is None:
        return None
    won = outcome_over == 1 if b["side"] == "over" else outcome_over == 0
    pl = b["odd"] - 1 if won else -1.0
    clv = None
    fo = fair_over(close, "avgo25", "avgu25") or fair_over(close, "o25", "u25")
    if fo is not None:
        fs = fo if b["side"] == "over" else 1 - fo
        clv = b["odd"] * fs - 1
    return {"pl": pl, "won": won, "clv": clv}


def summarise(bets):
    if not bets:
        return None
    n = len(bets)
    pl = sum(b["pl"] for b in bets)
    clv = [b["clv"] for b in bets if b.get("clv") is not None]
    return {"n": n, "won": sum(1 for b in bets if b["won"]), "pl": round(pl, 2),
            "roi": round(100 * pl / n, 1), "hit": round(100 * sum(1 for b in bets if b["won"]) / n, 1),
            "clv": None if not clv else round(100 * sum(clv) / len(clv), 1),
            "clv_beat": None if not clv else round(100 * sum(1 for c in clv if c > 0) / len(clv)),
            "proven": n >= config.PROVEN_MIN_BETS and pl > 0}


def accuracy(records):
    """records: list of (probabilities dict, outcomes dict). Per market: games,
    how often the model's more likely side happened, Brier score, and
    calibration bins."""
    out = {}
    for k in KEYS:
        pairs = [(p[k], o[k]) for p, o in records if k in p and k in o]
        if not pairs:
            continue
        hit = sum(1 for q, y in pairs if (q >= 0.5) == (y == 1)) / len(pairs)
        brier = sum((q - y) ** 2 for q, y in pairs) / len(pairs)
        base = sum(y for _, y in pairs) / len(pairs)
        out[k] = {"n": len(pairs), "hit": round(100 * hit, 1), "brier": round(brier, 3),
                  "base": round(100 * base, 1),
                  "avg_p": round(100 * sum(q for q, _ in pairs) / len(pairs), 1)}
    return out


def calibration(pairs, edges=(0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 0.9, 1.01)):
    """pairs: (chance of the side picked, happened)."""
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        g = [(p, y) for p, y in pairs if lo <= p < hi]
        if g:
            out.append({"bin": f"{round(lo*100)}–{min(100, round(hi*100))}%", "n": len(g),
                        "pred": round(100 * sum(p for p, _ in g) / len(g), 1),
                        "hit": round(100 * sum(y for _, y in g) / len(g), 1)})
    return out
