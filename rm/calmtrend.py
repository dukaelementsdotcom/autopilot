"""CALM TREND (owner, Dec 22: "a creative long edge ... and sharpen the shorting edge"): a contestant of the Arbiter lane with its OWN trigger, exit and record.

Why it exists: the Arbiter's odds ask "+2% before a stop of up to 4%?". Long candidates almost never clear that bar (1 of the last 2,000), so the long side could
never earn its way back. And at 20x a stop cannot be wider than ~4%, which in a wild coin is inside one day's noise. So: trade only coins CALM enough for a 4%
stop to be outside the noise, and let the trend run.
  calm  = the coin's hourly moves of the last 7 days, scaled to a day, at most 2.5%
  LONG  = first close above its 7-day high while Bitcoin is above its 50-day average
  SHORT = first close below its 7-day low while Bitcoin is below its 50-day average and longs still pay (last settled funding >= +0.009% per 8 hours)
  exit  = stop 4%, trailed 8% behind the best price (raised after each hour closes), 30 days at most; one trade per coin at a time
Evidence (docs_audit/studies/calm_trend_2026-12-22.md), on data it was not chosen on: SHORT +3.4% a trade in 52 trades, +2.6% without its best month;
LONG +2.0% in 111 trades, but most of that profit came from ONE month (July 2020; without it the futures part earns +0.4%). Neither is proven after correcting
for every test tried. So it only races on paper, and the live exam decides.

RECORD: no money. Every completed hour is replayed exactly like the study: signal from the bars before hour d, entry at the open of d. Flat size: 2% of the paper
account at the 4% stop, at most 5 open (the study: Blitz's 30% x 20 on this rule fell 99% at its worst, so it must never simply be handed to Blitz).
PATH INTO THE ARBITER: >= 40 closed live trades of a side in >= 8 separate weeks, mean > 0 and a week-block p <= 0.02, looked at only every 40 trades -> Needs-you card -> the owner's Approve ->
built in a separately reviewed change. Nothing here can open a paper Blitz trade, a demo trade or a real trade."""
import os, time, numpy as np
from . import config as C

H = 3600; DAY = 86400
CALM, STOP, TRAIL, HOLD, LOOK = 0.025, 0.04, 0.08, 720, 168
CROWD = 0.9e-4; RISK = 0.02; MAX_OPEN = 5; START = 500.0; MAX_CATCHUP = 72
NEED_N, NEED_WEEKS, NEED_P = 40, 8, 0.02      # judged only at 40, 80, 120 ... closed trades (looking every hour would let luck through): see exam()
HISTORY = {"long": {"n": 111, "mean": 1.97, "p": 0.26, "eras": "2017-20 +1.8% (24 trades), 2020-22 +1.9% (59), other coins 2023-26 +2.3% (28). Weak spot: most of the profit came from one month, July 2020"},
           "short": {"n": 52, "mean": 3.41, "p": 0.08, "eras": "2020-22 +3.4% (34 trades), other coins 2023-26 +3.5% (18). Without its best month still +2.6%; its last period lost"}}

FOUR_H = frozenset("TIA IMX ORDI WIF JUP ONDO KAS ENA TON TAO HYPE".split())      # settle every 4 hours (rows recorded before Dec 22 do not carry the settlement hour)

def funding():
    """{coin: (settlement hours, rates paid, the same rates per 8 hours)}: the settled rate = the last value recorded in the hour before the settlement"""
    import pandas as pd
    p = f"{C.STATE_DIR}/collect/rec_funding.parquet"
    if not os.path.exists(p): return {}
    d = pd.read_parquet(p); d = d[d.fr.notna()].sort_values(["coin", "t"]); out = {}
    if "next" not in d: d["next"] = np.nan
    for c, g in d.groupby("coin"):
        per = np.where(c in FOUR_H, 4, 8); nx = np.round(g.next.values.astype(float) / H) * H; end = g.t.values + H
        at = np.where(np.isfinite(nx), nx == end, (end // H) % per == 0); T = end[at].astype("int64"); r = g.fr.values[at].astype(float)
        if not len(T): continue
        gap = np.diff(T, prepend=T[0] - per * H) / H; gap = np.where(gap <= 8, np.clip(gap, 1, 8), per)              # hours this payment covers; a hole in the recording = the usual interval
        gap = np.minimum(gap, pd.Series(gap).rolling(9, min_periods=1).median().values)                                # a missed 4-hour settlement is not an 8-hour one
        out[c] = (T, r, r * 8 / gap)
    return out

def settled(F, coin, t):
    """the last funding settled at an hour strictly before decision hour t, per 8 hours, at most 9 hours old; None = unknown"""
    if coin not in F: return None
    T, _, r8 = F[coin]; k = int(np.searchsorted(T, t)) - 1
    return float(r8[k]) if k >= 0 and t - T[k] <= 9 * H else None

def paid(F, coin, t0, t1):
    """funding rates settled from hour t0 to hour t1 (both included)"""
    if coin not in F: return 0.0
    T, r, _ = F[coin]; return float(r[(T >= t0) & (T <= t1)].sum())

def _epoch(at):
    import calendar
    try: return calendar.timegm(time.strptime(str(at)[:16], "%Y-%m-%d %H:%M"))
    except Exception: return 0

def btc_up(bars, t):
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t)); w = Cc[max(0, j - 1200):j]
    return None if len(w) < 960 or T[j - 1] != t - H else bool(w[-1] > w.mean())

