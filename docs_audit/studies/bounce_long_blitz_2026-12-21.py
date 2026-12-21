"""BOUNCE LONGS WITH BLITZ'S OWN EXITS (Dec 21 2026, JOB 1c). Archive test only, nothing live.
Reuses the Dec 20 study's data and definitions (events_bounce_2026-12-20.py): Binance USD-M 5-minute bars Dec 2024 - Nov 2026, 24 liquid coins,
coin-own down day = UTC day close <= -4% vs open with range >= 6%; market state at the next day's open = BTC 7-day trend up/down x BTC 24 h
volatility vs its 30-day median (> 1.3x = wild). Costs 0.25% a round trip.

PRE-REGISTERED (written before any result). Trade = LONG the next UTC day, entry 15 min after the hour, Blitz's exits: +1.125% target,
the Arbiter stop (1.25 x normal daily move, 1.5%-4%), session time limit (+1 h, as Blitz from the decision hour). One trade per coin-day.
Entry hours tested: H0 (00:15 UTC, first hour) and FIRST-RECLAIM (first hour of the next day whose open is back above the down day's close).
Older half = before 2025-12-01 (pick), newer half = from 2025-12-01 (judge, once).
 Pick on the older half: the best of {entry H0, entry first-reclaim} x {all states, each single state with >= 15 older coin-days}, by profit per bounce date.
 PASS (newer half) = >= 15 coin-days AND mean per trade > 0 after costs AND day-block bootstrap 5% low bound > 0 AND profit per bounce date > 0.
usage: python3 -I bounce_long_blitz_2026-12-21.py <dir with the 5m monthly zips>"""
import sys, os, io, zipfile, numpy as np, pandas as pd
DL = sys.argv[1]
COINS = "BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP SUI APT INJ".split()
FEE = 0.0025; H = 3600; SPLIT = pd.Timestamp("2025-12-01").timestamp(); TGT = 0.01125
rng = np.random.default_rng(7)
def zcsv(f):
    z = zipfile.ZipFile(f); s = z.read(z.namelist()[0]).decode()
    if not s[:1].isdigit(): s = s.split("\n", 1)[1]
    return pd.read_csv(io.StringIO(s), header=None)
def load(c):
    fs = sorted(x for x in os.listdir(DL) if x.startswith(f"{c}USDT-5m-"))
    d = pd.concat([zcsv(os.path.join(DL, f)) for f in fs]); d = d.iloc[:, [0, 1, 2, 3, 4, 5]]; d.columns = ["t", "o", "h", "l", "c", "v"]
    d["t"] = d.t // 1000; return d.drop_duplicates("t").sort_values("t").reset_index(drop=True)
