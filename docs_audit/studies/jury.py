import json, numpy as np, collections
R = json.load(open('/tmp/mem_full.json'))['referee']
L = [x for x in R['ledger'] if x.get('y') is not None and all(k in x.get('cp', {}) for k in ('champion', 'online-fast', 'online-slow'))]
print("scored calls with all three judges:", len(L), "| sides", collections.Counter(x['side'] for x in L))
def boot(xs, key, n=2000, seed=0):
    """mean with a day-block bootstrap 90% interval (calls in the same day move together)"""
    days = collections.defaultdict(list)
    for x in xs: days[x['t'] // 86400].append(key(x))
    D = list(days.values()); rng = np.random.default_rng(seed); m = np.mean([v for d in D for v in d])
    bs = [np.mean([v for i in rng.integers(0, len(D), len(D)) for v in D[i]]) for _ in range(n)]
    return m, np.percentile(bs, 5), np.percentile(bs, 95), len(D)
for side in ('short', 'long'):
    S = [x for x in L if x['side'] == side]
    if len(S) < 50: continue
    print(f"\n== {side}: {len(S)} calls")
    def votes(x): return sum(x['cp'][k]['p'] >= x['be'] for k in ('champion', 'online-fast', 'online-slow'))
    for v in (3, 2, 1, 0):
        G = [x for x in S if votes(x) == v]
        if len(G) < 20: print(f"  {v} of 3 above break-even: {len(G)} calls"); continue
        h = boot(G, lambda x: x['y']); r = boot(G, lambda x: x['ret'] * 100)
        print(f"  {v} of 3 above break-even: {len(G):4d} calls  target first {h[0]*100:5.1f}% [{h[1]*100:4.1f}-{h[2]*100:4.1f}]  avg return {r[0]:+.3f}% [{r[1]:+.3f} {r[2]:+.3f}]  days {h[3]}")
    T = [x for x in S if x['cp']['champion']['p'] >= x['need']]
    print(f"  calls the main Arbiter would trade (odds >= its bar): {len(T)}")
    for lab, G in (("others agree (both above break-even)", [x for x in T if votes(x) == 3]), ("others split or against", [x for x in T if votes(x) < 3])):
        if len(G) >= 10:
            h = boot(G, lambda x: x['y']); r = boot(G, lambda x: x['ret'] * 100)
            print(f"    {lab:38s} {len(G):4d}  target first {h[0]*100:5.1f}% [{h[1]*100:4.1f}-{h[2]*100:4.1f}]  avg return {r[0]:+.3f}% [{r[1]:+.3f} {r[2]:+.3f}]")
        else: print(f"    {lab}: {len(G)}")
