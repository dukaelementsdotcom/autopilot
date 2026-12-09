"""Past-year test of orb-long / donchian-long with the live code's own signal functions. Entry at the decision hour's open,
stop first when stop and target sit in the same bar, costs 0.35% round trip. Also the mirror-image shorts and no-trend-filter variants."""
import json, glob, os, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/claude/autopilot")
from rm import longs as LG
H, DAY = 3600, 86400; COST = 0.0035
def load(c):
    d = json.load(open(f"/tmp/okx/{c}.json")); k = sorted(int(x) for x in d)
    a = np.array([d[str(x)] for x in k]); T = np.array(k) // 1000
    return T, a[:, 0], a[:, 1], a[:, 2], a[:, 3]
coins = [os.path.basename(f)[:-5] for f in glob.glob("/tmp/okx/*.json") if len(json.load(open(f))) > 5000]
data = {c: load(c) for c in coins}
def daily(T, Cc, j):
    m = T[:j]; d = pd.Series(Cc[:j], index=m // DAY).groupby(level=0).last()
    return d.iloc[:-1]
def trend_ok(dc, btc, side):
    if len(dc) < 50 or len(btc) < 20: return False
    s20, s50 = dc.iloc[-20:].mean(), dc.iloc[-50:].mean(); b20 = btc.iloc[-20:].mean()
    return (dc.iloc[-1] > s20 > s50 and btc.iloc[-1] > b20) if side > 0 else (dc.iloc[-1] < s20 < s50 and btc.iloc[-1] < b20)
def run(kind, side=1, filt=True):
    out = []; bT, bO, bH, bL, bC = data["BTC"]
    bd = pd.Series(bC, index=bT // DAY).groupby(level=0).last()
    for c, (T, O, Hh, Ll, Cc) in data.items():
        dd = pd.Series(Cc, index=T // DAY).groupby(level=0).last()
        busy = -1; lastday = -1
        # mirror for shorts: flip prices
        if side < 0: Hs, Ls, Cs, Os = -Ll, -Hh, -Cc, -O
        else: Hs, Ls, Cs, Os = Hh, Ll, Cc, O
        for j in range(60 * 24, len(T) - 1):
            if j <= busy or T[j] // DAY == lastday: continue
            if kind == "orb":
                sig = LG.orb_signal(T, Hs, Ls, Cs, j)
                if not sig: continue
                _, hi, lo = sig
            else:
                sig = LG.donchian_signal(Hs, Ls, Cs, j)
                if not sig: continue
                hi, lo = sig
            day = T[j] // DAY
            if filt:
                dc = dd.loc[:day - 1]; bb = bd.loc[:day - 1]
                if not trend_ok(dc, bb, side): continue
            px = Os[j]
            if px <= hi: continue
            stop = lo - abs(lo) * 0.002 if side > 0 else lo - abs(lo) * 0.002
            stp = (px - stop) / abs(px)
            if not (0.004 <= stp <= 0.04): continue
            tgt = px + abs(px) * min(2 * stp, 0.08); hold = 12 if kind == "orb" else 48; r = None
            for k in range(j, min(j + hold, len(T))):
                if Ls[k] <= stop: r = (stop - px) / abs(px); break
                if Hs[k] >= tgt: r = (tgt - px) / abs(px); break
            if r is None: k = min(j + hold, len(T)) - 1; r = (Cs[k] - px) / abs(px)
            out.append((int(T[j]), c, r - COST, stp)); busy = k; lastday = day
    return pd.DataFrame(out, columns=["t", "coin", "r", "stp"])
def summ(df):
    if not len(df): return "no trades"
    r = df.r.values; half = df.t.median()
    a, b = df[df.t <= half].r, df[df.t > half].r
    ts = r.mean() / (r.std() / np.sqrt(len(r))) if len(r) > 2 else 0
    return f"{len(r):5d} trades  avg {r.mean()*100:+.3f}%  win {np.mean(r>0)*100:4.1f}%  t {ts:+.2f}  | 1st half {a.mean()*100:+.3f}% ({len(a)})  2nd half {b.mean()*100:+.3f}% ({len(b)})"
res = {}
for kind in ("orb", "donchian"):
    for side, nm in ((1, "long"), (-1, "short")):
        for filt in (True, False):
            k = f"{kind}-{nm}{'' if filt else ' (no trend filter)'}"; df = run(kind, side, filt); res[k] = summ(df); print(f"{k:34s}", res[k], flush=True)
