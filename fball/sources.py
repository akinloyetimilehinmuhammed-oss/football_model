"""Download and read the four free sources into one common row format.

Every row is a dict:
  src, comp, date (UTC datetime), home, away, status ("FT", "NS", "LIVE", "PST"),
  hg, ag (full-time goals), hthg, htag (half-time goals, may be missing),
  hy, ay (cards per team), hc, ac (corners per team), seq (goal order "HHA..."),
  odds {...}, close {...}, espn_home_id, espn_away_id
"""
import csv
import io
import json
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from . import config

UK_TZ = ZoneInfo("Europe/London")
_session = requests.Session()
_session.headers["User-Agent"] = config.USER_AGENT
_last_call = {}


class SourceError(Exception):
    pass


def _get(url, headers=None, params=None, pause=None, as_json=True):
    host = url.split("/")[2]
    wait = (pause if pause is not None else config.REQUEST_PAUSE) - (time.time() - _last_call.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        try:
            r = _session.get(url, headers=headers, params=params, timeout=40)
            _last_call[host] = time.time()
            if r.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            if r.status_code >= 400:
                raise SourceError(f"{r.status_code} for {url}")
            return r.json() if as_json else r.content
        except requests.RequestException as e:
            if attempt == 2:
                raise SourceError(str(e))
            time.sleep(3)
    raise SourceError(f"gave up on {url}")


def _path(name):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return config.DATA_DIR / name


def load_json(name, default=None):
    p = _path(name)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def save_json(name, obj):
    _path(name).write_text(json.dumps(obj, default=str), encoding="utf-8")


def _num(x):
    try:
        if x is None or str(x).strip() == "":
            return None
        return float(x)
    except ValueError:
        return None


def _int(x):
    v = _num(x)
    return None if v is None else int(round(v))


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def _parse_dt(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(timezone.utc)


# ================================================================= football-data.co.uk

def season_code(when):
    y = when.year if when.month >= 7 else when.year - 1
    return f"{y % 100:02d}{(y + 1) % 100:02d}", y


def _read_csv(content):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    rows = list(csv.DictReader(io.StringIO(text)))
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in rows
            if any((v or "").strip() for v in r.values())]


def _uk_dt(date_s, time_s):
    date_s = date_s.strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            d = datetime.strptime(date_s, fmt)
            break
        except ValueError:
            d = None
    if d is None:
        return None
    hh, mm = 15, 0
    if time_s and ":" in time_s:
        try:
            hh, mm = (int(x) for x in time_s.split(":")[:2])
        except ValueError:
            pass
    return d.replace(hour=hh, minute=mm, tzinfo=UK_TZ).astimezone(timezone.utc)


ODDS_COLS = {  # our name: list of possible column names (pre-closing, closing)
    "1": (["B365H"], ["B365CH"]), "X": (["B365D"], ["B365CD"]), "2": (["B365A"], ["B365CA"]),
    "o25": (["B365>2.5"], ["B365C>2.5"]), "u25": (["B365<2.5"], ["B365C<2.5"]),
    "avg1": (["AvgH", "BbAvH"], ["AvgCH"]), "avgX": (["AvgD", "BbAvD"], ["AvgCD"]),
    "avg2": (["AvgA", "BbAvA"], ["AvgCA"]),
    "avgo25": (["Avg>2.5", "BbAv>2.5"], ["AvgC>2.5"]), "avgu25": (["Avg<2.5", "BbAv<2.5"], ["AvgC<2.5"]),
    "max1": (["MaxH", "BbMxH"], ["MaxCH"]), "maxX": (["MaxD", "BbMxD"], ["MaxCD"]),
    "max2": (["MaxA", "BbMxA"], ["MaxCA"]),
    "maxo25": (["Max>2.5", "BbMx>2.5"], ["MaxC>2.5"]), "maxu25": (["Max<2.5", "BbMx<2.5"], ["MaxC<2.5"]),
}


def _odds(r):
    pre, close = {}, {}
    for k, (pc, cc) in ODDS_COLS.items():
        for c in pc:
            v = _num(r.get(c))
            if v and v > 1:
                pre[k] = v
                break
        for c in cc:
            v = _num(r.get(c))
            if v and v > 1:
                close[k] = v
                break
    return pre, close


def _uk_row(r, comp, home_col, away_col, hg_col, ag_col):
    dt = _uk_dt(r.get("Date", ""), r.get("Time", ""))
    if dt is None or not r.get(home_col) or not r.get(away_col):
        return None
    hg, ag = _int(r.get(hg_col)), _int(r.get(ag_col))
    pre, close = _odds(r)
    row = {"src": "uk", "comp": comp, "date": dt, "home": r[home_col], "away": r[away_col],
           "status": "FT" if hg is not None and ag is not None else "NS",
           "hg": hg, "ag": ag, "odds": pre, "close": close}
    for k, c in (("hthg", "HTHG"), ("htag", "HTAG"), ("hc", "HC"), ("ac", "AC"),
                 ("hyy", "HY"), ("ayy", "AY"), ("hr", "HR"), ("ar", "AR")):
        v = _int(r.get(c))
        if v is not None:
            row[k] = v
    if "hyy" in row and "ayy" in row:
        row["hy"] = row.pop("hyy") + row.get("hr", 0)
        row["ay"] = row.pop("ayy") + row.get("ar", 0)
    return row


def fetch_uk_main(code, comp, now, refresh=True):
    """Current and past seasons of a main-league file. Past seasons are kept forever."""
    rows = []
    cur, y = season_code(now)
    for back in range(config.UK_PAST_SEASONS + 1):
        yy = y - back
        sc = f"{yy % 100:02d}{(yy + 1) % 100:02d}"
        name = f"uk_{code}_{sc}.csv"
        p = _path(name)
        if back == 0 and refresh or not p.exists():
            try:
                p.write_bytes(_get(f"{config.UK_BASE}/mmz4281/{sc}/{code}.csv", as_json=False))
            except SourceError as e:
                if not p.exists():
                    print(f"  football-data.co.uk {code} {sc}: {e}")
                    continue
        for r in _read_csv(p.read_bytes()):
            row = _uk_row(r, comp, "HomeTeam", "AwayTeam", "FTHG", "FTAG")
            if row:
                row["season"] = str(yy)
                rows.append(row)
    return rows


def fetch_uk_extra(code, comp, now, refresh=True):
    p = _path(f"ukx_{code}.csv")
    if refresh or not p.exists():
        try:
            p.write_bytes(_get(f"{config.UK_BASE}/new/{code}.csv", as_json=False))
        except SourceError as e:
            print(f"  football-data.co.uk extra {code}: {e}")
            if not p.exists():
                return []
    out = []
    cutoff = now - timedelta(days=365 * (config.UK_PAST_SEASONS + 1))
    for r in _read_csv(p.read_bytes()):
        row = _uk_row(r, comp, "Home", "Away", "HG", "AG")
        if row and row["date"] >= cutoff:
            row["season"] = str(r.get("Season", "")).split("/")[-1]
            out.append(row)
    return out


def fetch_uk_fixtures(refresh=True):
    """Upcoming games with Bet365 and market odds (updated Tuesdays and Fridays)."""
    uk_by_div = {c["uk"]: k for k, c in config.COMPS.items() if c.get("uk")}
    ukx_by_country = {c["region"].lower(): k for k, c in config.COMPS.items() if c.get("ukx")}
    out = []
    for fname, main in (("fixtures.csv", True), ("new_league_fixtures.csv", False)):
        p = _path("uk_" + fname)
        if refresh or not p.exists():
            try:
                p.write_bytes(_get(f"{config.UK_BASE}/{fname}", as_json=False))
            except SourceError as e:
                print(f"  football-data.co.uk {fname}: {e}")
                if not p.exists():
                    continue
        for r in _read_csv(p.read_bytes()):
            if main:
                comp = uk_by_div.get(r.get("Div", ""))
                row = comp and _uk_row(r, comp, "HomeTeam", "AwayTeam", "FTHG", "FTAG")
            else:
                comp = ukx_by_country.get(r.get("Country", "").lower())
                row = comp and _uk_row(r, comp, "Home", "Away", "HG", "AG")
            if row:
                row["status"] = "NS"
                out.append(row)
    return out


# ================================================================= ESPN

def _espn_event(ev, comp):
    c = (ev.get("competitions") or [{}])[0]
    teams = {x.get("homeAway"): x for x in c.get("competitors", [])}
    h, a = teams.get("home"), teams.get("away")
    if not h or not a:
        return None
    st = (ev.get("status") or c.get("status") or {}).get("type", {})
    name = st.get("name", "")
    if st.get("completed"):
        status = "FT"
    elif "POSTPONED" in name or "CANCELED" in name or "ABANDONED" in name:
        status = "PST"
    elif st.get("state") == "in":
        status = "LIVE"
    else:
        status = "NS"
    row = {"src": "espn", "comp": comp, "date": _parse_dt(ev["date"]), "status": status,
           "home": (h.get("team") or {}).get("displayName", ""),
           "away": (a.get("team") or {}).get("displayName", ""),
           "espn_home_id": str((h.get("team") or {}).get("id", "")),
           "espn_away_id": str((a.get("team") or {}).get("id", "")),
           "espn_id": str(ev.get("id", "")), "odds": {}, "close": {}}
    if status == "FT":
        row["hg"], row["ag"] = _int(h.get("score")), _int(a.get("score"))
        hl, al = h.get("linescores") or [], a.get("linescores") or []
        if len(hl) >= 2 and len(al) >= 2:
            row["hthg"], row["htag"] = _int(hl[0].get("value")), _int(al[0].get("value"))
        det = c.get("details") or []
        if det:
            def minute(d):
                s = ((d.get("clock") or {}).get("displayValue") or "0").replace("'", "")
                parts = [p for p in s.split("+") if p.strip().isdigit()]
                return sum(int(p) for p in parts) + (0.01 * int(parts[1]) if len(parts) > 1 else 0)
            det = sorted(det, key=minute)
            seq, hy, ay = "", 0, 0
            hid = row["espn_home_id"]
            for d in det:
                tid = str((d.get("team") or {}).get("id", ""))
                if d.get("scoringPlay"):
                    seq += "H" if tid == hid else "A"
                if d.get("yellowCard") or d.get("redCard"):
                    if tid == hid:
                        hy += 1
                    else:
                        ay += 1
            if row["hg"] is not None and len(seq) == row["hg"] + row["ag"] \
                    and seq.count("H") == row["hg"]:
                row["seq"] = seq
            # only trust card counts when the feed lists cards at all
            if any(d.get("yellowCard") or d.get("redCard") for d in det):
                row["hy"], row["ay"] = hy, ay
    return row


def fetch_espn(slug, comp, start, end, chunk=None):
    """Returns (rows, ok, chunk_days_that_worked). ESPN sometimes refuses long date
    ranges (error 400), so this falls back to shorter ranges, then single days."""
    sizes = [x for x in (chunk, config.ESPN_CHUNK_DAYS, 7, 1) if x]
    sizes = sorted(set(sizes), key=sizes.index)
    for size in sizes:
        if size == 1:
            start = max(start, end - timedelta(days=config.ESPN_SINGLE_DAY_BACKFILL))
        out, d, failed = [], start, False
        while d <= end:
            e = min(end, d + timedelta(days=size - 1))
            params = {"dates": f"{d:%Y%m%d}" if size == 1 else f"{d:%Y%m%d}-{e:%Y%m%d}"}
            if size > 1:
                params["limit"] = 1000
            try:
                js = _get(f"{config.ESPN_BASE}/{slug}/scoreboard", params=params)
            except SourceError as err:
                if "400" in str(err) and not out:
                    failed = True       # try a shorter range
                    break
                print(f"  ESPN {slug}: {err}")
                return out, bool(out), size
            for ev in js.get("events", []):
                try:
                    row = _espn_event(ev, comp)
                except Exception:
                    row = None
                if row:
                    out.append(row)
            d = e + timedelta(days=1)
        if not failed:
            return out, True, size
    print(f"  ESPN {slug}: not available, skipped for a week")
    return [], False, None


# ================================================================= football-data.org

def fetch_fdorg(code, comp, now):
    if not config.FOOTBALL_DATA_KEY:
        return []
    _, y = season_code(now)
    if comp in ("BRA",):
        y = now.year
    try:
        js = _get(f"{config.FDORG_BASE}/competitions/{code}/matches",
                  headers={"X-Auth-Token": config.FOOTBALL_DATA_KEY},
                  params={"season": y}, pause=6.5)
    except SourceError as e:
        print(f"  football-data.org {code}: {e}")
        return []
    out = []
    for m in js.get("matches", []):
        st = m.get("status", "")
        status = {"FINISHED": "FT", "IN_PLAY": "LIVE", "PAUSED": "LIVE",
                  "POSTPONED": "PST", "CANCELLED": "PST", "SUSPENDED": "PST"}.get(st, "NS")
        sc = m.get("score") or {}
        row = {"src": "fd", "comp": comp, "date": _parse_dt(m["utcDate"]), "status": status,
               "home": (m.get("homeTeam") or {}).get("name") or "",
               "away": (m.get("awayTeam") or {}).get("name") or "", "odds": {}, "close": {}}
        if status == "FT":
            ft, ht = sc.get("fullTime") or {}, sc.get("halfTime") or {}
            row["hg"], row["ag"] = _int(ft.get("home")), _int(ft.get("away"))
            if ht.get("home") is not None:
                row["hthg"], row["htag"] = _int(ht.get("home")), _int(ht.get("away"))
        if row["home"] and row["away"]:
            out.append(row)
    return out


# ================================================================= OpenLigaDB

def fetch_oldb(shortcut, comp, now):
    _, y = season_code(now)
    out = []
    for yy in (y - 1, y):
        name = f"oldb_{shortcut}_{yy}.json"
        p = _path(name)
        if yy == y or not p.exists():
            try:
                js = _get(f"{config.OLDB_BASE}/getmatchdata/{shortcut}/{yy}")
                p.write_text(json.dumps(js), encoding="utf-8")
            except SourceError as e:
                print(f"  OpenLigaDB {shortcut} {yy}: {e}")
                if not p.exists():
                    continue
        for m in json.loads(p.read_text(encoding="utf-8")) or []:
            try:
                dt = _parse_dt(m.get("matchDateTimeUTC") or m.get("matchDateTime"))
            except Exception:
                continue
            row = {"src": "oldb", "comp": comp, "date": dt,
                   "home": (m.get("team1") or {}).get("teamName", ""),
                   "away": (m.get("team2") or {}).get("teamName", ""),
                   "status": "FT" if m.get("matchIsFinished") else "NS", "odds": {}, "close": {}}
            res = {r.get("resultTypeID"): r for r in m.get("matchResults") or []}
            if row["status"] == "FT" and 2 in res:
                row["hg"], row["ag"] = _int(res[2].get("pointsTeam1")), _int(res[2].get("pointsTeam2"))
                if 1 in res:
                    row["hthg"], row["htag"] = _int(res[1].get("pointsTeam1")), _int(res[1].get("pointsTeam2"))
                goals = sorted(m.get("goals") or [], key=lambda g: (g.get("matchMinute") or 0))
                seq, ph, pa = "", 0, 0
                for g in goals:
                    s1, s2 = g.get("scoreTeam1") or 0, g.get("scoreTeam2") or 0
                    if s1 > ph:
                        seq += "H"
                    elif s2 > pa:
                        seq += "A"
                    ph, pa = s1, s2
                if row["hg"] is not None and len(seq) == row["hg"] + row["ag"]:
                    row["seq"] = seq
            elif row["status"] == "FT":
                row["status"] = "NS"
            if row["home"] and row["away"]:
                out.append(row)
    return out


# ================================================================= everything

def fetch_all(now, comps=None, refresh=True):
    """Returns all rows from every source. ESPN is fetched incrementally."""
    comps = comps or list(config.COMPS)
    state = load_json("state.json", {}) or {}
    espn_cache = load_json("espn_rows.json", {}) or {}
    rows = []
    calls = 0
    for code in comps:
        c = config.COMPS[code]
        if c.get("uk"):
            rows += fetch_uk_main(c["uk"], code, now, refresh); calls += 1
        if c.get("ukx"):
            rows += fetch_uk_extra(c["ukx"], code, now, refresh); calls += 1
        if c.get("espn"):
            bad = state.get("espn_bad_" + code)
            if bad and datetime.fromisoformat(bad) > now - timedelta(days=7):
                got, ok = [], False
            else:
                last = state.get("espn_" + code)
                start = (datetime.fromisoformat(last) - timedelta(days=3)) if last else \
                    now - timedelta(days=config.ESPN_PAST_DAYS)
                got, ok, size = fetch_espn(c["espn"], code, start, now + timedelta(days=config.DAYS_AHEAD),
                                           state.get("espn_chunk_" + code))
                calls += 1
                if size:
                    state["espn_chunk_" + code] = size
                    state.pop("espn_bad_" + code, None)
                else:
                    state["espn_bad_" + code] = now.isoformat()
            cache = espn_cache.get(code, {})
            for r in got:
                cache[r["espn_id"]] = {**r, "date": _iso(r["date"])}
            # drop old ESPN rows
            cutoff = _iso(now - timedelta(days=config.ESPN_PAST_DAYS + 30))
            espn_cache[code] = {k: v for k, v in cache.items() if v["date"] >= cutoff}
            if ok:
                state["espn_" + code] = now.isoformat()
        if c.get("fd"):
            rows += fetch_fdorg(c["fd"], code, now); calls += 1
        if c.get("oldb"):
            rows += fetch_oldb(c["oldb"], code, now); calls += 1
    rows += fetch_uk_fixtures(refresh)
    for code, cache in espn_cache.items():
        if code in comps:
            for r in cache.values():
                rows.append({**r, "date": _parse_dt(r["date"])})
    save_json("espn_rows.json", espn_cache)
    state["last_run"] = now.isoformat()
    save_json("state.json", state)
    print(f"  downloaded from {calls} source feeds")
    return rows
