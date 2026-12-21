"""TICK TRIAL step 1 (Dec 21 2026, JOB 2b): does order flow around the call tell GOOD entry moments from BAD ones?  Archive test, nothing live.
Data: 1-minute order-flow tables from tick_trial_agg_2026-12-21.py (Binance USD-M aggTrades, Nov 19 - Dec 19 2026; ZEC LTC NEAR ATOM: the coins
Blitz traded most). Labels: the Arbiter's graded calls in the ledger (state archive/ledger + live R.ledger; y = +2% before the stop) for these coins,
both sides, decision moment T = the close of the call's hour (t + 1 h); plus Blitz's own trades on these coins (win = target hit, 1-min replay).

PRE-REGISTERED (written before the tick tables existed). Every feature is SIGNED by the call's side (positive = pressure WITH the call):
 before the call, window T-15 min .. T:   F1 taker imbalance, F2 large-order imbalance (top 1% trade sizes, share of all volume),
   F3 signed burst (trades/min in the last 5 min vs the 60 min before, x sign of the 5-min price move with/against the call),
   F4 absorption (price move with the call in bp x opposing taker imbalance: >0 = opposing flow absorbed, <0 = our side's flow absorbed)
 after the call, window T .. T+10 min (still before Blitz's fill at ~T+13): F5..F8 = the same four.
 Reference (not a pass route): P15 = price move T -> T+15 min with the call (the 'wait and see' contestant's check).
 Older half = calls before 2026-12-04 00:00 UTC (pick), newer half = from then (judge, once).
 Pick: the feature with the largest |AUC - 0.5| on older graded calls (direction fixed there).
 GO (newer half) = AUC in that direction >= 0.57 AND day-block bootstrap 5% low bound > 0.50 AND it points the same way on Blitz's own trades
   on these coins (AUC > 0.5) AND keeping only the better two-thirds by the feature raises the newer hit rate by >= 5 points.
 FAIL = stop all tick work, record it.
TIMING FIX (Dec 21, before any build): ledger labels enter at the OPEN of hour t (rm/features.py), so T = t and only the BEFORE
window (F1-F4) is legitimate; the after window overlaps the label path (reported, not pickable). Run 1 used T = t + 1 h (kept as
tick_trial_2026-12-21.run1_wrong_timing.out.txt; it also failed).
usage: python3 -I tick_trial_2026-12-21.py <dir with *_flow1m.parquet> <archive ledger.jsonl.gz> <memory.json> <blitz job1ab_rows.json>"""
import sys, os, json, gzip, numpy as np, pandas as pd
TD, LA, MEM, BR = sys.argv[1:5]
COINS = ["ZEC", "LTC", "NEAR", "ATOM"]; SPLIT = pd.Timestamp("2026-12-04").timestamp(); rng = np.random.default_rng(7)
F = {c: pd.read_parquet(os.path.join(TD, f"{c}_flow1m.parquet")).sort_index() for c in COINS}
def win(c, a, b):
    f = F[c]; return f[(f.index >= a) & (f.index < b)]
def feats(c, T, sd):
    """sd = +1 long, -1 short. returns dict of signed features or None"""
    out = {}
    for nm, a, b in (("pre", T - 900, T), ("post", T, T + 600)):
        w = win(c, a, b)
        if len(w) < 5: return None
        vol = w.bv.sum() + w.sv.sum()
        imb = sd * (w.bv.sum() - w.sv.sum()) / max(vol, 1e-9)
        lg = sd * (w.lbv.sum() - w.lsv.sum()) / max(vol, 1e-9)
        prev = win(c, a - 3600, a); base = max(np.median(prev.n) if len(prev) else 1, 1)
        last5 = w.iloc[-5:]; r5 = sd * (last5.c.iloc[-1] / last5.o.iloc[0] - 1)
        burst = (last5.n.mean() / base) * (1 if r5 > 0 else -1)
        rw = sd * (w.c.iloc[-1] / w.o.iloc[0] - 1) * 1e4
        out.update({f"{nm}_imb": imb, f"{nm}_large": lg, f"{nm}_burst": burst, f"{nm}_absorb": rw * (-imb)})
    w15 = win(c, T, T + 900)
    out["P15"] = sd * (w15.c.iloc[-1] / w15.o.iloc[0] - 1) if len(w15) >= 10 else np.nan
    return out
