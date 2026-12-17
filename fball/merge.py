"""Match team names across sources and merge duplicate games into one record."""
import difflib
import hashlib
import re
import unicodedata
from datetime import timedelta

from . import config

PRIORITY = {"uk": 0, "fd": 1, "oldb": 2, "espn": 3}

STOP = {"fc", "cf", "afc", "sc", "ac", "as", "ss", "sv", "fk", "sk", "cd", "ud", "rc", "rcd", "club",
        "de", "the", "calcio", "vfl", "vfb", "tsg", "bsc", "cfc", "ssc", "us", "aj", "ogc", "losc",
        "fsv", "spvgg", "if", "bk", "ik", "ff", "aik", "nk", "sl", "sad", "ca", "ec", "se", "cr", "1"}
ABBR = {
    "man city": "manchester city", "man united": "manchester united", "man utd": "manchester united",
    "manchester utd": "manchester united", "nott m forest": "nottingham forest",
    "nottm forest": "nottingham forest", "nottingham": "nottingham forest",
    "sheffield weds": "sheffield wednesday", "sheff wed": "sheffield wednesday",
    "sheffield utd": "sheffield united", "sheff utd": "sheffield united",
    "wolves": "wolverhampton wanderers", "wolverhampton": "wolverhampton wanderers",
    "tottenham": "tottenham hotspur", "spurs": "tottenham hotspur", "qpr": "queens park rangers",
    "west brom": "west bromwich albion", "brighton": "brighton hove albion",
    "brighton and hove albion": "brighton hove albion", "newcastle": "newcastle united",
    "west ham": "west ham united", "leicester": "leicester city", "leeds": "leeds united",
    "norwich": "norwich city", "stoke": "stoke city", "hull": "hull city", "cardiff": "cardiff city",
    "swansea": "swansea city", "luton": "luton town", "ipswich": "ipswich town",
    "birmingham": "birmingham city", "coventry": "coventry city", "bristol city": "bristol city",
    "preston": "preston north end", "blackburn": "blackburn rovers", "plymouth": "plymouth argyle",
    "derby": "derby county", "oxford": "oxford united", "peterboro": "peterborough united",
    "peterborough": "peterborough united", "mk dons": "milton keynes dons",
    "ath madrid": "atletico madrid", "atl madrid": "atletico madrid", "atletico": "atletico madrid",
    "ath bilbao": "athletic bilbao", "athletic club": "athletic bilbao", "sociedad": "real sociedad",
    "betis": "real betis", "celta": "celta vigo", "espanol": "espanyol", "vallecano": "rayo vallecano",
    "inter": "internazionale", "inter milan": "internazionale", "milan": "milan",
    "m gladbach": "borussia monchengladbach", "monchengladbach": "borussia monchengladbach",
    "gladbach": "borussia monchengladbach", "ein frankfurt": "eintracht frankfurt",
    "koln": "koln", "cologne": "koln", "bayern munich": "bayern munchen", "bayern": "bayern munchen",
    "dortmund": "borussia dortmund", "leverkusen": "bayer leverkusen", "hertha": "hertha berlin",
    "paris sg": "paris saint germain", "psg": "paris saint germain", "paris": "paris saint germain",
    "st etienne": "saint etienne", "psv eindhoven": "psv", "sp lisbon": "sporting cp",
    "sporting": "sporting cp", "sporting lisbon": "sporting cp", "porto": "porto",
    "nac breda": "breda", "ajax amsterdam": "ajax",
}
_cache = {}


def norm(name):
    if name in _cache:
        return _cache[name]
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = " ".join(s.split())
    s = ABBR.get(s, s)
    toks = [t for t in s.split() if t not in STOP]
    s = " ".join(toks) or s
    s = ABBR.get(s, s)
    _cache[name] = s
    return s


def similarity(a, b):
    na, nb = norm(a), norm(b)
    if na == nb:
        return 1.0
    ta, tb = set(na.split()), set(nb.split())
    if ta and tb and (ta <= tb or tb <= ta):
        return 0.9
    jac = len(ta & tb) / max(1, len(ta | tb))
    seq = difflib.SequenceMatcher(None, na, nb).ratio()
    return max(seq, 0.5 * seq + 0.5 * jac)


def _map_names(rows, canon_names, canon_games):
    """Map every name in rows to a canonical name (or keep it)."""
    canon_norm = {}
    for n in canon_names:
        canon_norm.setdefault(norm(n), n)
    names = {r["home"] for r in rows} | {r["away"] for r in rows}
    m = {}
    for n in names:
        if n in canon_names:
            m[n] = n
        elif norm(n) in canon_norm:
            m[n] = canon_norm[norm(n)]
    # use fixtures: same day, one team known -> the other is its opponent
    idx = {}
    for g in canon_games:
        day = g["date"].date()
        for dd in (-1, 0, 1):
            idx[(day + timedelta(days=dd), "h", g["home"])] = g["away"]
            idx[(day + timedelta(days=dd), "a", g["away"])] = g["home"]
    for _ in range(3):
        for r in rows:
            day = r["date"].date()
            if r["home"] in m and r["away"] not in m:
                opp = idx.get((day, "h", m[r["home"]]))
                if opp and similarity(r["away"], opp) >= 0.35:
                    m[r["away"]] = opp
            if r["away"] in m and r["home"] not in m:
                opp = idx.get((day, "a", m[r["away"]]))
                if opp and similarity(r["home"], opp) >= 0.35:
                    m[r["home"]] = opp
    # finally by name similarity, best pairs first
    left = [n for n in names if n not in m]
    free = set(canon_names) - set(m.values())
    pairs = sorted(((similarity(n, c), n, c) for n in left for c in free), reverse=True)
    for sc, n, c in pairs:
        if sc < 0.6:
            break
        if n not in m and c in free:
            m[n] = c
            free.discard(c)
    for n in names:
        m.setdefault(n, n)
    return m


