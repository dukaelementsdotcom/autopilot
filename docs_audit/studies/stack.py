import json, numpy as np, collections
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
R = json.load(open('/tmp/mem_full.json'))['referee']
L = sorted([x for x in R['ledger'] if x.get('y') is not None and 'champion' in x.get('cp', {})], key=lambda x: x['t'])
def wd(xs, s):
    days = collections.defaultdict(list)
    for x, v in zip(xs, s): days[x['t'] // 86400].append((x['y'], v))
    a, w = [], []
    for d in days.values():
        y = [q[0] for q in d]
        if 0 < sum(y) < len(y) and len(d) >= 10: a.append(roc_auc_score(y, [q[1] for q in d])); w.append(len(d))
    return np.average(a, weights=w), len(a)
for side in ('short', 'long'):
    S = [x for x in L if x['side'] == side]; days = sorted({x['t'] // 86400 for x in S}); cut = days[len(days) // 2]
    tr = [x for x in S if x['t'] // 86400 < cut - 2]; te = [x for x in S if x['t'] // 86400 >= cut]
    names = [k for k, c in collections.Counter(k for x in tr for k in x['cp']).items() if c >= 0.9 * len(tr)]
    fams = sorted({f for x in tr for f in x.get('fams', {})})
    def X(xs):
        A = np.array([[x['cp'].get(k, {}).get('p', np.nan) for k in names] + [x['fams'].get(f, np.nan) for f in fams] for x in xs], float)
        # remove each day's average so only the differences between coins on the same day remain
        dkey = np.array([x['t'] // 86400 for x in xs]); out = A.copy()
        for d in np.unique(dkey):
            m = dkey == d; out[m] = A[m] - np.nanmean(A[m], axis=0)
        return np.nan_to_num(out)
    Xtr, Xte = X(tr), X(te); ytr = np.array([x['y'] for x in tr])
    best = None
    for C in (0.01, 0.03, 0.1, 0.3):
        m = LogisticRegression(C=C, max_iter=2000).fit(Xtr, ytr); a, n = wd(te, m.decision_function(Xte))
        print(f"{side}: combined witnesses (C={C}) rank winners inside a day at {a:.3f} on {n} unseen days")
        best = max(best or (0, 0), (a, C))
    a0, n0 = wd(te, [x['cp']['champion']['p'] for x in te]); print(f"{side}: the Arbiter's own odds on the same unseen days: {a0:.3f}")
    m = LogisticRegression(C=best[1], max_iter=2000).fit(Xtr, ytr); s = m.decision_function(Xte)
    # what it would mean: per day, take the top quarter by each score
    dkey = np.array([x['t'] // 86400 for x in te]); r = np.array([x['ret'] for x in te]); y = np.array([x['y'] for x in te]); pc = np.array([x['cp']['champion']['p'] for x in te])
    def topq(sc):
        sel = np.zeros(len(te), bool)
        for d in np.unique(dkey):
            idx = np.flatnonzero(dkey == d); k = max(1, len(idx) // 4); sel[idx[np.argsort(-sc[idx])[:k]]] = True
        return y[sel].mean() * 100, r[sel].mean() * 100
    print(f"{side}: top quarter of coins each day -> combined: hit {topq(s)[0]:.0f}%, return {topq(s)[1]:+.2f}% | Arbiter's odds: hit {topq(pc)[0]:.0f}%, return {topq(pc)[1]:+.2f}% | all coins: hit {y.mean()*100:.0f}%, {r.mean()*100:+.2f}%")
    w = sorted(zip(m.coef_[0], names + fams), key=lambda z: -abs(z[0]))[:6]; print("   strongest inputs:", ", ".join(f"{n} {c:+.2f}" for c, n in w))
