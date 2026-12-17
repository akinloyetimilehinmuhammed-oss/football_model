"""Goals, cards and corners models.

Goals: every team has an attack and a defence rating, every competition a goal
level and home advantage, and every league a strength (so cup and European games
between teams from different leagues are fair). Recent games count more. The
expected goals give a full score grid (with the usual small fix for 0-0, 1-0,
0-1, 1-1), and every goals market comes from that grid.
"""
import math
from datetime import timedelta

import numpy as np

from . import config


# ----------------------------------------------------------------- generic fitter

def _fit_rates(obs_y, obs_w, blocks, n_iter=60):
    """Penalised Poisson regression by block updates.

    blocks: list of (index_array, size, prior_precision, prior_centre). Each
    observation's log-rate is the sum over blocks of param[index]. Index -1
    means the block does not apply to that observation.
    """
    params = [np.full(size, centre, dtype=float) for (_, size, _, centre) in blocks]
    eta = np.zeros(len(obs_y))
    for (idx, _, _, _), p in zip(blocks, params):
        m = idx >= 0
        eta[m] += p[idx[m]]
    for _ in range(n_iter):
        for b, ((idx, size, tau, centre), p) in enumerate(zip(blocks, params)):
            m = idx >= 0
            lam = np.exp(eta[m])
            g = np.bincount(idx[m], obs_w[m] * (obs_y[m] - lam), minlength=size) - tau * (p - centre)
            h = np.bincount(idx[m], obs_w[m] * lam, minlength=size) + tau
            step = np.clip(g / h, -1.0, 1.0)
            p += step
            eta[m] += step[idx[m]]
    return params


def _weights(games, as_of):
    age = np.array([(as_of - g["date"]).total_seconds() / 86400 for g in games])
    return np.maximum(0.5 ** (age / config.HALF_LIFE_DAYS), 0.01)


# ----------------------------------------------------------------- the model

