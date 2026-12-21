"""THE ARBITER'S BOOK ("Fluid"; owner, Dec 22: "a fluid edge that is able to morph in all markets ... the number of trades must not fall ... it has to fit in with the Arbiter").

The Arbiter judges in two ways. Its FAST judge gives odds of "+2% before the stop" and feeds Blitz, one trade at a time. This is its SLOW judge: once a day (00:00 UTC) it
gives EVERY one of the 24 most traded coins a verdict between short and long and holds them all as one book, so it is always in the market, on both sides at once.
  LONGS  (the Dial): lean = trend over 7, 14, 28, 56, 112 days (each move against the coin's normal move) + 0.5 x crowd (cheap funding); only above 0; calm coins heavier.
         They fill up in rising markets and empty by themselves in falling ones.
  PAIRS  x 2: long the coins that look best, short the ones that look worst, about equal money on both sides: equal mix of trend, crowd, real buying (7 days) and rising
         volume (5 against 60 days), smoothed with a 5-day half-life. It needs no market direction.
  SHORTS the calm-trend shorts (rm/calmtrend.py), 0.5x of the account each: the arm that pays in crashes.
Longs and pairs are one position per coin (opposite wishes cancel). A position is changed when it is off by more than 0.5% of the account: about 10 to 13 orders a day.

Evidence (docs_audit/studies/fluid_2026-12-22.md), after 0.25% a round trip and funding: Sharpe 1.88 in 2020-22 and 1.81 in 2023-26, every year 2020-2026 above 0; longs + pairs
alone 1.60 in 2017-20. The PAIRS arm passed a frozen test on 2017-22 with p x 8 = 0.034. The longs were kept after their frozen parent rule failed its "every market" line, and
the way the arms are joined was chosen after seeing them: a fair caution. The coming days are the only data nobody has seen.

PAPER ONLY: it opens nothing on Blitz, the demo or the real account. PATH: 30 processed days, a SAFETY look (not proof) -> Needs-you card -> Approve -> a separately reviewed build
with its own size: many small positions at low leverage, not a Blitz trade."""
import time, numpy as np, pandas as pd
from . import config as C, calmtrend as CT
H = 3600; DAY = 86400; VER = 3; LOOKS = (7, 14, 28, 56, 112); COST = C.FEE / 2; BAND = 0.005; NCOINS = 24; START = 500.0; KEEP_DAYS = 420; SHORT_SIZE = CT.RISK / CT.STOP; NEED_DAYS = 30
SLOW, PAIRS_X, WARM = 5.0, 2.0, 60
HISTORY = {"floor30": -11.0, "stats": [["2017-20", "longs + pairs only: no funding data then", 1.60, 25, [30, 7, 38, 78], "2017 to early 2020", 117, -31, 39], ["2020-22", "all three arms", 1.88, 31, [117, 181, 2], "2020, 2021, 2022", 92, 112, 30],
           ["2023-26", "all three arms; the rules were built while looking at these years", 1.81, 28, [315, 282, 23, 21], "2023 to 2026", 135, 95, 31]]}

def signals(cl, fund):
    """cl, fund = [coin, day]; column d uses days <= d-1 only (docs_audit/studies/dial_lib)"""
    lc = pd.DataFrame(np.log(cl).T).shift(1); r = lc.diff(); vol = r.ewm(halflife=20, min_periods=20).std().clip(lower=.01)
    tr = [((lc - lc.shift(L)) / (vol * L ** .5)).clip(-1.5, 1.5) / 1.5 for L in LOOKS]; T = sum(x.fillna(0) for x in tr) / sum(x.notna().astype(float) for x in tr).replace(0, np.nan)
    return T.values.T, vol.values.T, (pd.DataFrame(fund.T).shift(1).rolling(3, min_periods=2).mean() * 365).values.T

def _z(x, live):
    x = np.where(live, np.asarray(x, float), np.nan)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings(): warnings.simplefilter("ignore"); m, s = np.nanmean(x, 0), np.nanstd(x, 0)
    return np.clip(np.nan_to_num((x - m) / (s + 1e-12)), -2, 2) / 2

