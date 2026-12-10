"""Trend ignition: does a sudden move WITH a volume surge and agreeing aggressive order flow keep going? 1y of 1-minute data.
Settings chosen on the first 6 months only; judged on the last 6 months (never seen while choosing)."""
import numpy as np, itertools, json, sys
COSTS = (0.0015, 0.0025)
def prep(A):
    t, o, h, l, c, v, tb = A.T; lr = np.diff(np.log(c), prepend=np.log(c[0]))
    def roll_mean(x, w):
        cs = np.cumsum(np.insert(x, 0, 0.0)); out = np.full(len(x), np.nan); out[w:] = (cs[w:-1] - cs[:-w - 1]) / w; return out   # mean of the w values BEFORE each minute
    sd1 = np.sqrt(np.maximum(roll_mean(lr ** 2, 1440) - roll_mean(lr, 1440) ** 2, 1e-12)); vbar = roll_mean(v, 1440)
    return dict(t=t, o=o, c=c, v=v, tb=tb, lr=lr, sd1=sd1, vbar=vbar)
def signals(D, N, zk, vk, f):
    c, v, tb = D["c"], D["v"], D["tb"]
    cs_v = np.cumsum(np.insert(v, 0, 0.0)); cs_tb = np.cumsum(np.insert(tb, 0, 0.0))
    idx = np.arange(len(c)); ok = idx >= 1440 + N
    mv = np.full(len(c), np.nan); mv[N:] = np.log(c[N:] / c[:-N])
    z = mv / (D["sd1"] * np.sqrt(N))
    vsum = np.zeros(len(c)); vsum[N:] = cs_v[N + 1:] - cs_v[1:-N] if False else (cs_v[idx[N:] + 1] - cs_v[idx[N:] + 1 - N])
    tbs = np.zeros(len(c)); tbs[N:] = cs_tb[idx[N:] + 1] - cs_tb[idx[N:] + 1 - N]
    vr = vsum / (N * D["vbar"]); fl = np.where(vsum > 0, tbs / np.maximum(vsum, 1e-12), 0.5)
    up = ok & (z >= zk) & (vr >= vk) & (fl >= 0.5 + f); dn = ok & (z <= -zk) & (vr >= vk) & (fl <= 0.5 - f)
    return up, dn
def trades(D, up, dn, H, lo, hi, cool=60):
    o, c = D["o"], D["c"]; out = []; nxt = -1
    cand = np.flatnonzero((up | dn)); cand = cand[(cand >= lo) & (cand < hi - H - 2)]
    for i in cand:
        if i < nxt: continue
        sd = 1 if up[i] else -1; e = o[i + 1]; x = c[i + H]
        out.append(sd * (x / e - 1)); nxt = i + H
    return np.array(out)
def tstat(r): return r.mean() / (r.std() / np.sqrt(len(r))) if len(r) > 5 and r.std() > 0 else 0
coins = {s: prep(np.load(f"/tmp/ig/{s}.npy")) for s in sys.argv[1:]}
grid = list(itertools.product((5, 15, 30), (3, 4, 5, 6), (1.5, 2.5, 4), (0.0, 0.05, 0.1), (15, 60, 240)))
rows = []
for (N, zk, vk, f, H) in grid:
    tr, te = [], []
    for s, D in coins.items():
        n = len(D["c"]); mid = n // 2; up, dn = signals(D, N, zk, vk, f)
        tr.append(trades(D, up, dn, H, 0, mid)); te.append(trades(D, up, dn, H, mid, n))
    tr, te = np.concatenate(tr), np.concatenate(te)
    rows.append(dict(N=N, z=zk, vol=vk, flow=f, H=H, n_tr=len(tr), tr=tr.mean() if len(tr) else np.nan, t_tr=tstat(tr), n_te=len(te), te=te.mean() if len(te) else np.nan, t_te=tstat(te)))
R = [r for r in rows if r["n_tr"] >= 40]
R.sort(key=lambda r: -r["t_tr"])
print(f"{len(grid)} settings; {len(R)} with 40+ trades in the first 6 months. Gross move per trade (before costs), BTC+ETH:")
print("  N  z  vol flow  hold | first 6 months: trades  avg   t  | LAST 6 months (unseen): trades  avg    t   after 0.15% / 0.25% costs")
for r in R[:12]:
    print(f"{r['N']:3d} {r['z']:2.0f} {r['vol']:4.1f} {r['flow']:4.2f} {r['H']:4d} | {r['n_tr']:5d} {r['tr']*100:+.3f}% {r['t_tr']:+5.1f} | {r['n_te']:5d} {r['te']*100:+.3f}% {r['t_te']:+5.1f}   {(r['te']-COSTS[0])*100:+.3f}% / {(r['te']-COSTS[1])*100:+.3f}%")
# the effect of the order-flow confirmation: same settings with and without it
print("\nOrder-flow confirmation, unseen 6 months, average over all settings with 40+ trades:")
for f in (0.0, 0.05, 0.1):
    g = [r for r in rows if r["flow"] == f and r["n_te"] >= 40]
    print(f"  flow agreement >= {0.5+f:.2f}: {len(g)} settings, gross per trade {np.mean([r['te'] for r in g])*100:+.3f}%, share of settings positive after 0.15% costs {np.mean([r['te'] > COSTS[0] for r in g])*100:.0f}%")
print("\nFading instead (the opposite trade), best 5 on the first half judged on the second:")
R2 = sorted([r for r in rows if r["n_tr"] >= 40], key=lambda r: r["t_tr"])[:5]
for r in R2: print(f"  {r['N']} {r['z']} {r['vol']} {r['flow']} {r['H']}: unseen fade {-r['te']*100:+.3f}% gross ({r['n_te']} trades)")
json.dump(rows, open("/tmp/ig/rows.json", "w"))