K5 = {c: load(c) for c in COINS}
def hourly(d):
    g = d.assign(hh=d.t // H * H).groupby("hh"); return pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last()})
HR = {c: hourly(K5[c]) for c in COINS}
for c in COINS:
    h = HR[c]; lr = np.log(h.c).diff(); v24 = lr.rolling(24, min_periods=20).std()
    h["v24"] = v24.shift(1); h["vm"] = v24.rolling(720, min_periods=200).median().shift(1); h["dv"] = h.v24 * np.sqrt(24)
def stop_of(dv): return float(np.clip(1.25 * dv, 0.015, 0.04))
def session_cap(t):
    hr = (t // H) % 24; nxt = next(b for b in (7, 13, 21, 24) if b > hr); return int(min(12, max(4, nxt - hr)))
def sim(c, te, stp, tend):
    d = K5[c]; T = d.t.values; i = T.searchsorted(te); j = T.searchsorted(tend)
    if i >= len(T) or j <= i: return np.nan, 0
    e = d.o.values[i]; hi, lo = d.h.values[i:j], d.l.values[i:j]; tp, sl = e * (1 + TGT), e * (1 - stp)
    hs, ht = lo <= sl, hi >= tp; ks = np.argmax(hs) if hs.any() else 10**9; kt = np.argmax(ht) if ht.any() else 10**9
    if ks <= kt and ks < 10**9: return -stp - FEE, -1
    if kt < 10**9: return TGT - FEE, 1
    px = d.o.values[j] if j < len(T) else d.c.values[j - 1]; return px / e - 1 - FEE, 0
btc = HR["BTC"]
def state_at(t):
    i = btc.index.searchsorted(t); cl = btc.c.values
    return ("up" if cl[i - 1] > cl[i - 169] else "down") + "-" + ("wild" if btc.v24.values[i] > 1.3 * btc.vm.values[i] else "calm")
rows = []
for c in COINS:
    h = HR[c]; g = h.groupby(h.index // 86400 * 86400)
    D = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last()}); idx = D.index.values
    for k in range(30, len(idx) - 1):
        r = D.iloc[k]
        if not (r.c / r.o - 1 <= -0.04 and (r.h - r.l) / r.o >= 0.06): continue
        nd = int(idx[k]) + 86400; i0 = h.index.searchsorted(nd)
        if i0 >= len(h) - 25: continue
        dv = h.dv.values[i0]
        if not np.isfinite(dv): continue
        stp = stop_of(dv); st = state_at(nd)
        for mode in ("H0", "reclaim"):
            t = None
            for hh in range(24):
                tt = nd + hh * H; ii = h.index.searchsorted(tt)
                if mode == "H0" or h.o.values[ii] > r.c: t = tt; break
            if t is None: continue
            ret, code = sim(c, t + 15 * 60, stp, t + (session_cap(t) + 1) * H)
            rows.append(dict(coin=c, D=int(idx[k]), t=t, mode=mode, state=st, ret=ret, win=code == 1, code=code, stp=stp))
B = pd.DataFrame(rows).dropna(subset=["ret"])
out = []
def say(*a): s = " ".join(str(x) for x in a); print(s); out.append(s)
def boot_lo(v, n=3000):
    v = np.asarray(v, float); return float(np.percentile([rng.choice(v, len(v)).mean() for _ in range(n)], 5)) if len(v) >= 3 else np.nan
say(f"bounce coin-days {B[B['mode']=='H0'].shape[0]} on {B.D.nunique()} dates; Blitz exits (+1.125%, Arbiter stop, session limit), costs 0.25%")
res = {}
for half, hm in (("older", B.t < SPLIT), ("newer", B.t >= SPLIT)):
    G = B[hm]; dates = sorted(G.D.unique())
    for mode in ("H0", "reclaim"):
        for st in ["all"] + sorted(G.state.unique()):
            q = G[(G["mode"] == mode) & ((G.state == st) if st != "all" else True)]
            pd_ = q.groupby("D").ret.sum().reindex(dates, fill_value=0.0)
            be = np.mean((q.stp + FEE) / (q.stp + TGT)) if len(q) else np.nan
            res[(half, mode, st)] = (q, pd_)
            say(f"  {half} {mode:7s} {st:10s}: {len(q):4d} coin-days, hit {100*q.win.mean() if len(q) else np.nan:5.1f}% (break-even ~{100*be:4.1f}%), "
                f"{q.ret.mean()*100 if len(q) else np.nan:+.3f}% per trade, {pd_.mean()*100:+.3f}% per bounce date; stops {int((q.code==-1).sum())}, time exits {int((q.code==0).sum())}")
cand = [(m, s) for (h_, m, s) in res if h_ == "older" and len(res[(h_, m, s)][0]) >= 15]
best = max(cand, key=lambda k: res[("older",) + k][1].mean())
q, pdv = res[("newer",) + best]
lo = boot_lo(q.groupby("D").ret.mean().values)
ok = len(q) >= 15 and q.ret.mean() > 0 and lo > 0 and pdv.mean() > 0
say(f"PICK (older) {best}: newer {len(q)} coin-days, hit {100*q.win.mean():.1f}%, {q.ret.mean()*100:+.3f}% per trade, day 5% low {lo*100:+.3f}%, "
    f"{pdv.mean()*100:+.3f}% per bounce date -> {'PASS' if ok else 'FAIL'}")
open(os.environ.get("OUT", "bounce_long_blitz_out.txt"), "w").write("\n".join(out) + "\n")
# diagnostic (post-hoc, not a pass route): how many separate dates sit behind the up-wild rows
for half, hm in (("older", B.t < SPLIT), ("newer", B.t >= SPLIT)):
    q = B[hm & (B["mode"] == "H0") & (B.state == "up-wild")]
    say(f"  diagnostic {half} H0 up-wild: {len(q)} coin-days on {q.D.nunique()} dates; per-date mean {q.groupby('D').ret.mean().mean()*100:+.3f}%")
open(os.environ.get("OUT", "bounce_long_blitz_out.txt"), "w").write("\n".join(out) + "\n")