def universe(dv):
    """the NCOINS coins with the most dollar volume over the 30 days before each day (at least 20 of them known)"""
    r = pd.DataFrame(pd.DataFrame(np.where(dv > 0, dv, np.nan).T).shift(1).rolling(30, min_periods=20).mean().values.T).rank(ascending=False, method="first").values; return r <= NCOINS

def book(cl, fund, dv, buy, uni=None):
    """[coin, day] wanted weights (share of the account, + long / - short) and the two arms apart; column d uses days <= d-1 only"""
    T, vol, f = signals(cl, fund); live = (universe(dv) if uni is None else uni) & np.isfinite(T) & np.isfinite(vol); N = np.maximum(live.sum(0), 1); base = .40 / 365 ** .5 / np.where(live, vol, 1.) / N ** .5
    L = np.where(live, base * np.clip(.035 / np.where(live, vol, 1.), 0, 1.5) * np.maximum(np.nan_to_num(T) - .5 * _z(f, live), 0), 0.0)
    v, b = pd.DataFrame(dv.T).shift(1), pd.DataFrame(buy.T).shift(1); vol0 = v.where(v > 0)
    with np.errstate(all="ignore"): P = [_z(T, live), -_z(f, live), _z((2 * b.rolling(7).sum() / vol0.rolling(7).sum() - 1).values.T, live), _z((np.log(vol0.rolling(5).mean()) - np.log(vol0.rolling(60).mean())).values.T, live)]
    x = np.where(live, sum(P) / len(P), 0.0); x = x - np.where(live, x.sum(0) / N, 0); W = np.where(live, base * x, 0.0); W = np.where(live, W - W.sum(0) / N, 0.0)
    W = PAIRS_X * pd.DataFrame(W.T).ewm(halflife=SLOW).mean().values.T * live
    return L + W, L, W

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

