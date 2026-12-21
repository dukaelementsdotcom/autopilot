"""LONGER HOLD (JOB 1 extra, Dec 21). Blitz's losers are mostly session time-limit exits, while the Arbiter's odds are for +2% before the stop
within 48 h. PRE-REGISTERED: replay Blitz's trades from the real fill with the same target (+1.125%) and stop, holding limit = Blitz's session
limit (base) or 12 / 24 / 48 h from the fill. Blitz holds ONE trade at a time, so a trade is only taken if the previous (variant) trade is
closed at its fill time (conservative: calls Blitz might have taken instead are not added). Pick the limit on the older half (profit per day),
judge on the newer half: PASS = more profit per day than base AND day-block bootstrap 10% low bound of the per-day gain > 0, and the newer
target hits per day not lower than base."""
import json, numpy as np, os, time
K = '../k1m'; T = sorted(json.load(open('blitz_trades.json')), key=lambda o: o['t'])
def kl(c, t0, t1):
    a = []
    for d in sorted({time.strftime('%Y-%m-%d', time.gmtime(x)) for x in range(int(t0) - 86400, int(t1) + 86400, 3600)}):
        f = f"{K}/{c}_{d}.npy"
        if os.path.exists(f): a.append(np.load(f))
    a = np.concatenate(a); return a[(a[:, 0] >= t0) & (a[:, 0] < t1)]
def run(a, sd, e, tgp, stp):
    tg = e * (1 + sd * tgp); st = e * (1 - sd * stp)
    for r in a:
        if (sd < 0 and r[2] >= st) or (sd > 0 and r[3] <= st): return -stp, r[0] + 60, 0
        if (sd < 0 and r[3] <= tg) or (sd > 0 and r[2] >= tg): return tgp, r[0] + 60, 1
    return sd * (a[-1, 4] / e - 1), a[-1, 0] + 60, 0
V = {'base': None, '12h': 12, '24h': 24, '48h': 48}; R = {}
for v, hh in V.items():
    busy = 0; out = []
    for o in T:
        ft = o['ft'] or o['t'] + 3600
        if ft < busy: continue
        sd = -1 if o['side'] == 'SHORT' else 1; dl = o['t'] + (o['mh'] or 6) * 3600 if hh is None else ft + hh * 3600
        stp = o['stopPct'] or abs(o['stop'] / o['entry'] - 1)
        a = kl(o['coin'], ft - 59, dl); sc = 10 ** round(np.log10(o['entry'] / a[0, 1])); a[:, 1:5] *= sc
        ret, te, hit = run(a, sd, o['entry'], o['tgt'] or 0.01125, stp); busy = te
        out.append((time.strftime('%Y-%m-%d', time.gmtime(o['t'])), ret * 2000, hit))     # % on margin at 20x
    R[v] = out
days = sorted({time.strftime('%Y-%m-%d', time.gmtime(o['t'])) for o in T}); h = len(days) // 2; OD, ND = set(days[:h]), set(days[h:])
def pdy(v, D): x = [r for r in R[v] if r[0] in D]; return sum(r[1] for r in x) / len(D), sum(r[2] for r in x) / len(D), len(x) / len(D)
for v in V: print(v, 'older %+.1f%%/day hits %.2f/day trades %.2f/day | newer %+.1f%%/day hits %.2f/day trades %.2f/day' % (*pdy(v, OD), *pdy(v, ND)))
best = max([v for v in V if v != 'base'], key=lambda v: pdy(v, OD)[0])
g = np.array([sum(r[1] for r in R[best] if r[0] == d) - sum(r[1] for r in R['base'] if r[0] == d) for d in sorted(ND)])
rng = np.random.default_rng(7); lo = np.percentile([rng.choice(g, len(g)).mean() for _ in range(5000)], 10)
ok = g.mean() > 0 and lo > 0 and pdy(best, ND)[1] >= pdy('base', ND)[1]
print(f'PICK {best}: newer gain {g.mean():+.1f}%/day, 10% low {lo:+.1f} -> {"PASS" if ok else "FAIL"}')
