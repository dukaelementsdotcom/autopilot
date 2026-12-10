import json, numpy as np, collections
from sklearn.metrics import roc_auc_score
R = json.load(open('/tmp/mem_full.json'))['referee']
L = [x for x in R['ledger'] if x.get('y') is not None and 'champion' in x.get('cp', {})]
def wd_auc(xs, f):
    days = collections.defaultdict(list)
    for x in xs:
        v = f(x)
        if v is not None and np.isfinite(v): days[x['t'] // 86400].append((x['y'], v))
    a, w = [], []
    for d in days.values():
        y = [q[0] for q in d]
        if 0 < sum(y) < len(y) and len(d) >= 10: a.append(roc_auc_score(y, [q[1] for q in d])); w.append(len(d))
    return (np.average(a, weights=w), len(a)) if a else (np.nan, 0)
for side in ('short', 'long'):
    S = [x for x in L if x['side'] == side]
    print(f"\n===== {side}: {len(S)} scored calls, {len({x['t']//86400 for x in S})} days, target-first rate {np.mean([x['y'] for x in S])*100:.0f}%")
    # 1) day level: does the Arbiter know which days are good?
    days = collections.defaultdict(list)
    for x in S: days[x['t'] // 86400].append(x)
    dy = np.array([np.mean([x['y'] for x in v]) for v in days.values()]); dp = np.array([np.mean([x['cp']['champion']['p'] for x in v]) for v in days.values()])
    print(f"  DAYS: hit rate per day ranges {dy.min()*100:.0f}%-{dy.max()*100:.0f}% (spread {dy.std()*100:.0f} pts); corr(Arbiter's average odds that day, real hit rate) = {np.corrcoef(dp, dy)[0,1]:+.2f}")
    # 2) coin level inside a day
    a, n = wd_auc(S, lambda x: x['cp']['champion']['p']); print(f"  COINS within a day: Arbiter's odds rank winners at {a:.3f} (0.5 = coin flip) over {n} days")
    # 3) each evidence family, inside a day
    fams = sorted({f for x in S for f in x.get('fams', {})}); out = []
    for f in fams:
        a, n = wd_auc(S, lambda x, f=f: x['fams'].get(f)); out.append((a, f, n))
    print("  evidence families, ranking inside a day:", ", ".join(f"{f} {a:.2f}" for a, f, n in sorted(out, reverse=True) if n >= 8))
    # 4) every other judge / witness
    names = collections.Counter(k for x in S for k in x['cp']); out = []
    for k, c in names.items():
        if c < 500: continue
        a, n = wd_auc(S, lambda x, k=k: x['cp'].get(k, {}).get('p'))
        out.append((a, k, n, c))
    out.sort(reverse=True)
    print("  judges/witnesses, ranking inside a day (best 8):", ", ".join(f"{k} {a:.2f}" for a, k, n, c in out[:8]))
    print("  ... worst 4:", ", ".join(f"{k} {a:.2f}" for a, k, n, c in out[-4:]))
    # 5) calibration
    p = np.array([x['cp']['champion']['p'] for x in S]); y = np.array([x['y'] for x in S])
    for lo, hi in ((0, .6), (.6, .7), (.7, .8), (.8, 1.01)):
        m = (p >= lo) & (p < hi)
        if m.sum() >= 30: print(f"  odds {lo*100:.0f}-{min(hi,1)*100:.0f}%: {m.sum():5d} calls, predicted {p[m].mean()*100:.0f}%, real {y[m].mean()*100:.0f}%")
