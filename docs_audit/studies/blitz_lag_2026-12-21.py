"""Does Blitz's ~70-min lag cost edge?  Each Blitz trade replayed twice on 1-min prices with the same target %/stop %/holding length:
A = entry at the open of the call's hour t (the moment the Arbiter's odds and labels refer to), B = the real fill (as Blitz did).
Pre-registered read: B worse than A by a clear margin in BOTH halves -> the lag costs edge (diagnostic only; any fix goes through Needs you)."""
import json, numpy as np, os, time
K = '../k1m'; T = json.load(open('blitz_trades.json'))
def kl(c, t0, t1):
    a = []
    for d in sorted({time.strftime('%Y-%m-%d', time.gmtime(x)) for x in range(int(t0) - 86400, int(t1) + 86400, 3600)}):
        f = f"{K}/{c}_{d}.npy"
        if os.path.exists(f): a.append(np.load(f))
    a = np.concatenate(a); return a[(a[:, 0] >= t0) & (a[:, 0] < t1)]
def run(a, sd, e, tgp, stp):
    tg = e * (1 + sd * tgp); st = e * (1 - sd * stp)
    for r in a:
        if (sd < 0 and r[2] >= st) or (sd > 0 and r[3] <= st): return -stp, 'stop'
        if (sd < 0 and r[3] <= tg) or (sd > 0 and r[2] >= tg): return tgp, 'target'
    return sd * (a[-1, 4] / e - 1), 'time'
res = []
for o in T:
    sd = -1 if o['side'] == 'SHORT' else 1; ft = o['ft'] or o['t'] + 3600; dl = o['t'] + (o['mh'] or 6) * 3600; L = dl - ft
    stp = o['stopPct'] or abs(o['stop'] / o['entry'] - 1); tgp = o['tgt'] or 0.01125
    a = kl(o['coin'], o['t'], dl + 3600)
    sc = 10 ** round(np.log10(o['entry'] / a[0, 1])); a[:, 1:5] *= sc
    A = run(a[(a[:, 0] >= o['t']) & (a[:, 0] < o['t'] + L)], sd, a[0, 1], tgp, stp)
    b = a[(a[:, 0] >= ft - 59) & (a[:, 0] < dl)]
    B = run(b, sd, o['entry'], tgp, stp)
    res.append((o['t'], A[0], B[0], A[1] == 'target', B[1] == 'target'))
r = np.array(res, float); h = len(r) // 2
for nm, x in (('all', r), ('older', r[:h]), ('newer', r[h:])):
    print(f"{nm:6s} n {len(x)}: entry at hour open: target hit {x[:,3].mean():.0%}, {x[:,1].mean()*2000:+.1f}% margin/trade | real fill: target hit {x[:,4].mean():.0%}, {x[:,2].mean()*2000:+.1f}% margin/trade")
