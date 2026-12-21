"""JOB 1 (a) cut dead trades early, (b) trade only where Blitz wins.  Rules fixed BEFORE looking (Dec 21):
(Inputs: blitz_trades.json = the 130 closed Blitz paper trades from state memory.json referee.chal.blitz.acct.closed with regime from archive/tradefeatures; 1-minute prices from blitz_k1m_download_2026-12-21.py. First run had a bug in the break-even variant (a stop at entry when price is already past it was booked at 0); fixed before the verdict below: it is now a resting exit order AT entry.)

(a) Blitz's own paper trades replayed on Binance USD-M 1-minute prices from the fill (ft, else decision hour + 1 h), with Blitz's
    target / stop / session time limit (stop checked first inside a minute = conservative).  Variants: at minute X in {30, 60, 90}
    after the fill, if the trade is NOT in profit (price not better than entry), either CLOSE at that minute's close or MOVE THE STOP TO
    BREAK-EVEN (entry).  6 variants.  Pick the best variant on the OLDER half of trades (by date), judge it ONLY on the NEWER half.
    PASS = newer half: more profit per day than Blitz's own exits (sum of price-% x 20x leverage on margin, round-trip fees identical)
    AND day-block bootstrap 90% lower bound of the per-day gain > 0.  Trades per day are unchanged by an exit rule (it can only free the
    slot earlier; not counted).  'Good trades lost' (baseline target hits turned into non-hits) is reported.
(b) State gate, walk-forward: before each trading day, for each market state (regime label at entry), Blitz's record of the trades
    BEFORE that day; sit out a state if it has >= 8 earlier trades and its win rate is below its break-even (mean be of those trades).
    PASS = over the judged days (all walk-forward, so unseen) profit per day higher than ungated in BOTH halves of the judged days, and
    winners lost per day <= 25% of losers removed per day (the gate must remove mostly losers).  Profit uses the replayed baseline.
"""
import json, sys, os, time, numpy as np
W = os.path.dirname(os.path.abspath(__file__)); K = os.path.join(W, "..", "k1m")
T = json.load(open(os.path.join(W, "blitz_trades.json")))
LEV = 20
def kl(coin, t0, t1):
    out = []
    for d in sorted({time.strftime("%Y-%m-%d", time.gmtime(x)) for x in range(int(t0) - 86400, int(t1) + 86400, 3600)}):
        f = os.path.join(K, f"{coin}_{d}.npy")
        if os.path.exists(f): out.append(np.load(f))
    if not out: return None
    a = np.concatenate(out); return a[(a[:, 0] >= t0 - 60) & (a[:, 0] < t1)]

def replay(o, a, X=None, act=None):
    sd = 1 if o["side"] == "LONG" else -1; e = o["entry"]; tg = o["target"]; st = o["stop"]
    for i in range(len(a)):
        t, op, hi, lo, cl = a[i, :5]
        if t + 60 > o["deadline"]: return sd * (a[i - 1, 4] / e - 1) if i else 0.0, "time", i
        if (sd < 0 and hi >= st) or (sd > 0 and lo <= st): return sd * (st / e - 1), "stop", i
        if (sd < 0 and lo <= tg) or (sd > 0 and hi >= tg): return sd * (tg / e - 1), "target", i
        if X is not None and i == X - 1 and sd * (cl / e - 1) <= 0:
            if act == "close": return sd * (cl / e - 1), "cut", i
            tg = e      # 'break-even exit': price is at/against entry, so a stop at entry would already be crossed; instead a resting
                        # exit order AT entry closes the trade for ~0 if price comes back; the original stop and time limit stay
    return sd * (a[-1, 4] / e - 1), "time", len(a)

rows = []
for o in T:
    ft = o["ft"] or (o["t"] + 3600); o["deadline"] = o["t"] + (o["mh"] or 6) * 3600
    a = kl(o["coin"], ft, o["deadline"] + 60)
    if a is None or len(a) < 10: continue
    a = a[a[:, 0] >= ft - 59]
    sc = 10 ** round(np.log10(o["entry"] / a[0, 1]));  a = a.copy(); a[:, 1:5] *= sc          # unit fix (1000-prefixed symbols)
    base = replay(o, a)
    r = {"coin": o["coin"], "t": o["t"], "day": time.strftime("%Y-%m-%d", time.gmtime(o["t"])), "regime": o["regime"] or "unknown",
         "be": o["be"], "how": o["how"], "base": base[0], "bhow": base[1]}
    for X in (30, 60, 90):
        for act in ("close", "be"):
            r[f"{act}{X}"] = replay(o, a, X, act)[0]
    rows.append(r)