NAMES = ["pre_imb", "pre_large", "pre_burst", "pre_absorb", "post_imb", "post_large", "post_burst", "post_absorb"]
def auc(x, y):
    x, y = np.asarray(x, float), np.asarray(y, int); m = np.isfinite(x); x, y = x[m], y[m]
    if y.sum() == 0 or y.sum() == len(y): return np.nan
    r = pd.Series(x).rank().values; n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
# graded calls
L = [json.loads(l) for l in gzip.open(LA)] + json.load(open(MEM))["referee"]["ledger"]
lo, hi = min(f.index.min() for f in F.values()), max(f.index.max() for f in F.values())
rows = []
seen = set()
for r in L:
    if r.get("coin") not in COINS or r.get("y") is None: continue
    T = int(r["t"]); k = (r["coin"], r["t"], r["side"])
    if k in seen or not (lo + 4000 <= T <= hi - 1200): continue
    seen.add(k); sd = 1 if r["side"] == "long" else -1
    f = feats(r["coin"], T, sd)
    if f: rows.append(dict(coin=r["coin"], T=T, side=r["side"], y=int(r["y"]), above=bool((r.get("prob") or 0) >= (r.get("need") or 9)), **f))
D = pd.DataFrame(rows); D["day"] = D["T"] // 86400
out = []
def say(*a): s = " ".join(str(x) for x in a); print(s); out.append(s)
O, N = D[D["T"] < SPLIT], D[D["T"] >= SPLIT]
say(f"graded calls with tick data: {len(D)} (older {len(O)}, newer {len(N)}); hit rate older {O.y.mean():.1%}, newer {N.y.mean():.1%}; "
    f"shorts {int((D.side=='short').sum())}, longs {int((D.side=='long').sum())}")
say("AUC (0.5 = no information; >0.5 = higher value -> more hits):   older   newer   newer-shorts")
for k in NAMES + ["P15"]:
    say(f"  {k:12s} {auc(O[k], O.y):.3f}  {auc(N[k], N.y):.3f}  {auc(N[N.side=='short'][k], N[N.side=='short'].y):.3f}")
best = max(NAMES[:4], key=lambda k: abs(auc(O[k], O.y) - 0.5)); dirn = 1 if auc(O[best], O.y) >= 0.5 else -1
a_new = auc(dirn * N[best], N.y)
days = N.day.unique(); bs = []
for _ in range(2000):
    pick = rng.choice(days, len(days)); q = pd.concat([N[N.day == d] for d in pick]); bs.append(auc(dirn * q[best], q.y))
lo5 = float(np.nanpercentile(bs, 5))
thr = np.nanpercentile(dirn * O[best], 100 / 3)
keep = N[dirn * N[best] >= thr]; gain = keep.y.mean() - N.y.mean()
# Blitz trades on these coins
B = [b for b in json.load(open(BR)) if b["coin"] in COINS]
bx, byy = [], []
for b in B:
    f = feats(b["coin"], int(b["t"]), -1)            # Blitz trades here are shorts
    if f: bx.append(dirn * f[best]); byy.append(int(b["bhow"] == "target"))
a_bl = auc(bx, byy) if len(bx) >= 8 else np.nan
ok = a_new >= 0.57 and lo5 > 0.5 and (a_bl > 0.5) and gain >= 0.05
say(f"PICK (older) {best} direction {'+' if dirn > 0 else '-'}: newer AUC {a_new:.3f} (day-block 5% low {lo5:.3f}); keep better 2/3 -> newer hit "
    f"{keep.y.mean():.1%} vs {N.y.mean():.1%} ({gain*100:+.1f} pts, kept {len(keep)}/{len(N)}); Blitz trades on these coins: {len(bx)}, AUC {a_bl:.3f}")
say("VERDICT:", "GO (step 2 allowed)" if ok else "FAIL (stop tick work)")
say(f"reference 'wait and see' P15 on newer: AUC {auc(N.P15, N.y):.3f}")
open(os.environ.get("OUT", "tick_trial_out.txt"), "w").write("\n".join(out) + "\n")