def _merge_group(group):
    group = sorted(group, key=lambda r: PRIORITY.get(r["src"], 9))
    out = {"srcs": sorted({r["src"] for r in group})}
    for k in ("comp", "home", "away", "season"):
        out[k] = next((r[k] for r in group if r.get(k)), None)
    # exact kick-off time: prefer live feeds over the UK files
    timed = sorted(group, key=lambda r: {"espn": 0, "fd": 1, "oldb": 2, "uk": 3}.get(r["src"], 9))
    out["date"] = timed[0]["date"]
    fin = [r for r in group if r.get("status") == "FT" and r.get("hg") is not None]
    if fin:
        out["status"] = "FT"
        out["hg"], out["ag"] = fin[0]["hg"], fin[0]["ag"]
    elif any(r.get("status") == "LIVE" for r in group):
        out["status"] = "LIVE"
    elif any(r.get("status") == "PST" for r in timed[:1]):
        out["status"] = "PST"
    else:
        out["status"] = "NS"
    for k in ("hthg", "htag", "hc", "ac", "hy", "ay"):
        v = next((r[k] for r in group if r.get(k) is not None), None)
        if v is not None:
            out[k] = v
    seq = next((r["seq"] for r in sorted(group, key=lambda r: r["src"] != "oldb") if r.get("seq")), None)
    if seq and out.get("hg") is not None and len(seq) == out["hg"] + out["ag"]:
        out["seq"] = seq
    odds, close = {}, {}
    for r in group:
        for k, v in (r.get("odds") or {}).items():
            odds.setdefault(k, v)
        for k, v in (r.get("close") or {}).items():
            close.setdefault(k, v)
    out["odds"], out["close"] = odds, close
    for k in ("espn_home_id", "espn_away_id"):
        v = next((r[k] for r in group if r.get(k)), None)
        if v:
            out[k] = v
    return out


def merge(rows):
    """Returns merged games (list of dicts) with team keys hk / ak that are
    shared across competitions (so cup games use league ratings)."""
    by_comp = {}
    for r in rows:
        if r.get("comp") in config.COMPS and r.get("home") and r.get("away"):
            by_comp.setdefault(r["comp"], []).append(r)
    merged = []
    for comp, rs in by_comp.items():
        best = min(PRIORITY.get(r["src"], 9) for r in rs)
        base = [r for r in rs if PRIORITY.get(r["src"], 9) == best]
        canon = {r["home"] for r in base} | {r["away"] for r in base}
        others = [r for r in rs if PRIORITY.get(r["src"], 9) != best]
        # map one source at a time so each can use the fixtures already mapped
        for src in sorted({r["src"] for r in others}, key=lambda s: PRIORITY.get(s, 9)):
            part = [r for r in others if r["src"] == src]
            m = _map_names(part, canon, base)
            for r in part:
                r["home"], r["away"] = m[r["home"]], m[r["away"]]
            canon |= set(m.values())
            base = base + part
        # group duplicates: same teams within 36 hours
        rs_sorted = sorted(rs, key=lambda r: r["date"])
        groups = []
        open_g = {}
        for r in rs_sorted:
            key = (r["home"], r["away"])
            g = open_g.get(key)
            if g and abs((r["date"] - g[-1]["date"]).total_seconds()) <= 36 * 3600:
                g.append(r)
            else:
                g = [r]
                groups.append(g)
                open_g[key] = g
        merged += [_merge_group(g) for g in groups]

    # ---- team keys shared across competitions
    league_region = {}
    espn_key = {}
    for g in merged:
        c = config.COMPS[g["comp"]]
        if c.get("cup"):
            continue
        reg = c["region"] + (" W" if c.get("women") else "")
        for side, idk in (("home", "espn_home_id"), ("away", "espn_away_id")):
            k = f'{reg}|{g[side]}'
            g["hk" if side == "home" else "ak"] = k
            league_region.setdefault(reg, set()).add(g[side])
            if g.get(idk):
                espn_key[g[idk]] = k
    for g in merged:
        c = config.COMPS[g["comp"]]
        if not c.get("cup"):
            continue
        reg = c["region"] + (" W" if c.get("women") else "")
        for side, idk, kk in (("home", "espn_home_id", "hk"), ("away", "espn_away_id", "ak")):
            if g.get(idk) in espn_key:
                g[kk] = espn_key[g[idk]]
                g[side] = g[kk].split("|", 1)[1]
                continue
            pool = league_region.get(reg)
            if pool:
                best = max(pool, key=lambda n: similarity(g[side], n))
                if similarity(g[side], best) >= 0.8:
                    g[kk] = f"{reg}|{best}"
                    g[side] = best
                    continue
            g[kk] = f"{reg}|{g[side]}"
    for g in merged:
        h = hashlib.md5(f'{g["comp"]}|{g["hk"]}|{g["ak"]}|{g["date"].date()}'.encode()).hexdigest()[:12]
        g["id"] = h
    merged.sort(key=lambda g: g["date"])
    return merged
