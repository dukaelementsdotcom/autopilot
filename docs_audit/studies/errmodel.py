import json, numpy as np, collections
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.metrics import roc_auc_score
R = json.load(open('/tmp/mem_full.json'))['referee']
L = sorted([x for x in R['ledger'] if x.get('y') is not None and all(k in x.get('cp', {}) for k in ('champion','online-fast','online-slow'))], key=lambda x: x['t'])
FAMS = sorted({f for x in L for f in x['fams']})
REG = sorted({str(x.get('reg')) for x in L})
def feats(x):
    h = (x['t'] // 3600) % 24
    return [x['cp']['champion']['p'] - x['be'], x['prob'] - x['be'], x['stop'], x['nfor'], x['nag'], float(bool(x.get('unf'))), h, (x['t'] // 86400 + 4) % 7,
            REG.index(str(x.get('reg'))), x['cp']['online-fast']['p'] - x['be'], x['cp']['online-slow']['p'] - x['be']] + [x['fams'].get(f, np.nan) - x['base'] for f in FAMS]
def within_day_auc(xs, score):
    """ranking skill inside each day (removes 'the whole market fell that day')"""
    days = collections.defaultdict(list)
    for x, s in zip(xs, score): days[x['t'] // 86400].append((x['y'], s))
    a, w = [], []
    for d in days.values():
        y = [v[0] for v in d]
        if 0 < sum(y) < len(y): a.append(roc_auc_score(y, [v[1] for v in d])); w.append(len(d))
    return np.average(a, weights=w) if a else np.nan, len(a)
for side in ('short', 'long'):
    S = [x for x in L if x['side'] == side]; days = sorted({x['t'] // 86400 for x in S}); cut = days[len(days) // 2]
    tr = [x for x in S if x['t'] // 86400 < cut]; te = [x for x in S if x['t'] // 86400 >= cut]
    # the outcome (48h) of the last training calls overlaps the test: drop 2 days of training at the boundary
    tr = [x for x in tr if x['t'] < cut * 86400 - 2 * 86400]
    Xtr = np.array([feats(x) for x in tr]); ytr = np.array([x['y'] for x in tr]); Xte = np.array([feats(x) for x in te]); yte = np.array([x['y'] for x in te])
    m = HGB(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=40, random_state=0).fit(Xtr, ytr)
    pm = m.predict_proba(Xte)[:, 1]; pc = np.array([x['cp']['champion']['p'] for x in te])
    print(f"== {side}: train {len(tr)} calls ({len(ytr) and ytr.mean()*100:.0f}% hit), test {len(te)} calls ({yte.mean()*100:.0f}% hit), test days {len({x['t']//86400 for x in te})}")
    for lab, s in (("Arbiter's own odds", pc), ("error model", pm)):
        a, nd = within_day_auc(te, s); print(f"   {lab:18s} ranking within each day (0.5 = no skill): {a:.3f} over {nd} days | overall {roc_auc_score(yte, s) if 0<yte.sum()<len(yte) else float('nan'):.3f}")
    q = np.quantile(pm, 0.25); veto = pm <= q
    r = np.array([x['ret'] for x in te]) * 100
    print(f"   veto the model's worst 25%: vetoed calls avg return {r[veto].mean():+.3f}% hit {yte[veto].mean()*100:.0f}% | kept {r[~veto].mean():+.3f}% hit {yte[~veto].mean()*100:.0f}%")