def signal(bars, t, up, fund):
    """+1 long / -1 short / 0 at decision hour t, from the bars before t only; also the calmness"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if up is None or j < LOOK + 3 or T[j - 1] != t - H or T[j - LOOK - 3] != t - (LOOK + 3) * H: return 0, None      # a gap in the hours: no opinion
    dv = float(np.std(np.diff(np.log(Cc[j - LOOK - 1:j])), ddof=1) * np.sqrt(24)); c1, c2 = float(Cc[j - 1]), float(Cc[j - 2])
    if not (0 < dv <= CALM): return 0, dv
    if up and c1 > Hh[j - 1 - LOOK:j - 1].max() and not c2 > Hh[j - 2 - LOOK:j - 2].max(): return 1, dv
    if not up and fund is not None and fund >= CROWD and c1 < Ll[j - 1 - LOOK:j - 1].min() and not c2 < Ll[j - 2 - LOOK:j - 2].min(): return -1, dv
    return 0, dv

def advance(p, bars, upto):
    """replay the completed hours of an open trade; returns (exit price, exit hour, why) or None. In one hour the stop counts first."""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, p["next"])); e, sd = p["entry"], p["sd"]
    while j < len(T) and T[j] <= upto:
        t = int(T[j]); worst = Ll[j] if sd > 0 else Hh[j]
        if sd * (worst - p["stop"]) <= 0:
            return float(min(p["stop"], O[j]) if sd > 0 else max(p["stop"], O[j])), t, "stop" if sd * (p["stop"] - e) < 0 else "trailing stop, in profit"
        fav = Hh[j] if sd > 0 else Ll[j]; p["best"] = float(max(p["best"], fav) if sd > 0 else min(p["best"], fav))
        s = p["best"] - sd * TRAIL * e; p["stop"] = float(max(p["stop"], s) if sd > 0 else min(p["stop"], s)); p["next"] = t + H; p["mark"] = float(Cc[j])
        if t + H - p["t"] >= HOLD * H: return float(Cc[j]), t, "30 days"
        j += 1
    return None

def exam(rets, ts, B=4000):
    """live exam of one side, trades in the order they closed. The verdict looks only at the first 40, 80, 120 ... trades: whole weeks resampled, p of 'mean <= 0'"""
    n = len(rets); out = {"n": n, "mean": round(float(np.mean(rets)) * 100, 2) if n else None, "won": int(np.sum(np.asarray(rets) > 0)) if n else 0, "weeks": len({int(t // (7 * DAY)) for t in ts}), "p": None, "pass": False, "judgedAt": n // NEED_N * NEED_N}
    k = out["judgedAt"]
    if k:
        r = np.asarray(rets[:k], float); u, inv = np.unique(np.asarray(ts[:k], float) // (7 * DAY), return_inverse=True); s = np.bincount(inv, r); c = np.bincount(inv).astype(float)
        ix = np.random.default_rng(7).integers(0, len(u), (B, len(u))); out["p"] = round(float((1 + (s[ix].sum(1) / c[ix].sum(1) <= 0).sum()) / (B + 1)), 4); out["pass"] = bool(len(u) >= NEED_WEEKS and r.mean() > 0 and out["p"] <= NEED_P)
    return out

def step(R, J, now_iso, log=print, coins=None, F=None):
    """hourly: replay every new completed hour (at most 3 days after an outage), then the exam"""
    S = R.setdefault("calmTrend", {}); newest = int(np.max(J.t)); coins = [c for c in (coins or C.COINS) if c not in C.DEAD]; F = funding() if F is None else F
    if not S.get("born"): S.update(born=now_iso, last=newest - H, start=START, cash=START, open=[], closed=[])       # forward only: the first decision hour is the newest completed one
    t0 = max(int(S["last"]) + H, newest - MAX_CATCHUP * H)
    if t0 > int(S["last"]) + H: S["skippedHours"] = int(S.get("skippedHours", 0)) + (t0 - int(S["last"]) - H) // H
    B = {}; bad = []
    for c in dict.fromkeys(["BTC", *coins, *[p["coin"] for p in S["open"]]]):
        try: B[c] = J._bars(c)
        except Exception as e: bad.append(f"{c}: {str(e)[:40]}")
    if "BTC" not in B: raise RuntimeError("no Bitcoin bars")
    def close(p, px, t, why):
        r = p["sd"] * (px / p["entry"] - 1) - C.FEE - p["sd"] * paid(F, p["coin"], p["t"], t); usd = p["size"] * r; S["cash"] += usd
        S["closed"].append({k: p[k] for k in ("coin", "side", "t", "entry", "size", "calm")} | {"exit": px, "exitT": t, "how": why, "ret": round(r, 5), "usd": round(usd, 2)}); S["open"].remove(p)
    for t in range(t0, newest + 1, H):
        up = btc_up(B["BTC"], t); S["btcUp"] = up
        for p in list(S["open"]):
            x = advance(p, B[p["coin"]], t - H) if p["coin"] in B else None          # hours before t first, so a slot freed by them is free now
            if x: close(p, *x)
        cand = []
        for c in coins:
            if c not in B or any(p["coin"] == c for p in S["open"]) or any(x["coin"] == c and x["exitT"] >= t for x in S["closed"][-20:]): continue
            sd, dv = signal(B[c], t, up, settled(F, c, t))
            if sd: cand.append((dv, c, sd))
        for dv, c, sd in sorted(cand):                                               # the calmest first when there are more signals than free places
            if len(S["open"]) >= MAX_OPEN: S["missed"] = int(S.get("missed", 0)) + 1; continue
            T, O = B[c][0], B[c][1]; j = int(np.searchsorted(T, t))
            if j >= len(T) or T[j] != t: continue
            e = float(O[j]); S["open"].append({"coin": c, "sd": sd, "side": "LONG" if sd > 0 else "SHORT", "t": t, "next": t, "entry": e, "best": e, "mark": e, "stop": e * (1 - sd * STOP), "size": round(S["cash"] * RISK / STOP, 2), "calm": round(dv, 4)})
            log(f"calm trend: {S['open'][-1]['side']} {c} at {e:.6g} (daily move {dv:.1%})")
    for p in list(S["open"]):
        x = advance(p, B[p["coin"]], newest) if p["coin"] in B else None
        if x: close(p, *x)
    S["last"] = newest; S["at"] = now_iso; S["bad"] = bad[:5]
    now = []
    for c in coins:
        if c in B:
            _, dv = signal(B[c], newest, S.get("btcUp"), None)
            if dv is not None: now.append((round(dv, 4), c))
    S["calmNow"] = [c for dv, c in sorted(now) if dv <= CALM]; S["scanned"] = len(now)
    S["unreal"] = round(sum(p["size"] * (p["sd"] * (p["mark"] / p["entry"] - 1) - C.FEE) for p in S["open"]), 2); S["equity"] = round(S["cash"] + S["unreal"], 2)
    S["exam"] = {s: exam([x["ret"] for x in S["closed"] if x["side"] == s.upper()], [x["t"] for x in S["closed"] if x["side"] == s.upper()]) for s in ("long", "short")}
    pend = R.setdefault("calmPending", {})
    from .challengers import _owner_decisions
    ok, no = _owner_decisions()
    for s, e in S["exam"].items():
        k = f"calm:{s}"; yes, nay = ok.get(k, ""), no.get(k, ""); mark = pend.get(s) or {}; dec = S.setdefault("declined", {})
        if nay and nay >= yes: mark.pop("approved", None)                                       # a later Decline withdraws an Approve
        if s in dec and time.time() - _epoch(dec[s]) > 14 * DAY and not mark.get("approved"): dec.pop(s)
        if yes and yes > nay and (mark or e["pass"] or dec.get(s)):          # an Approve newer than any Decline stands, also when it was pressed after the card left the page
            pend[s] = {**mark, "since": mark.get("since") or yes, "approved": yes}
        elif nay and time.time() - _epoch(nay) < 14 * DAY: pend.pop(s, None); dec[s] = nay; continue          # like every card: a Decline hides it for 14 days
        elif e["pass"]: pend.setdefault(s, {"since": now_iso})
        else: pend.pop(s, None); continue                                                     # no longer passing and not approved: the card leaves
        pend[s].update({q: e[q] for q in ("n", "weeks", "mean", "p")})
    # never trimmed (about 100 small rows a year): the exam looks at the FIRST 40, 80, 120 ... trades, so dropping old ones would move its looks
    return S
