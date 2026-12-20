"""EVENTS + BOUNCE-DAY STUDY (Dec 20 2026). Archive test only, nothing live. Data: Binance USD-M futures (data.binance.vision), Dec 2024 - Nov 2026,
24 liquid coins, 5-minute bars (+ BTC 1-minute around events, funding history); calendar = state collect/events.parquet; Arbiter calls = state archive
ledger_hist + ledger (Aug 21 - Dec 8 2026). Costs 0.25% a round trip. Stop = the Arbiter's (1.25 x normal daily move, 1.5%-4%).

PRE-REGISTERED (written before any result was looked at). Older half = before 2025-12-01 (pick), newer half = from 2025-12-01 (judge, once).
A. EVENTS (tier 1 = Fed decisions, CPI, jobs report; earnings = crypto stocks + NVDA, judged separately).
 Streams: (P) proxy = every coin at 00/06/12/18 UTC, side = the coin's 7-day trend, Blitz exits (+1.125% target, Arbiter stop, session limit), fill 15 min
   after the hour; (L) the Arbiter's own calls in the ledger with odds >= the bar ('need'), same Blitz exits.
 (a) hold-through vs stand clear X h (X = 1, 2, 4): no new entries from T-X h until T+30 min; variant 'close' also closes open trades 5 min before T,
   variant 'keep' leaves them to their own exits. Pick X/variant on older events (largest gain), judge on newer events.
   PASS = newer-half gain per day > 0 AND event-block bootstrap 5% low bound > 0.
 (b) aftermath read: settle = first minute >= 15 min after T where BTC's 10-min 1-minute volatility <= 1.5x its normal (median of the previous 24 h), cap 120 min.
   Read at settle: first move (T -> settle), z = move / (normal x sqrt(minutes)), held (same sign as the 15-min move and >= half of it), taker-flow agrees
   (BTC taker-buy share T..settle on the move's side of 50%), breadth agrees (alt average move same sign). Rules: R1 follow, R2 fade, R3 follow if held,
   R4 fade if not held, R5 follow if held and z >= 2, R6 follow if held and flow agrees, R7 follow if held and breadth agrees, R8 fade if z >= 3.
   Trade = all 24 coins from the settle minute, Blitz target/stop, 4 h limit; event result = basket average. Pick the rule on older events (best mean, >= 8 events),
   judge newer. PASS = newer mean > 0, event bootstrap 5% low > 0, >= 8 events.
B. BOUNCE DAYS. Down day = the coin's own UTC day close <= -4% vs open with (high-low)/open >= 6% (primary); BTC-market down days reported as a subgroup.
   Next 24 h = every hour of the following UTC day, entry 15 min after the hour, Arbiter label = +2% before the stop, 24 h limit.
 (1) shorts: proxy (every coin-hour) and the ledger's Arbiter shorts (odds >= bar, and all graded) vs all other days.
   'Trend leads while volatility does not' (ledger): trend push (trend odds - base) above the median of all ledger shorts AND volatility push below its median.
   Price proxy: 3-day move <= -1.5 normal 3-day moves AND 24 h volatility <= 1.5x its 30-day median. CONFIRMED = flagged hit rate >= 10 pts below unflagged
   on bounce days in BOTH halves (proxy), and not lower on other days.
 (2) longs: hit rate (+2% before stop) and profit per call / per day; one trade per coin per day = first qualifying hour. By market state at the down day's
   close (BTC 7-day trend up/down x BTC 24 h vol vs 30-day median above 1.3 = wild). Signals at entry: L1 down-day volume >= 2x 20-day median; L2 down-day range
   >= 2x 20-day median; L3 last funding < 0; L4 reclaim (down-day low broke the prior day's low and price is back above the prior day's low); L5 no new low in
   the last 4 h; L6 taker-buy share of the last 4 h >= 50%; combos L1&L4, L3&L4, L4&L5, L1&L5. Short liquidations: no free 2-year history (not tested).
   Pick the signal on older down days (best profit per day with >= 15 coin-days), judge on newer. PASS = newer per-call mean > 0, day bootstrap 5% low > 0,
   >= 15 newer coin-days, AND it earns more per day than taking every bounce long.
usage: python3 -I events_bounce_2026-12-20.py <dir with the zips> <events.parquet> <ledger_hist.jsonl.gz> <ledger.jsonl.gz>"""
import sys, os, io, zipfile, gzip, json, numpy as np, pandas as pd
DL, EVF, LH, LL = sys.argv[1:5]
COINS = "BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP SUI APT INJ".split()
FEE = 0.0025; H = 3600; M5 = 300; SPLIT = pd.Timestamp("2025-12-01").timestamp()
rng = np.random.default_rng(7)

