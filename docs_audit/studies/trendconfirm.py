import json, numpy as np, collections
R = json.load(open('/tmp/mem_full.json'))['referee']
L = [x for x in R['ledger'] if x.get('y') is not None and 'champion' in x.get('cp', {})]
B = np.load('/tmp/ig/BTCUSDT.npy'); T = B[:, 0].astype(int); C = B[:, 4]; V = B[:, 5]; TB = B[:, 6]
pos = {t: i for i, t in enumerate(T)}
lr = np.diff(np.log(C), prepend=np.log(C[0]))
def state(t_dec, N):
    """Bitcoin over the N minutes before the decision: move in units of its normal N-minute move, and the share of aggressive buying"""
    i = pos.get(t_dec)
    if i is None or i < 1440 + N: return None
    sd = lr[i - 1440:i].std() * np.sqrt(N); mv = np.log(C[i - 1] / C[i - 1 - N]); v = V[i - N:i].sum()
    return mv / sd, (TB[i - N:i].sum() / v if v > 0 else 0.5)
H = 3600
for N in (15, 60, 240):
    print(f"\n== Bitcoin's last {N} minutes before the decision (decision = the start of the hour after the signal hour)")
    for side in ('short', 'long'):
        g = collections.defaultdict(list); sd_ = -1 if side == 'short' else 1
        for x in L:
            if x['side'] != side: continue
            s = state(int(x['t']) + H, N)
            if s is None: continue
            z, fl = s; agree = sd_ * z
            flow_ok = (fl < 0.5) if side == 'short' else (fl > 0.5)
            k = "strong with" if agree >= 1.5 and flow_ok else "with" if agree >= 0.5 else "against" if agree <= -0.5 else "flat"
            g[k].append((x['y'], x['ret']))
        line = []
        for k in ("strong with", "with", "flat", "against"):
            v = g.get(k, [])
            if v: line.append(f"{k} the call: {len(v)} calls, {np.mean([a for a, b in v])*100:.0f}% win, {np.mean([b for a, b in v])*100:+.2f}%")
        print(f"  {side:5s} | " + " | ".join(line))