def volumes(J, coins, d1):
    """each day's dollar volume and dollars bought by aggressive buyers, from the panel's midnight rows (a row at 00:00 of day d holds the 24 hours before it = day d-1)"""
    d0 = d1 - KEEP_DAYS; P = J.P; m = (P.t.values % DAY == 0) & (P.t.values > d0 * DAY) & (P.t.values <= d1 * DAY); Q = P.loc[m, ["coin", "t", "_qv24", "timb24"]]; ix = {c: i for i, c in enumerate(coins)}
    i = Q.coin.map(ix); ok = i.notna().values; i = i[ok].astype(int).values; k = (Q.t.values[ok] // DAY - 1 - d0).astype(int); dv = np.zeros((len(coins), KEEP_DAYS + 1)); buy = dv.copy(); q = np.nan_to_num(Q._qv24.values[ok].astype(float)); b = np.nan_to_num(Q.timb24.values[ok].astype(float))
    dv[i, k] = q; buy[i, k] = q * (1 + b) / 2; return dv, buy

def step(R, J, now_iso, log=print, coins=None, F=None, vols=None):
    S = R.setdefault("fluid", {})
    if S.get("ver") != VER: S.clear(); S["ver"] = VER                                                  # a new rule starts a new record (the two-arm first version lived for an hour or two on Dec 22)
    newest = int(np.max(J.t)); d1 = newest // DAY; coins = [c for c in (coins or C.COINS) if c not in C.DEAD]; F = CT.funding() if F is None else F; vols = vols or volumes
    if not S.get("born"): S.update(born=now_iso, bornT=newest, day=None, start=START, cash=START, hold={}, days=[], px={}, orders=[])
    a = int(S["bornT"]) // DAY + 1 if S["day"] is None else S["day"] + 1; a = max(a, d1 - 30)           # forward only: the first weights are set at the first midnight after its birth
    if a <= d1:
        op, cl, fu = _grid(J, coins, d1, F); dv, buy = vols(J, coins, d1); W, L, Pa = book(cl, fu, dv, buy); off = d1 - KEEP_DAYS; ix = {c: i for i, c in enumerate(coins)}
        for d in range(a, d1 + 1):
            q = d - off; late = d == d1 and newest % DAY < 6 * H                                        # a price can come late: wait for it up to 6 hours
            if not np.isfinite(op[:, q]).sum() >= max(1, .5 * len(coins)):                           # today: the first hour is not in yet, next run; an older day with no prices is stepped over (the next one covers it)
                if d == d1: break
                continue
            if late and not all(np.isfinite(op[ix[c], q]) for c in S["hold"] if c in ix): break
            seen = np.isfinite(cl[:, q - 1]) & np.isfinite(op[:, q]); had = np.isfinite(cl[:, q - 2])
            if late and seen.sum() < .8 * max(1, had.sum()): break
            if (dv[:, q - 1] > 0).sum() < .5 * max(1, (dv[:, q - 2] > 0).sum()):                         # yesterday's volume is missing: wait, or keep the book as it is for the day
                if late: break
                w_, hold_all = W[:, q], True
            else: w_, hold_all = W[:, q], False
            r = 0.0; keep = {}                                                                         # everything is worked out first and saved together: a failure half way changes nothing
            for c, w in S["hold"].items():                                                             # from the last rebalance to this open
                i = ix.get(c); p1 = op[i, q] if i is not None and np.isfinite(op[i, q]) else (cl[i, q - 1] if i is not None and np.isfinite(cl[i, q - 1]) else None)
                if p1 is None: p1 = S["px"][c]
                if hold_all or i is None or not seen[i]: keep[c] = (w, float(p1))                       # no fresh prices for this coin: hold it, do not close it blind
                r += w * (p1 / S["px"][c] - 1) - w * CT.paid(F, c, S["day"] * DAY, d * DAY - 1)
            new, px, od = {}, {}, []
            for c, i in ix.items():
                if c in keep or hold_all: continue
                h = S["hold"].get(c, 0.0); w = round(float(w_[i]), 5) if np.isfinite(op[i, q]) else 0.0; w = w if abs(w - h) > BAND or (w == 0 and h != 0) else h
                if w != h: od.append([d, c, round(h, 4), round(w, 4)])
                if w: new[c] = w; px[c] = float(op[i, q])
            for c, (w, p1) in keep.items(): new[c] = w; px[c] = p1
            tv = sum(abs(new.get(c, 0) - S["hold"].get(c, 0)) for c in set(new) | set(S["hold"])); cash = S["cash"] * (1 + r) * (1 - tv * COST)
            S.update(cash=cash, hold=new, px=px, day=d, traded=round(tv, 3), arms={"longs": round(float(L[:, q].sum()), 3), "pairs": round(float(np.abs(Pa[:, q]).sum()), 3)}, orders=(S["orders"] + od)[-300:])
            S["days"].append([d, round(cash, 3), round(sum(v for v in new.values() if v > 0), 3), round(-sum(v for v in new.values() if v < 0), 3), len(od)])
            log(f"arbiter's book: day {time.strftime('%Y-%m-%d', time.gmtime(d * DAY))}: {len(od)} orders, {S['days'][-1][2]:.2f}x long, {S['days'][-1][3]:.2f}x short")
    mark, u = {}, 0.0
    for c, w in S["hold"].items():
        try: mark[c] = float(J._bars(c)[4][-1]); u += w * (mark[c] / S["px"][c] - 1)
        except Exception: pass
    X = R.get("calmTrend") or {}; cs = [x for x in X.get("closed") or [] if x["side"] == "SHORT" and x["t"] >= S["bornT"]]; os_ = [p for p in X.get("open") or [] if p["side"] == "SHORT" and p["t"] >= S["bornT"]]
    S["shortUsd"] = round(START * SHORT_SIZE * sum(x["ret"] for x in cs), 2); S["shortOpenUsd"] = round(START * SHORT_SIZE * sum(p["sd"] * (p["mark"] / p["entry"] - 1) - C.FEE for p in os_), 2)
    S["bookUsd"] = round(S["cash"] * (1 + u) - START, 2); S["equity"] = round(START + S["bookUsd"] + S["shortUsd"] + S["shortOpenUsd"], 2); S["mark"] = mark; S["shorts"] = [p["coin"] for p in os_]; S["shortsClosed"] = len(cs); S["at"] = now_iso
    n = S["days"][-7:]; S["ordersADay"] = round(sum(x[4] for x in n) / len(n), 1) if n else None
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