def zcsv(f):
    z = zipfile.ZipFile(f); s = z.read(z.namelist()[0]).decode()
    if not s[:1].isdigit(): s = s.split("\n", 1)[1]
    return pd.read_csv(io.StringIO(s), header=None)

def load(c, iv):
    fs = sorted(x for x in os.listdir(DL) if x.startswith(f"{c}USDT-{iv}-"))
    d = pd.concat([zcsv(os.path.join(DL, f)) for f in fs]); d = d.iloc[:, [0, 1, 2, 3, 4, 5, 9]]; d.columns = ["t", "o", "h", "l", "c", "v", "tb"]
    d["t"] = d.t // 1000; return d.drop_duplicates("t").sort_values("t").reset_index(drop=True)

K5 = {c: load(c, "5m") for c in COINS}; K1 = {c: load(c, "1m") for c in ("BTC",)}
FUND = {}
for c in COINS:
    fs = sorted(x for x in os.listdir(DL) if x.startswith(f"{c}USDT-fundingRate-"))
    f = pd.concat([zcsv(os.path.join(DL, x)) for x in fs]); FUND[c] = (f.iloc[:, 0].values // 1000, f.iloc[:, 2].values.astype(float))

def hourly(d):
    g = d.assign(hh=d.t // H * H).groupby("hh")
    return pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(), "v": g.v.sum(), "tb": g.tb.sum()})
HR = {c: hourly(K5[c]) for c in COINS}
for c in COINS:                                      # values known at the OPEN of each hour (only earlier hours used)
    h = HR[c]; lr = np.log(h.c).diff(); v24 = lr.rolling(24, min_periods=20).std()
    h["v24"] = v24.shift(1); h["vm"] = v24.rolling(720, min_periods=200).median().shift(1); h["dv"] = h.v24 * np.sqrt(24)

def dvol_at(c, t):
    """normal daily move from the 24 complete hours before t"""
    h = HR[c]; i = h.index.searchsorted(t)
    return float(h.dv.values[i]) if i < len(h) else np.nan
