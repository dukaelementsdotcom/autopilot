"""FLUID (owner, Dec 22: "a fluid edge that is able to morph in all markets ... take longs when needed, take shorts when needed"): one paper account, two arms.

LONG ARM = the Dial's long half. Once a day (00:00 UTC) each of the 24 most traded coins gets a long weight between nothing and full:
  lean   = trend (7, 14, 28, 56, 112 days, each move measured against the coin's normal move) + 0.5 x crowd (coins cheap to be long, by funding, a little more); below 0 = none
  weight = lean x (40% yearly risk / the coin's own volatility) / sqrt(number of coins) x calm (calm coins heavier); changed only when off by more than 2% of the account
  So it fills up by itself in rising markets and empties by itself in falling ones: no switch, no odds, no stop.
SHORT ARM = the calm-trend shorts (rm/calmtrend.py), 0.5x of the account each: only a calm coin breaking down below Bitcoin's 50-day average while longs still pay.

Evidence (docs_audit/studies/fluid_2026-12-22.md): the long arm on 2017-2022, years its rule was not set on: Sharpe 1.43, better than holding, worst fall 18-24%; an independent
reimplementation got the same numbers; it survives every constant moved, a 6 h delay and triple costs. It earns in RISING markets and mostly steps aside in the others.
NOT a pre-registered pass: the full Dial (with trend shorts) was the frozen rule and failed its 'every market' line; keeping only its long half was decided after that run.

PAPER ONLY. It opens nothing on Blitz, the demo or the real account. PATH: 30 processed live days, a SAFETY check (not proof): the result is not worse than the worst twentieth of its history -> Needs-you
card -> Approve -> a separately reviewed build with its own size (it holds many small positions without high leverage; it is not a Blitz trade)."""
import time, numpy as np, pandas as pd
from . import config as C, calmtrend as CT
H = 3600; DAY = 86400; LOOKS = (7, 14, 28, 56, 112); COST = C.FEE / 2; BAND = 0.02; NCOINS = 24; START = 500.0; KEEP_DAYS = 420; SHORT_SIZE = CT.RISK / CT.STOP; NEED_DAYS = 30
HISTORY = {"floor30": -10.0,      # % : the worst twentieth of the study's 30-day results was -2 to -10; the live account must not be below it at day 30
           "eras": [["2017-20 (long arm only: no funding data then)", "later", 83, -10, 4], ["2020-22", "later", 64, 59, 12], ["2023-26", "explored", 118, 58, 24]]}      # a year in rising / flat / falling markets

def signals(cl, fund):
    """cl, fund = [coin, day]; column d uses days <= d-1 only (docs_audit/studies/dial_lib)"""
    lc = pd.DataFrame(np.log(cl).T).shift(1); r = lc.diff(); vol = r.ewm(halflife=20, min_periods=20).std().clip(lower=.01)
    tr = [((lc - lc.shift(L)) / (vol * L ** .5)).clip(-1.5, 1.5) / 1.5 for L in LOOKS]; T = sum(x.fillna(0) for x in tr) / sum(x.notna().astype(float) for x in tr).replace(0, np.nan)
    return T.values.T, vol.values.T, (pd.DataFrame(fund.T).shift(1).rolling(3, min_periods=2).mean() * 365).values.T

def weights(T, vol, f, uni):
    """one day's wanted long weights (share of the account) for every coin, and the raw lean"""
    live = uni & np.isfinite(T) & np.isfinite(vol); n = max(1, int(live.sum())); c = np.where(live & np.isfinite(f), f, np.nan); z = np.zeros(len(T))
    if np.isfinite(c).sum() >= 2: z = np.clip(np.nan_to_num(-(c - np.nanmean(c)) / (np.nanstd(c) + 1e-9)), -2, 2) / 2
    lean = np.where(live, T + .5 * z, 0.0); return np.where(live, .40 / 365 ** .5 / np.where(live, vol, 1.) / n ** .5 * np.clip(.035 / np.where(live, vol, 1.), 0, 1.5) * np.maximum(lean, 0), 0.0), lean

