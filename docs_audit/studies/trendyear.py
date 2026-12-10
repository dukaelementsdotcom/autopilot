import json, numpy as np, glob, collections
B = np.load('/tmp/ig/BTCUSDT.npy'); T = B[:, 0].astype(int); C = B[:, 4]; V = B[:, 5]; TB = B[:, 6]
pos = {t: i for i, t in enumerate(T)}; lr = np.diff(np.log(C), prepend=np.log(C[0]))
def state(t, N):
    i = pos.get(t)
    if i is None or i < 1440 + N: return None
    sd = lr[i - 1440:i].std() * np.sqrt(N); v = V[i - N:i].sum()
    return np.log(C[i - 1] / C[i - 1 - N]) / sd, (TB[i - N:i].sum() / v if v > 0 else 0.5)
res = collections.defaultdict(lambda: collections.defaultdict(list))
for f in glob.glob('/tmp/okx/*.json'):
    dd = json.load(open(f))
    if len(dd) < 5000 or f.endswith('BTC.json'): continue
    k = sorted(int(x) for x in dd); a = np.array([dd[str(x)] for x in k]); Th = np.array(k) // 1000; O, Hh, Ll = a[:, 0], a[:, 1], a[:, 2]
    for i in range(0, len(Th) - 49, 3):
        e = O[i]; t = int(Th[i])
        for sd in (1, -1):
            tg, st = e * (1 + sd * .02), e * (1 - sd * .04); y = 0; r = None
            for j in range(i, i + 48):
                if (sd > 0 and Ll[j] <= st) or (sd < 0 and Hh[j] >= st): r = -0.04; break
                if (sd > 0 and Hh[j] >= tg) or (sd < 0 and Ll[j] <= tg): y = 1; r = 0.02; break
            if r is None: r = sd * (a[i + 47, 3] / e - 1)
            for N in (60, 240):
                s = state(t, N)
                if s is None: continue
                z, fl = s; ag = sd * z; fok = (fl > 0.5) if sd > 0 else (fl < 0.5)
                g = "strong with" if ag >= 1.5 and fok else "with" if ag >= 0.5 else "against" if ag <= -0.5 else "flat"
                half = "1st half" if t < 1781000000 else "2nd half"
                res[(N, sd)][(g, half)].append((y, r))
for (N, sd), d in sorted(res.items()):
    lab = "long " if sd > 0 else "short"
    print(f"\nBitcoin's last {N} min, {lab} (every coin, every 3h, +2% target / 4% stop / 48h, before costs):")
    for half in ("1st half", "2nd half"):
        line = []
        for g in ("strong with", "with", "flat", "against"):
            v = d.get((g, half), [])
            if v: line.append(f"{g}: {len(v)} {np.mean([a for a, b in v])*100:.0f}% win {np.mean([b for a, b in v])*100:+.2f}%")
        print(f"  {half}: " + " | ".join(line))