class FootballModel:
    def __init__(self, games, as_of):
        cut = as_of - timedelta(days=config.TRAIN_DAYS)
        train = [g for g in games if g["status"] == "FT" and g.get("hg") is not None
                 and cut <= g["date"] < as_of]
        self.as_of = as_of
        self.n_games = len(train)
        self.ok = self.n_games >= 50
        if not self.ok:
            return
        # each team's main league = the non-cup competition it played most
        cnt = {}
        for g in train:
            if not config.COMPS[g["comp"]].get("cup"):
                for k in (g["hk"], g["ak"]):
                    cnt.setdefault(k, {}).setdefault(g["comp"], 0)
                    cnt[k][g["comp"]] += 1
        games_n = {}
        for g in train:
            for k in (g["hk"], g["ak"]):
                games_n[k] = games_n.get(k, 0) + 1
        self.games_n = games_n
        self.team_league = {k: max(v, key=v.get) for k, v in cnt.items()}
        teams = sorted(games_n)
        self.tidx = {t: i for i, t in enumerate(teams)}
        comps = sorted({g["comp"] for g in train})
        self.cidx = {c: i for i, c in enumerate(comps)}
        leagues = sorted(set(self.team_league.values()))
        self.lidx = {l: i for i, l in enumerate(leagues)}
        w = _weights(train, as_of)
        self.w_train = w
        self.train = train

        # ---- goals
        hi = np.array([self.tidx[g["hk"]] for g in train])
        ai = np.array([self.tidx[g["ak"]] for g in train])
        ci = np.array([self.cidx[g["comp"]] for g in train])
        hl = np.array([self.lidx.get(self.team_league.get(g["hk"]), -1) for g in train])
        al = np.array([self.lidx.get(self.team_league.get(g["ak"]), -1) for g in train])
        y = np.concatenate([[g["hg"] for g in train], [g["ag"] for g in train]]).astype(float)
        ww = np.concatenate([w, w])
        mean_side = max(0.3, float(np.average(y, weights=ww)))
        base = math.log(mean_side)
        nT, nC, nL = len(teams), len(comps), len(leagues)
        neg = -np.ones(len(train), dtype=int)
        tau_t = config.TEAM_PRIOR * mean_side
        tau_l = config.LEAGUE_PRIOR * mean_side
        # cups: league strengths matter only there; leagues: absorbed by the comp level
        blocks = [
            (np.concatenate([ci, ci]), nC, 3.0 * mean_side, base),                  # comp level
            (np.concatenate([ci, neg]), nC, 3.0 * mean_side, 0.15),                 # home advantage
            (np.concatenate([hi, ai]), nT, tau_t, 0.0),                             # attack
            (np.concatenate([ai, hi]), nT, tau_t, 0.0),                             # defence (goals let in)
            (np.concatenate([hl, al]), nL, tau_l, 0.0),                             # league attack
            (np.concatenate([al, hl]), nL, tau_l, 0.0),                             # league defence
        ]
        self.mu, self.home, self.att, self.dfn, self.latt, self.ldfn = _fit_rates(y, ww, blocks)
        self.base = base
        cup_ci = [self.cidx[c] for c in comps if config.COMPS[c].get("cup")]
        self.cup_mu = float(np.mean(self.mu[cup_ci])) if cup_ci else base
        self.cup_home = float(np.mean(self.home[cup_ci])) if cup_ci else 0.15

        # ---- half-time share of goals per competition
        self.ht_share = {}
        for c in comps:
            gs = [(g, wi) for g, wi in zip(train, w) if g["comp"] == c and g.get("hthg") is not None]
            ht = sum(wi * (g["hthg"] + g["htag"]) for g, wi in gs)
            ft = sum(wi * (g["hg"] + g["ag"]) for g, wi in gs)
            self.ht_share[c] = (ht + 40 * 0.445) / (ft + 40)
        self.has_ht = {c: sum(1 for g in train if g["comp"] == c and g.get("hthg") is not None) >= 30
                       for c in comps}
        self.rho = self._fit_rho(train[-4000:])

        # ---- cards and corners
        self.cards = self._fit_counts(train, w, "hy", "ay")
        self.corners = self._fit_counts(train, w, "hc", "ac")

    # .............................................................. helpers
    def knows(self, key):
        return self.ok and self.games_n.get(key, 0) >= config.MIN_TEAM_GAMES

    def _lin(self, comp, hk, ak):
        c = self.cidx.get(comp)
        if c is not None:
            mu, home = self.mu[c], self.home[c]
        elif config.COMPS.get(comp, {}).get("cup"):
            mu, home = self.cup_mu, self.cup_home
        else:
            mu, home = self.base, 0.15
        def t(k, arr):
            i = self.tidx.get(k)
            return arr[i] if i is not None else 0.0
        def l(k, arr):
            i = self.lidx.get(self.team_league.get(k))
            return arr[i] if i is not None else 0.0
        lh = mu + home + t(hk, self.att) + t(ak, self.dfn) + l(hk, self.latt) + l(ak, self.ldfn)
        la = mu + t(ak, self.att) + t(hk, self.dfn) + l(ak, self.latt) + l(hk, self.ldfn)
        return lh, la

    def goals(self, comp, hk, ak):
        lh, la = self._lin(comp, hk, ak)
        return math.exp(lh), math.exp(la)

    def _fit_rho(self, games):
        if len(games) < 200:
            return -0.05
        lam = [self.goals(g["comp"], g["hk"], g["ak"]) for g in games]
        best = (0.0, -1e18)
        for rho in np.arange(-0.2, 0.101, 0.02):
            ll = 0.0
            for g, (lh, la) in zip(games, lam):
                ll += math.log(max(1e-9, _tau(g["hg"], g["ag"], lh, la, rho)))
            if ll > best[1]:
                best = (float(rho), ll)
        return best[0]

    def _fit_counts(self, train, w, hcol, acol):
        rows = [(g, wi) for g, wi in zip(train, w) if g.get(hcol) is not None and g.get(acol) is not None]
        if len(rows) < 100:
            return None
        gs = [r[0] for r in rows]
        ww1 = np.array([r[1] for r in rows])
        teams = sorted({g["hk"] for g in gs} | {g["ak"] for g in gs})
        ti = {t: i for i, t in enumerate(teams)}
        comps = sorted({g["comp"] for g in gs})
        cix = {c: i for i, c in enumerate(comps)}
        hi = np.array([ti[g["hk"]] for g in gs]); ai = np.array([ti[g["ak"]] for g in gs])
        ci = np.array([cix[g["comp"]] for g in gs]); neg = -np.ones(len(gs), dtype=int)
        y = np.concatenate([[g[hcol] for g in gs], [g[acol] for g in gs]]).astype(float)
        ww = np.concatenate([ww1, ww1])
        m = max(0.3, float(np.average(y, weights=ww)))
        tau = 8.0 * m
        mu, home, own, opp = _fit_rates(y, ww, [
            (np.concatenate([ci, ci]), len(comps), 3.0 * m, math.log(m)),
            (np.concatenate([ci, neg]), len(comps), 3.0 * m, 0.0),
            (np.concatenate([hi, ai]), len(teams), tau, 0.0),
            (np.concatenate([ai, hi]), len(teams), tau, 0.0),
        ])
        res = {"ti": ti, "cix": cix, "mu": mu, "home": home, "own": own, "opp": opp,
               "comps": {c for c in comps if sum(1 for g in gs if g["comp"] == c) >= 40}}
        # over-dispersion of the match total, per competition (negative binomial size r)
        res["r"] = {}
        for c in comps:
            tot, pred = [], []
            for g in gs:
                if g["comp"] == c:
                    a, b = self._count_rates(res, c, g["hk"], g["ak"])
                    tot.append(g[hcol] + g[acol]); pred.append(a + b)
            if len(tot) >= 40:
                t, p = np.array(tot, float), np.array(pred)
                excess = np.mean((t - p) ** 2 - p)
                mp2 = np.mean(p ** 2)
                res["r"][c] = float(np.clip(mp2 / excess, 4, 300)) if excess > 0 else 300.0
        return res

    @staticmethod
    def _count_rates(res, comp, hk, ak):
        c = res["cix"].get(comp)
        mu = res["mu"][c] if c is not None else float(np.mean(res["mu"]))
        home = res["home"][c] if c is not None else float(np.mean(res["home"]))
        def t(k, arr):
            i = res["ti"].get(k)
            return arr[i] if i is not None else 0.0
        h = math.exp(mu + home + t(hk, res["own"]) + t(ak, res["opp"]))
        a = math.exp(mu + t(ak, res["own"]) + t(hk, res["opp"]))
        return h, a

    def counts(self, which, comp, hk, ak):
        res = self.cards if which == "cards" else self.corners
        if not res or comp not in res["comps"]:
            return None
        h, a = self._count_rates(res, comp, hk, ak)
        return h, a, res["r"].get(comp, 300.0)