def stop_of(dv): return float(np.clip(1.25 * dv, 0.015, 0.04))
def session_cap(t):
    hr = (t // H) % 24; nxt = next(b for b in (7, 13, 21, 24) if b > hr); return int(min(12, max(4, nxt - hr)))

def sim(c, te, side, tgt, stp, tend, tclose=None, tfirst=False):
    """first touch on 5-min bars from te; stop first in a bar (tfirst=True: target first, the optimistic check for wide event bars).
    returns (net return, code 1 target / -1 stop / 0 time)"""
    d = K5[c]; T = d.t.values; i = T.searchsorted(te);
    if i >= len(T): return np.nan, 0
    j_end = T.searchsorted(tend if tclose is None else min(tend, tclose)); e = d.o.values[i]
    if j_end <= i: return np.nan, 0
    hi, lo = d.h.values[i:j_end], d.l.values[i:j_end]
    tp, sl = e * (1 + side * tgt), e * (1 - side * stp)
    hs = (lo <= sl) if side > 0 else (hi >= sl); ht = (hi >= tp) if side > 0 else (lo <= tp)
    ks = np.argmax(hs) if hs.any() else 10**9; kt = np.argmax(ht) if ht.any() else 10**9
    if (ks < kt or (ks == kt and not tfirst)) and ks < 10**9: return -stp - FEE, -1
    if kt < 10**9: return tgt - FEE, 1
    px = d.o.values[j_end] if j_end < len(T) else d.c.values[j_end - 1]
    return side * (px / e - 1) - FEE, 0

def boot_lo(groups, n=3000):
    """5% low bound of the mean over blocks (each block = one event / one day)"""
    v = np.asarray(groups, float); v = v[np.isfinite(v)]
    if len(v) < 3: return np.nan
    return float(np.percentile([rng.choice(v, len(v)).mean() for _ in range(n)], 5))

out = []
def say(*a):
    s = " ".join(str(x) for x in a); print(s); out.append(s)

# ---------------- calendar ----------------
ev = pd.read_parquet(EVF); t0, t1 = K5["BTC"].t.min() + 2 * 86400, K5["BTC"].t.max() - 86400
ev = ev[(ev.t >= t0) & (ev.t <= t1)]
tier = ev[ev.kind.isin(["fomc", "cpi", "jobs"])].copy(); tier["hh"] = tier.t // H
tier = tier.sort_values("src").drop_duplicates("hh")                     # one release per hour (jobs rule dates duplicate FRED's)
earn = ev[(ev.kind == "earn_crypto") | ((ev.kind == "earn_mega") & (ev.ticker == "NVDA"))].copy(); earn["hh"] = earn.t // H; earn = earn.drop_duplicates("hh")
CAL = {"tier1": sorted(tier.t.astype(int).tolist()), "earnings": sorted(earn.t.astype(int).tolist())}
say(f"calendar {pd.to_datetime(t0, unit='s').date()} .. {pd.to_datetime(t1, unit='s').date()}: tier-1 releases {len(CAL['tier1'])} "
    f"({tier.kind.value_counts().to_dict()}), earnings {len(CAL['earnings'])}")

# ---------------- streams ----------------
def proxy_stream():
    rows = []
    for c in COINS:
        h = HR[c]; idx = h.index.values; cl = h.c.values
        for k in range(200, len(idx) - 14):
            t = int(idx[k])
            if (t // H) % 6: continue
            side = 1 if cl[k - 1] > cl[k - 169] else -1
            dv = dvol_at(c, t)
            if not np.isfinite(dv): continue
            rows.append((c, t, side, stop_of(dv), t + 15 * 60, t + (session_cap(t) + 1) * H))
    return pd.DataFrame(rows, columns=["coin", "t", "side", "stp", "te", "tend"])
def ledger():
    L = [json.loads(x) for x in gzip.open(LH)] + [json.loads(x) for x in gzip.open(LL)]
    d = pd.DataFrame(L); d["t"] = d.t.astype(int); d = d.drop_duplicates(["t", "coin", "side"])
    for k in ("prob", "need", "base", "stop"): d[k] = pd.to_numeric(d[k], errors="coerce")
    return d
LED = ledger()
def ledger_stream():
    d = LED[(LED.prob >= LED.need) & LED.coin.isin(COINS)].copy()
    d["side"] = np.where(d.side == "short", -1, 1); d["stp"] = d.stop.clip(0.015, 0.04); d["te"] = d.t + 15 * 60
    d["tend"] = [t + (session_cap(t) + 1) * H for t in d.t]; return d[["coin", "t", "side", "stp", "te", "tend"]].reset_index(drop=True)

def run_stream(S, tfirst=False):
    r = [sim(x.coin, x.te, x.side, 0.01125, x.stp, x.tend, tfirst=tfirst) for x in S.itertuples()]
    S = S.copy(); S["ret"] = [a for a, _ in r]; S["code"] = [b for _, b in r]; S.attrs["tfirst"] = tfirst; return S.dropna(subset=["ret"])

# ---------------- A(a) hold vs stand clear ----------------
def stand_clear(S, events, X, variant):
    """per event: gain of the policy vs holding through (sum of per-trade return changes), the EXCESS gain over skipping the same number of
    ordinary trades (gain + skipped x the stream's mean result: a losing stream 'gains' from skipping anything), and good calls lost"""
    res = []; tf = S.attrs.get("tfirst", False)
    allev = np.array(CAL["tier1"] + CAL["earnings"]); near = np.zeros(len(S), bool)
    for T in allev: near |= (S.te.values >= T - 12 * H) & (S.te.values < T + 12 * H)
    hb = S[~near].groupby(S[~near].t // H % 24).ret.mean()          # control: same entry hour on days with no event within 12 h
    for T in events:
        g = 0.0; lost = 0; n = 0
        blk = S[(S.te >= T - X * H) & (S.te < T + 30 * 60)]
        g -= blk.ret.sum(); lost += int((blk.code == 1).sum()); n += len(blk); ex = float(hb.reindex(blk.t // H % 24).fillna(S.ret.mean()).sum())
        if variant == "close":
            op = S[(S.te < T - X * H) & (S.tend > T)]
            for x in op.itertuples():
                r2, c2 = sim(x.coin, x.te, x.side, 0.01125, x.stp, x.tend, tclose=T - 5 * 60, tfirst=tf)
                if not np.isfinite(r2): continue
                g += r2 - x.ret; lost += int(x.code == 1 and c2 != 1); n += 1   # finished before T-5 min = same result; else closed at T-5 min
        res.append((T, g, g + ex, lost, n))
    return pd.DataFrame(res, columns=["T", "gain", "excess", "lost", "n"])

def partA(name, S):
    ndays = (S.t.max() - S.t.min()) / 86400; S_old_days = (SPLIT - S.t.min()) / 86400; S_new_days = (S.t.max() - SPLIT) / 86400
    say(f"\n== A(a) stream {name}: {len(S)} trades, {S.ret.mean()*100:+.3f}% each, win {100*(S.code==1).mean():.0f}%, {S.ret.sum()/ndays*100:+.2f}% per day (sum of trade returns)")
    for kind, evs in CAL.items():
        evs = [T for T in evs if S.t.min() + 86400 < T < S.t.max() - 86400]
        if len(evs) < 4: say(f"  {kind}: {len(evs)} events in this stream's window, too few"); continue
        old = [T for T in evs if T < SPLIT]; new = [T for T in evs if T >= SPLIT]
        best = None
        for X in (1, 2, 4):
            for v in ("keep", "close"):
                a = stand_clear(S, old, X, v) if old else None; b = stand_clear(S, new, X, v)
                ga = a.gain.sum() / S_old_days * 100 if a is not None and S_old_days > 0 else np.nan
                gb = b.gain.sum() / S_new_days * 100
                say(f"  {kind} X={X}h {v:5s}: older {len(old)} ev gain/day {ga:+.3f}%  | newer {len(new)} ev gain/day {gb:+.3f}% (excess over skipping ordinary trades {b.excess.sum()/S_new_days*100:+.3f}%/day)  "
                    f"(trades touched {b.n.sum()}, good calls lost {b.lost.sum()} = {b.lost.sum()/S_new_days:.2f}/day)")
                if old and (best is None or ga > best[0]): best = (ga, X, v, b)
        if best is None:                      # ledger stream: no older-half events -> no pick possible
            say(f"  {kind}: no older-half events in this stream: descriptive only"); continue
        ga, X, v, b = best; lo = boot_lo(b.gain.values); lox = boot_lo(b.excess.values)
        verdict = "PASS" if b.gain.sum() > 0 and lo > 0 else "FAIL"
        say(f"  {kind} PICK (older) X={X}h {v}: newer gain/day {b.gain.sum()/S_new_days*100:+.3f}%, per event {b.gain.mean()*100:+.3f}% (5% low {lo*100:+.3f}%) -> {verdict} (pre-registered rule); "
            f"excess per event vs same-hour ordinary entries {b.excess.mean()*100:+.3f}% (5% low {lox*100:+.3f}%)")
        a = stand_clear(S, old, X, v); say(f"    same pick on OLDER events: excess per event {a.excess.mean()*100:+.3f}% (5% low {boot_lo(a.excess.values)*100:+.3f}%)")
        kinds = dict(zip(tier.t.astype(int), tier.kind)) if kind == "tier1" else {}
        for kd in sorted(set(kinds.values())):
            for lab, evs_ in (("older", old), ("newer", new)):
                z = stand_clear(S, [T for T in evs_ if kinds.get(T) == kd], X, v)
                if len(z): say(f"    {kd:5s} {lab}: {len(z)} events, excess per event {z.excess.mean()*100:+.3f}%, trades skipped {z.n.sum()}")

# ---------------- A(b) aftermath ----------------
def aftermath(evs):
    d = K1["BTC"]; T1 = d.t.values; lr = np.diff(np.log(d.c.values), prepend=np.nan)
    rows = []
    for T in evs:
        i0 = T1.searchsorted(T)
        if i0 < 1500 or i0 + 400 > len(T1) or T1[i0] != T: continue
        pre = pd.Series(lr[i0 - 1440:i0 - 60]).rolling(10).std().median()
        s = None
        for m in range(15, 121):
            if np.std(lr[i0 + m - 10:i0 + m]) <= 1.5 * pre: s = m; break
        s = s or 120
        p0 = d.o.values[i0]; ps = d.c.values[i0 + s - 1]; p15 = d.c.values[i0 + 14]
        mv = ps / p0 - 1; m15 = p15 / p0 - 1; sg = np.sign(mv) or 1.0
        held = np.sign(mv) == np.sign(m15) and abs(mv) >= 0.5 * abs(m15)
        z = abs(np.log(ps / p0)) / (pre * np.sqrt(s)) if pre > 0 else 0
        v = d.v.values[i0:i0 + s].sum(); tb = d.tb.values[i0:i0 + s].sum(); flow = (tb / v - 0.5) * sg > 0 if v > 0 else False
        alts = []
        for c in COINS[1:]:
            k = K5[c]; a = k.t.values.searchsorted(T); b = k.t.values.searchsorted(T + s * 60)
            if a < len(k) and b < len(k): alts.append(k.o.values[b] / k.o.values[a] - 1)
        br = np.sign(np.mean(alts)) == np.sign(mv) if alts else False
        te = T + s * 60
        def basket(side):
            r = []
            for c in COINS:
                dv = dvol_at(c, T)
                if np.isfinite(dv): r.append(sim(c, te, side, 0.01125, stop_of(dv), te + 4 * H)[0])
            return np.nanmean(r)
        fol, fad = basket(int(sg)), basket(-int(sg))
        rows.append(dict(T=T, s=s, mv=mv, z=z, held=held, flow=flow, br=br, follow=fol, fade=fad))
    return pd.DataFrame(rows)
RULES = {"R1 follow": lambda r: ("follow", True), "R2 fade": lambda r: ("fade", True), "R3 follow if held": lambda r: ("follow", r.held),
         "R4 fade if not held": lambda r: ("fade", not r.held), "R5 follow held z>=2": lambda r: ("follow", r.held and r.z >= 2),
         "R6 follow held+flow": lambda r: ("follow", r.held and r.flow), "R7 follow held+breadth": lambda r: ("follow", r.held and r.br),
         "R8 fade z>=3": lambda r: ("fade", r.z >= 3)}
def partB():
    for kind, evs in CAL.items():
        A = aftermath(evs)
        say(f"\n== A(b) aftermath {kind}: {len(A)} events; settle minute median {A.s.median():.0f} (cap 120 hit {int((A.s==120).sum())}); "
            f"held {int(A.held.sum())}, z>=2 {int((A.z>=2).sum())}")
        old, new = A[A["T"] < SPLIT], A[A["T"] >= SPLIT]; best = None
        for nm, f in RULES.items():
            def res(G):
                v = [getattr(r, f(r)[0]) for r in G.itertuples() if f(r)[1]]; return np.array(v, float)
            a, b = res(old), res(new)
            say(f"  {nm:24s} older {len(a):3d} ev {np.nanmean(a)*100 if len(a) else np.nan:+.3f}%  | newer {len(b):3d} ev {np.nanmean(b)*100 if len(b) else np.nan:+.3f}%")
            if len(a) >= 8 and (best is None or np.nanmean(a) > best[0]): best = (np.nanmean(a), nm, b)
        if best:
            _, nm, b = best; lo = boot_lo(b)
            verdict = "PASS" if len(b) >= 8 and np.nanmean(b) > 0 and lo > 0 else "FAIL"
            say(f"  PICK (older) {nm}: newer {len(b)} events, {np.nanmean(b)*100:+.3f}% per event (5% low {lo*100:+.3f}%) vs no trade 0 -> {verdict}")

# ---------------- B bounce days ----------------
def daily(c):
    h = HR[c]; g = h.groupby(h.index // 86400 * 86400)
    D = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(), "v": g.v.sum()})
    D["chg"] = D.c / D.o - 1; D["rng"] = (D.h - D.l) / D.o; D["down"] = (D.chg <= -0.04) & (D.rng >= 0.06); return D
DAY = {c: daily(c) for c in COINS}
BD = DAY["BTC"]; btc_h = HR["BTC"]
def state_at(t):
    i = btc_h.index.searchsorted(t); cl = btc_h.c.values
    up = cl[i - 1] > cl[i - 169]
    return ("up" if up else "down") + "-" + ("wild" if btc_h.v24.values[i] > 1.3 * btc_h.vm.values[i] else "calm")

def bounce_rows():
    rows = []
    for c in COINS:
        D = DAY[c]; idx = D.index.values
        for k in range(30, len(idx) - 1):
            Dt = int(idx[k]); nd = Dt + 86400
            dv = dvol_at(c, nd)
            if not np.isfinite(dv): continue
            stp = stop_of(dv); r = D.iloc[k]; prev = D.iloc[k - 1]
            v20 = D.v.values[k - 20:k]; r20 = D.rng.values[k - 20:k]
            mkt = bool(BD.down.get(Dt, False)); own = bool(r.down)
            st = state_at(nd) if (own or mkt) else None
            h = HR[c]; ft, fr = FUND[c]
            for hh in range(24):
                if not (own or mkt) and hh % 6: continue          # other days: every 6 h is enough for the comparison
                t = nd + hh * H; i = h.index.searchsorted(t)
                if i >= len(h) - 25: break
                lo4 = h.l.values[i - 4:i].min(); lowsofar = min(r.l, h.l.values[h.index.searchsorted(Dt):i].min())
                fk = ft.searchsorted(t) - 1; fnow = fr[fk] if fk >= 0 else np.nan
                tb4 = h.tb.values[i - 4:i].sum() / max(h.v.values[i - 4:i].sum(), 1e-9); px = h.o.values[i]
                r168 = h.c.values[i - 1] / h.c.values[i - 73] - 1  # 3-day move
                v24, vm = h.v24.values[i], h.vm.values[i]
                sig = dict(L1=r.v >= 2 * np.median(v20), L2=r.rng >= 2 * np.median(r20), L3=fnow < 0,
                           L4=(r.l < prev.l) and (px > prev.l), L5=lo4 > lowsofar * 1.0005, L6=tb4 >= 0.5,
                           TL=(r168 <= -1.5 * dv * np.sqrt(3)) and (v24 <= 1.5 * vm))
                for side in (1, -1):
                    ret, code = sim(c, t + 15 * 60, side, 0.02, stp, t + 15 * 60 + 24 * H)
                    rows.append(dict(coin=c, D=Dt, t=t, hh=hh, side=side, own=own, mkt=mkt, state=st, ret=ret, win=code == 1, **sig))
    return pd.DataFrame(rows)

def partC():
    B = bounce_rows().dropna(subset=["ret"])
    B["combo"] = "other"; B.loc[B.own, "combo"] = "bounce"
    say(f"\n== B bounce days: coin-own down days {B[B.own].groupby(['coin','D']).ngroups} coin-days on {B[B.own].D.nunique()} dates; "
        f"BTC-market down days {B[B.mkt].D.nunique()} ({', '.join(pd.to_datetime(sorted(B[B.mkt].D.unique()), unit='s').strftime('%Y-%m-%d'))})")
    # (1) shorts, proxy
    S = B[B.side == -1]
    for lab, g in (("other days", S[~S.own & ~S.mkt]), ("coin-own bounce", S[S.own]), ("BTC-market bounce", S[S.mkt])):
        say(f"  shorts next 24h, {lab:18s}: {len(g):6d} calls, hit {100*g.win.mean():.1f}%, {g.ret.mean()*100:+.3f}% per call")
    for half, hm in (("older", S.t < SPLIT), ("newer", S.t >= SPLIT)):
        for lab, g in (("bounce", S[hm & S.own]), ("other", S[hm & ~S.own & ~S.mkt])):
            f, u = g[g.TL], g[~g.TL]
            say(f"  trend-led & calm-vol proxy, {half} {lab:6s}: flagged {len(f)} hit {100*f.win.mean():.1f}% ({f.ret.mean()*100:+.3f}%) vs unflagged {len(u)} hit {100*u.win.mean():.1f}% ({u.ret.mean()*100:+.3f}%)")
    # (1) shorts, ledger
    Ld = LED[(LED.side == "short") & LED.coin.isin(COINS)].copy(); Ld["y"] = pd.to_numeric(Ld.y, errors="coerce"); Ld["ret"] = pd.to_numeric(Ld.ret, errors="coerce")
    Ld["Dt"] = (Ld.t // 86400 - 1) * 86400
    Ld["own"] = [bool(DAY[c].down.get(d, False)) for c, d in zip(Ld.coin, Ld.Dt)]; Ld["mkt"] = [bool(BD.down.get(d, False)) for d in Ld.Dt]
    def push(fs, g):
        try: fs = fs if isinstance(fs, dict) else eval(fs)
        except Exception: return np.nan
        return fs.get(g, np.nan)
    Ld["pt"] = [push(f, "trend") for f in Ld.fams] - Ld.base; Ld["pv"] = [push(f, "volatility") for f in Ld.fams] - Ld.base
    mt, mv = Ld.pt.median(), Ld.pv.median(); Ld["TLV"] = (Ld.pt >= mt) & (Ld.pv <= mv)
    for lab, g in (("other days", Ld[~Ld.own & ~Ld.mkt]), ("coin-own bounce", Ld[Ld.own]), ("BTC-market bounce", Ld[Ld.mkt])):
        tk = g[g.prob >= g.need]
        f, u = g[g.TLV], g[~g.TLV]
        say(f"  LEDGER shorts {lab:18s}: graded {len(g)} hit {100*g.y.mean():.1f}% | above the bar {len(tk)} hit {100*tk.y.mean() if len(tk) else np.nan:.1f}% "
            f"| trend-led/vol-quiet {len(f)} hit {100*f.y.mean() if len(f) else np.nan:.1f}% vs rest {len(u)} hit {100*u.y.mean() if len(u) else np.nan:.1f}% "
            f"(dates {g.Dt.nunique()})")
    mid = Ld.t.median()
    for half, hm in (("ledger older half", Ld.t < mid), ("ledger newer half", Ld.t >= mid)):
        g = Ld[hm & Ld.own]; f, u = g[g.TLV], g[~g.TLV]
        say(f"  {half}, coin-own bounce shorts: trend-led/vol-quiet {len(f)} hit {100*f.y.mean() if len(f) else np.nan:.1f}% vs rest {len(u)} hit {100*u.y.mean() if len(u) else np.nan:.1f}% (dates {g.Dt.nunique()})")
    # (2) longs
    L = B[(B.side == 1) & B.own].copy()
    say(f"\n  LONGS after coin-own down days: {len(L)} calls, hit {100*L.win.mean():.1f}%, {L.ret.mean()*100:+.3f}% per call; "
        f"other days {100*B[(B.side==1)&~B.own&~B.mkt].win.mean():.1f}% / {B[(B.side==1)&~B.own&~B.mkt].ret.mean()*100:+.3f}%")
    say(f"  BTC-market down days, longs: {len(B[(B.side==1)&B.mkt])} calls, hit {100*B[(B.side==1)&B.mkt].win.mean():.1f}%, {B[(B.side==1)&B.mkt].ret.mean()*100:+.3f}% per call")
    for st, g in L.groupby("state"):
        say(f"    state {st:10s}: {len(g):5d} calls on {g.D.nunique():3d} dates, hit {100*g.win.mean():.1f}%, {g.ret.mean()*100:+.3f}% per call")
    sigs = {"all": lambda g: np.ones(len(g), bool), **{s: (lambda s: lambda g: g[s].values)(s) for s in ("L1", "L2", "L3", "L4", "L5", "L6")},
            "L1&L4": lambda g: g.L1.values & g.L4.values, "L3&L4": lambda g: g.L3.values & g.L4.values,
            "L4&L5": lambda g: g.L4.values & g.L5.values, "L1&L5": lambda g: g.L1.values & g.L5.values}
    def first_per_day(g, m):
        q = g[m].sort_values("t").groupby(["coin", "D"]).head(1); return q
    def perday(q, ndates):
        """profit per bounce date = sum over that date's coin trades / all bounce dates in the half (dates with no trade count 0)"""
        return q.groupby("D").ret.sum().reindex(ndates, fill_value=0.0)
    res = {}
    for half, hm in (("older", L.t < SPLIT), ("newer", L.t >= SPLIT)):
        G = L[hm]; dates = sorted(G.D.unique())
        for nm, f in sigs.items():
            q = first_per_day(G, f(G)); pdv = perday(q, dates)
            res[(half, nm)] = (q, pdv)
            say(f"    {half} {nm:6s}: {len(q):4d} coin-days, hit {100*q.win.mean() if len(q) else np.nan:5.1f}%, {q.ret.mean()*100 if len(q) else np.nan:+.3f}% per trade, "
                f"{pdv.mean()*100:+.3f}% per bounce date ({len(dates)} dates), good calls/date {q.win.sum()/max(len(dates),1):.2f}")
    best = max((nm for nm in sigs if nm != "all" and len(res[("older", nm)][0]) >= 15), key=lambda nm: res[("older", nm)][1].mean())
    q, pdv = res[("newer", best)]; qa, pda = res[("newer", "all")]
    lo_call = boot_lo(q.groupby("D").ret.mean().values);
    ok = len(q) >= 15 and q.ret.mean() > 0 and lo_call > 0 and pdv.mean() > pda.mean()
    say(f"  LONG PICK (older) {best}: newer {len(q)} coin-days, hit {100*q.win.mean():.1f}%, {q.ret.mean()*100:+.3f}% per trade (day 5% low {lo_call*100:+.3f}%), "
        f"{pdv.mean()*100:+.3f}%/date vs all bounce longs {pda.mean()*100:+.3f}%/date -> {'PASS' if ok else 'FAIL'}")
    la, lb = res[("newer", "all")][0], None
    say(f"  all bounce longs newer: day 5% low {boot_lo(la.groupby('D').ret.mean().values)*100:+.3f}%")
    return B

if __name__ == "__main__":
    PS = proxy_stream(); P = run_stream(PS); partA("proxy (trend side, every 6 h, all coins)", P)
    if not os.environ.get("ONLY_A"):
        P2 = run_stream(PS, tfirst=True); partA("proxy, OPTIMISTIC bar order (target first when a 5-min bar touches both)", P2)
    if os.environ.get("ONLY_A"): open(os.environ.get("OUT", "out.txt"), "w").write("\n".join(out) + "\n"); sys.exit()
    Lg = run_stream(ledger_stream()); partA("Arbiter ledger calls above the bar", Lg)
    partB(); partC()
    open(os.environ.get("OUT", "events_bounce_out.txt"), "w").write("\n".join(out) + "\n")
