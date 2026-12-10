import json, numpy as np, glob, collections
from sklearn.linear_model import Ridge
H = 3600; D = 86400
coins = {}
for f in glob.glob('/tmp/okx/*.json'):
    dd = json.load(open(f))
    if len(dd) < 5000: continue
    k = sorted(int(x) for x in dd); a = np.array([dd[str(x)] for x in k]); coins[f.split('/')[-1][:-5]] = (np.array(k) // 1000, a)
# daily outcome: share of shorts (every 3h, all coins) reaching +2% before a 4% stop in 48h, by the day of entry
out = {1: collections.defaultdict(list), -1: collections.defaultdict(list)}
closes = collections.defaultdict(dict)
for c, (T, a) in coins.items():
    O, Hh, Ll, C = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    for i in range(len(T)):
        if T[i] % D == D - H: closes[c][T[i] // D] = C[i]
    for i in range(0, len(T) - 49, 3):
        e = O[i]
        for sd in (1, -1):
            tg, st = e * (1 + sd * .02), e * (1 - sd * .04); y = 0
            for j in range(i, i + 48):
                if (sd > 0 and Ll[j] <= st) or (sd < 0 and Hh[j] >= st): break
                if (sd > 0 and Hh[j] >= tg) or (sd < 0 and Ll[j] <= tg): y = 1; break
            out[sd][T[i] // D].append(y)
days = sorted(set(out[-1]) & set(closes["BTC"]))
def feat(d):
    b = closes["BTC"]; g = lambda k: b.get(d - k)
    if any(g(k) is None for k in range(0, 21)): return None
    r1, r7 = g(1) and g(1) / g(2) - 1, g(1) / g(8) - 1          # known at the start of day d: closes up to d-1
    vol = np.std([np.log(g(k) / g(k + 1)) for k in range(1, 15)])
    above = np.mean([closes[c].get(d - 1, np.nan) > np.nanmean([closes[c].get(d - k, np.nan) for k in range(1, 21)]) for c in coins if c != "BTC"])
    rets = [closes[c].get(d - 1, np.nan) / closes[c].get(d - 8, np.nan) - 1 for c in coins]; disp = np.nanstd(rets)
    return [r1, r7, vol, above, disp]
rows = [(d, feat(d)) for d in days]; rows = [(d, f) for d, f in rows if f is not None]
X = np.array([f for _, f in rows]); dd = [d for d, _ in rows]
for sd, lab in ((-1, "short"), (1, "long")):
    y = np.array([np.mean(out[sd][d]) for d in dd]); pred = np.full(len(y), np.nan)
    for i in range(120, len(y)):                                      # walk forward: train on days up to i-3 (outcomes take 2 days)
        m = Ridge(alpha=1.0).fit(X[:i - 2], y[:i - 2]); pred[i] = m.predict(X[i:i + 1])[0]
    k = np.isfinite(pred); c = np.corrcoef(pred[k], y[k])[0, 1]
    hi = k & (pred > np.nanmedian(pred)); lo = k & (pred <= np.nanmedian(pred))
    print(f"{lab}: {k.sum()} unseen days: corr(forecast, real) {c:+.2f} | days forecast good {y[hi].mean()*100:.0f}% vs forecast bad {y[lo].mean()*100:.0f}% (all {y[k].mean()*100:.0f}%)")
    q = k & (pred >= np.nanpercentile(pred[k], 75)); print(f"   best quarter of forecast days: {y[q].mean()*100:.0f}% of trades reach the target first")