agree = sum(1 for r in rows if (r["bhow"] == "target") == str(r["how"]).startswith("target"))
print(f"(a) replayed {len(rows)} of {len(T)} trades; replay matches Blitz's recorded target/no-target outcome on {agree}/{len(rows)}")
print(f"    baseline outcomes: " + ", ".join(f"{k} {sum(1 for r in rows if r['bhow']==k)}" for k in ("target", "stop", "time")))
rows.sort(key=lambda r: r["t"]); half = len(rows) // 2; old, new = rows[:half], rows[half:]
V = [f"{a}{x}" for x in (30, 60, 90) for a in ("close", "be")]
def perday(rs, k): d = {}; [d.__setitem__(r["day"], d.get(r["day"], 0) + r[k] * LEV * 100) for r in rs]; return d
def summ(rs, k):
    days = sorted({r["day"] for r in rs}); return sum(r[k] for r in rs) * LEV * 100 / len(days)
print(f"    older half {old[0]['day']}..{old[-1]['day']} ({len(old)} trades), newer half {new[0]['day']}..{new[-1]['day']} ({len(new)} trades)")
print("    % on margin per day (x20 lev, before fees):   older   newer")
for k in ["base"] + V: print(f"      {k:8s} {summ(old, k):+8.1f} {summ(new, k):+8.1f}")
best = max(V, key=lambda k: summ(old, k)); print(f"    picked on older half: {best}")
rng = np.random.default_rng(7); days = sorted({r["day"] for r in new})
g = {d: 0.0 for d in days}
for r in new: g[r["day"]] += (r[best] - r["base"]) * LEV * 100
gv = np.array([g[d] for d in days]); bs = [rng.choice(gv, len(gv)).mean() for _ in range(5000)]
lost = sum(1 for r in new if r["bhow"] == "target" and r[best] < r["base"] - 1e-12)
cut_losers = sum(1 for r in new if r["base"] < 0 and r[best] > r["base"])
print(f"    NEWER HALF: gain {gv.mean():+.1f} %-of-margin per day, 90% lower bound {np.percentile(bs, 10):+.1f}; target hits lost {lost}, losers improved {cut_losers}")
pa = gv.mean() > 0 and np.percentile(bs, 10) > 0
print("    VERDICT (a):", "PASS" if pa else "FAIL")
for k in V:
    lst = sum(1 for r in rows if r["bhow"] == "target" and r[k] < r["base"] - 1e-12)
    print(f"      all trades {k:8s}: gain/trade {np.mean([r[k]-r['base'] for r in rows])*LEV*100:+.2f}%  target hits lost {lst}")

# (b) state gate
print("\n(b) state gate, walk-forward")
from collections import defaultdict
by = defaultdict(list)
for r in rows: by[r["regime"]].append(r)
for k, v in by.items():
    w = sum(1 for r in v if r["base"] > 0); print(f"    {k:10s} n {len(v):3d} won {w:3d} ({w/len(v):.0%}) be {np.mean([r['be'] or .8 for r in v]):.2f}  sum {sum(r['base'] for r in v)*LEV*100:+.0f}% margin")
for RULE in ("be", "mean<0 (post-hoc diagnostic)"):
  print("    rule:", RULE)
  days = sorted({r["day"] for r in rows}); kept = []  ; skipped = []
  for d in days:
      past = [r for r in rows if r["day"] < d]; today = [r for r in rows if r["day"] == d]
      for r in today:
          pr = [x for x in past if x["regime"] == r["regime"]]
          off = len(pr) >= 8 and (np.mean([x["base"] > 0 for x in pr]) < np.mean([x["be"] or .8 for x in pr]) if RULE == "be" else np.mean([x["base"] for x in pr]) < 0)
          (skipped if off else kept).append(r)
  first = min([r["day"] for r in skipped] or [days[-1]])
  jd = [d for d in days if d >= first]; h2 = len(jd) // 2
  for nm, dd in (("judged first half", jd[:h2]), ("judged second half", jd[h2:])):
      allr = [r for r in rows if r["day"] in dd]; sk = [r for r in skipped if r["day"] in dd]
      u = sum(r["base"] for r in allr) * LEV * 100 / max(1, len(dd)); gd = u - sum(r["base"] for r in sk) * LEV * 100 / max(1, len(dd))
      print(f"    {nm} ({dd[0] if dd else '-'}..{dd[-1] if dd else '-'}, {len(dd)} days): ungated {u:+.1f}/day  gated {gd:+.1f}/day; skipped {len(sk)} trades "
            f"({sum(1 for r in sk if r['base']>0)} winners, {sum(1 for r in sk if r['base']<=0)} losers); trades/day {len(allr)/max(1,len(dd)):.1f} -> {(len(allr)-len(sk))/max(1,len(dd)):.1f}")
json.dump(rows, open(os.path.join(W, "job1ab_rows.json"), "w"))