# ----------------------------------------------------------------- H2H

def h2h_games(games, hk, ak, before, n=config.H2H_MAX):
    out = [g for g in games if g["status"] == "FT" and g.get("hg") is not None and g["date"] < before
           and {g["hk"], g["ak"]} == {hk, ak}]
    return sorted(out, key=lambda g: g["date"], reverse=True)[:n]


def h2h_factor(model, meetings, hk):
    """Small adjustment: did this team score more/less than expected against this opponent?"""
    if not meetings:
        return 1.0, 1.0
    sh = ph = sa = pa = 0.0
    for g in meetings:
        lh, la = model.goals(g["comp"], g["hk"], g["ak"])
        if g["hk"] == hk:
            sh += g["hg"]; ph += lh; sa += g["ag"]; pa += la
        else:
            sh += g["ag"]; ph += la; sa += g["hg"]; pa += lh
    k = len(meetings) / (len(meetings) + config.H2H_SHRINK)
    return math.exp(k * math.log((sh + 1) / (ph + 1))), math.exp(k * math.log((sa + 1) / (pa + 1)))


# ----------------------------------------------------------------- probability helpers

def _pois(lam, n):
    p = np.zeros(n + 1)
    p[0] = math.exp(-lam)
    for k in range(1, n + 1):
        p[k] = p[k - 1] * lam / k
    p[-1] += max(0.0, 1 - p.sum())
    return p


def _tau(x, y, lh, la, rho):
    if x == 0 and y == 0:
        return 1 - lh * la * rho
    if x == 0 and y == 1:
        return 1 + lh * rho
    if x == 1 and y == 0:
        return 1 + la * rho
    if x == 1 and y == 1:
        return 1 - rho
    return 1.0


def score_grid(lh, la, rho=0.0, n=config.MAX_GOALS):
    m = np.outer(_pois(lh, n), _pois(la, n))
    if rho:
        for x in (0, 1):
            for y in (0, 1):
                m[x, y] *= _tau(x, y, lh, la, rho)
        m /= m.sum()
    return m


def _nb(mean, r, n):
    """Negative binomial pmf with mean and size r (r large = Poisson)."""
    if r >= 299:
        return _pois(mean, n)
    p = r / (r + mean)
    out = np.zeros(n + 1)
    out[0] = p ** r
    for k in range(1, n + 1):
        out[k] = out[k - 1] * (k - 1 + r) / k * (1 - p)
    out[-1] += max(0.0, 1 - out.sum())
    return out