def _grid(J, coins, d1, F):
    """daily opens (00:00) and closes (23:00 bar) of the last KEEP_DAYS days up to day d1 (d1 itself: only its open), and each day's settled funding"""
    d0 = d1 - KEEP_DAYS; n = len(coins); op = np.full((n, KEEP_DAYS + 1), np.nan); cl = op.copy(); fu = np.full_like(op, np.nan)
    for i, c in enumerate(coins):
        try: T, O, Hh, Ll, Cc = J._bars(c)
        except Exception: continue
        k = (T // DAY).astype(int) - d0; ok = (k >= 0) & (k <= KEEP_DAYS); a = ok & (T % DAY == 0); op[i, k[a]] = O[a]; b = ok & (T % DAY == 23 * H); cl[i, k[b]] = Cc[b]
        if c in F:
            T_, r, _ = F[c]; kk = (T_ // DAY).astype(int) - d0; m = (kk >= 0) & (kk <= KEEP_DAYS)
            if m.any(): s = np.bincount(kk[m], r[m], KEEP_DAYS + 1); h = np.bincount(kk[m], minlength=KEEP_DAYS + 1) > 0; fu[i] = np.where(h, s, np.nan)
    return op, cl, fu

def universe(J, coins, d, n=NCOINS):
    """the n coins with the most futures dollar volume over the 30 days before day d"""
    P = J.P; m = (P.t.values % DAY == 0) & (P.t.values > (d - 30) * DAY) & (P.t.values <= d * DAY); v = P.loc[m, ["coin", "_qv24"]].groupby("coin")._qv24.mean().dropna(); top = set(v[v.index.isin(coins)].sort_values(ascending=False).index[:n]); return np.array([c in top for c in coins])

def step(R, J, now_iso, log=print, coins=None, F=None, uni=None):
    S = R.setdefault("fluid", {}); newest = int(np.max(J.t)); d1 = newest // DAY; coins = [c for c in (coins or C.COINS) if c not in C.DEAD]; F = CT.funding() if F is None else F; uni = uni or universe
    if not S.get("born"): S.update(born=now_iso, bornT=newest, day=None, start=START, cash=START, hold={}, days=[], px={})
    a = int(S["bornT"]) // DAY + 1 if S["day"] is None else S["day"] + 1; a = max(a, d1 - 30)           # forward only: the first weights are set at the first midnight after its birth
    if a <= d1:
        op, cl, fu = _grid(J, coins, d1, F); T, vol, f = signals(cl, fu); off = d1 - KEEP_DAYS; ix = {c: i for i, c in enumerate(coins)}
        for d in range(a, d1 + 1):
            q = d - off
            if not np.isfinite(op[:, q]).sum() >= max(1, .5 * len(coins)): break                     # the day's first hour is not in yet: next run
            if S["hold"] and not all(np.isfinite(op[ix[c], q]) for c in S["hold"] if c in ix) and d == d1 and newest % DAY < 6 * H: break      # a held coin's first hour is late: wait up to 6 hours for it
            seen = np.isfinite(cl[:, q - 1]) & np.isfinite(op[:, q]); had = np.isfinite(cl[:, q - 2])
            if seen.sum() < .8 * max(1, had.sum()) and d == d1 and newest % DAY < 6 * H: break         # yesterday's last hour is not in for most coins: wait
            u_ = uni(J, coins, d); r = 0.0; keep = {}                                                  # everything is worked out first and saved together: a failure half way changes nothing
            for c, w in S["hold"].items():                                                             # from the last rebalance to this open
                i = ix.get(c); p1 = op[i, q] if i is not None and np.isfinite(op[i, q]) else (cl[i, q - 1] if i is not None and np.isfinite(cl[i, q - 1]) else None)
                if p1 is None: p1 = S["px"][c]
                if i is None or not seen[i]: keep[c] = (w, float(p1))                                   # no fresh prices for this coin: hold it, do not sell it blind
                r += w * (p1 / S["px"][c] - 1) - w * CT.paid(F, c, S["day"] * DAY, d * DAY - 1)
            W, lean = weights(T[:, q], vol[:, q], f[:, q], u_); new, px = {}, {}
            for c, i in ix.items():
                if c in keep: continue
                h = S["hold"].get(c, 0.0); w = float(W[i]) if np.isfinite(op[i, q]) else 0.0; w = w if abs(w - h) > BAND or w == 0 else h
                if w > 0: new[c] = round(w, 5); px[c] = float(op[i, q])
            for c, (w, p1) in keep.items(): new[c] = w; px[c] = p1
            tv = sum(abs(new.get(c, 0) - S["hold"].get(c, 0)) for c in set(new) | set(S["hold"])); cash = S["cash"] * (1 + r) * (1 - tv * COST)
            S.update(cash=cash, hold=new, px=px, day=d, traded=round(tv, 3), lean={c: round(float(lean[i]), 2) for c, i in ix.items() if lean[i]}); S["days"].append([d, round(cash, 3), round(sum(new.values()), 3)])
            if tv: log(f"fluid: day {time.strftime('%Y-%m-%d', time.gmtime(d * DAY))}: {len(new)} longs, {sum(new.values()):.2f}x of the account")
    mark, u = {}, 0.0
    for c, w in S["hold"].items():
        try: mark[c] = float(J._bars(c)[4][-1]); u += w * (mark[c] / S["px"][c] - 1)
        except Exception: pass
    X = R.get("calmTrend") or {}; cs = [x for x in X.get("closed") or [] if x["side"] == "SHORT" and x["t"] >= S["bornT"]]; os_ = [p for p in X.get("open") or [] if p["side"] == "SHORT" and p["t"] >= S["bornT"]]
    S["shortUsd"] = round(START * SHORT_SIZE * sum(x["ret"] for x in cs), 2); S["shortOpenUsd"] = round(START * SHORT_SIZE * sum(p["sd"] * (p["mark"] / p["entry"] - 1) - C.FEE for p in os_), 2)
    S["longUsd"] = round(S["cash"] * (1 + u) - START, 2); S["equity"] = round(START + S["longUsd"] + S["shortUsd"] + S["shortOpenUsd"], 2); S["mark"] = mark; S["shorts"] = [p["coin"] for p in os_]; S["shortsClosed"] = len(cs)
    S["longX"] = round(sum(S["hold"].values()), 3); S["shortX"] = round(SHORT_SIZE * len(os_), 3); S["at"] = now_iso
    if not S.get("curve") or S["curve"][-1][0] != d1: S.setdefault("curve", []).append([d1, S["equity"]])
    else: S["curve"][-1][1] = S["equity"]
    live = len(S["days"]); ret = round((S["equity"] / START - 1) * 100, 2); ch = R.setdefault("fluidPending", {})            # only days it really read prices and set weights count
    if live >= NEED_DAYS and S.get("day30") is None: S["day30"] = ret                                                        # one look
    S["exam"] = {"days": live, "ret": ret, "floor": HISTORY["floor30"], "pass": bool(S.get("day30") is not None and S["day30"] >= HISTORY["floor30"])}
    from .challengers import _owner_decisions
    ok, no = _owner_decisions(); yes, nay = ok.get("fluid:account", ""), no.get("fluid:account", "")
    if S["exam"]["pass"] and not (nay and nay >= yes and time.time() - CT._epoch(nay) < 14 * DAY):
        p = ch.setdefault("account", {"since": now_iso}); p.update(ret=S["day30"], days=NEED_DAYS)
        if yes and yes > nay: p["approved"] = yes
        else: p.pop("approved", None)
    else: ch.pop("account", None)
    return S
