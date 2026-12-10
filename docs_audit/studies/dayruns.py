import json, numpy as np, collections, glob
R = json.load(open('/tmp/mem_full.json'))['referee']
L = [x for x in R['ledger'] if x.get('y') is not None]
for side in ('short', 'long'):
    d = collections.defaultdict(list)
    for x in L:
        if x['side'] == side: d[x['t'] // 86400].append(x['y'])
    ks = sorted(d); h = np.array([np.mean(d[k]) for k in ks])
    for lag in (2, 3):
        prev = np.array([np.mean(h[max(0, i - lag - 2):i - lag + 1]) if i - lag >= 0 else np.nan for i in range(len(h))])
        m = np.isfinite(prev); print(f"Arbiter record, {side}: day hit rate vs the 3 days ending {lag} days before: corr {np.corrcoef(prev[m], h[m])[0,1]:+.2f} ({m.sum()} days)")
# a full year of prices: the daily share of shorts (and longs) reaching +2% before a 4% stop within 48h, 23 coins
H = 3600
def load(f):
    dd = json.load(open(f));
    if len(dd) < 5000: return None
    k = sorted(int(x) for x in dd); a = np.array([dd[str(x)] for x in k]); return np.array(k) // 1000, a
res = {1: collections.defaultdict(list), -1: collections.defaultdict(list)}
for f in glob.glob('/tmp/okx/*.json'):
    r = load(f)
    if r is None: continue
    T, a = r; O, Hh, Ll = a[:, 0], a[:, 1], a[:, 2]
    for i in range(0, len(T) - 49, 3):
        e = O[i]
        for sd in (1, -1):
            tg, st = e * (1 + sd * 0.02), e * (1 - sd * 0.04); y = 0
            for j in range(i, i + 48):
                if (sd > 0 and Ll[j] <= st) or (sd < 0 and Hh[j] >= st): break
                if (sd > 0 and Hh[j] >= tg) or (sd < 0 and Ll[j] <= tg): y = 1; break
            res[sd][T[i] // 86400].append(y)
for sd, lab in ((-1, 'short'), (1, 'long')):
    ks = sorted(res[sd]); h = np.array([np.mean(res[sd][k]) for k in ks])
    print(f"\nprices, 1 year, {lab}: daily share reaching +2% before the stop: mean {h.mean()*100:.0f}%, from {np.percentile(h,10)*100:.0f}% to {np.percentile(h,90)*100:.0f}% (10th-90th)")
    for lag in (2, 3, 5):
        for win in (1, 3, 7):
            prev = np.array([np.mean(h[i - lag - win + 1:i - lag + 1]) if i - lag - win + 1 >= 0 else np.nan for i in range(len(h))])
            m = np.isfinite(prev); c = np.corrcoef(prev[m], h[m])[0, 1]
            # trading value: only trade on days whose recent window was above its median
            good = m & (prev > np.nanmedian(prev)); bad = m & (prev <= np.nanmedian(prev))
            print(f"   last {win} day(s) known {lag} days later: corr {c:+.2f} | days after a good window {h[good].mean()*100:.0f}% vs after a bad one {h[bad].mean()*100:.0f}%")