def _runs_table(n=config.MAX_GOALS):
    """For final score (h, a): share of goal orders where (any team / home / away)
    scores 3+ in a row. With goals arriving at random, every order of the h home
    and a away goals is equally likely."""
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def count(h, a, last, run, cap_h, cap_a):
        # number of sequences using h home and a away goals left, given the current run
        if h == 0 and a == 0:
            return 1
        tot = 0
        if h > 0:
            r = run + 1 if last == "H" else 1
            if r < cap_h:
                tot += count(h - 1, a, "H", r, cap_h, cap_a)
        if a > 0:
            r = run + 1 if last == "A" else 1
            if r < cap_a:
                tot += count(h, a - 1, "A", r, cap_h, cap_a)
        return tot
    any_t = np.zeros((n + 1, n + 1)); home_t = np.zeros((n + 1, n + 1)); away_t = np.zeros((n + 1, n + 1))
    for h in range(n + 1):
        for a in range(n + 1):
            total = math.comb(h + a, h)
            big = 10 ** 6
            any_t[h, a] = 1 - count(h, a, "", 0, 3, 3) / total
            home_t[h, a] = 1 - count(h, a, "", 0, 3, big) / total
            away_t[h, a] = 1 - count(h, a, "", 0, big, 3) / total
    return any_t, home_t, away_t


RUNS = _runs_table()


def markets(lh, la, share, rho, cards=None, corners=None, has_ht=True):
    """All market probabilities for one game. Returns {key: probability}."""
    ft = score_grid(lh, la, rho)
    n = ft.shape[0]
    i = np.arange(n)
    tot = i[:, None] + i[None, :]
    p = {}
    p["1"] = float(np.tril(ft, -1).sum()); p["X"] = float(np.trace(ft)); p["2"] = float(np.triu(ft, 1).sum())
    for L in (1.5, 2.5, 3.5):
        p[f"o{L}"] = float(ft[tot > L].sum())
    p["gg"] = float(ft[1:, 1:].sum())
    ph, pa = ft.sum(axis=1), ft.sum(axis=0)
    for L in (0.5, 1.5):
        p[f"ho{L}"] = float(ph[i > L].sum())
        p[f"ao{L}"] = float(pa[i > L].sum())
    p["hwtn"] = float(ft[1:, 0].sum())
    p["awtn"] = float(ft[0, 1:].sum())
    p["run3"] = float((ft * RUNS[0]).sum())
    p["hrun3"] = float((ft * RUNS[1]).sum())
    p["arun3"] = float((ft * RUNS[2]).sum())
    if has_ht:
        ht = score_grid(lh * share, la * share, 0.0, 6)
        sh = score_grid(lh * (1 - share), la * (1 - share), 0.0, 8)
        for name, g in (("h1", ht), ("h2", sh)):
            k = np.arange(g.shape[0])
            t = k[:, None] + k[None, :]
            for L in (0.5, 1.5):
                p[f"{name}o{L}"] = float(g[t > L].sum())
    if cards:
        h, a, r = cards
        # each team's cards: negative binomial with the competition's spread
        ph_c, pa_c = _nb(h, r, 15), _nb(a, r, 15)
        p["bc1"] = float((1 - ph_c[0]) * (1 - pa_c[0]))
        p["bc2"] = float((1 - ph_c[:2].sum()) * (1 - pa_c[:2].sum()))
    if corners:
        h, a, r = corners
        pt = _nb(h + a, r, 30)
        k = np.arange(len(pt))
        for L in (6.5, 7.5, 8.5, 9.5, 10.5):
            p[f"co{L}"] = float(pt[k > L].sum())
    return p


def outcomes(g):
    """What actually happened, as 0/1 per market key (missing if unknown)."""
    if g.get("hg") is None:
        return {}
    hg, ag = g["hg"], g["ag"]
    t = hg + ag
    o = {"1": int(hg > ag), "X": int(hg == ag), "2": int(hg < ag), "gg": int(hg > 0 and ag > 0),
         "hwtn": int(hg > 0 and ag == 0), "awtn": int(ag > 0 and hg == 0)}
    for L in (1.5, 2.5, 3.5):
        o[f"o{L}"] = int(t > L)
    for L in (0.5, 1.5):
        o[f"ho{L}"] = int(hg > L); o[f"ao{L}"] = int(ag > L)
    if g.get("hthg") is not None:
        h1 = g["hthg"] + g["htag"]; h2 = t - h1
        for L in (0.5, 1.5):
            o[f"h1o{L}"] = int(h1 > L); o[f"h2o{L}"] = int(h2 > L)
    if g.get("seq") is not None or t <= 2:
        s = g.get("seq", "")
        o["run3"] = int("HHH" in s or "AAA" in s)
        o["hrun3"] = int("HHH" in s); o["arun3"] = int("AAA" in s)
    if g.get("hy") is not None:
        o["bc1"] = int(g["hy"] >= 1 and g["ay"] >= 1); o["bc2"] = int(g["hy"] >= 2 and g["ay"] >= 2)
    if g.get("hc") is not None:
        c = g["hc"] + g["ac"]
        for L in (6.5, 7.5, 8.5, 9.5, 10.5):
            o[f"co{L}"] = int(c > L)
    return o
