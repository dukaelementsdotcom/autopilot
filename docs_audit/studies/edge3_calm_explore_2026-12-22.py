"""EXPLORATION (24 coins 2023-01..2026-11 only; proves nothing): trends in coins calm enough for a stop of at most 4% (20x) to sit outside the daily noise."""
import sys, numpy as np, importlib.util, itertools
sp = importlib.util.spec_from_file_location("e3", __file__.replace("edge3_calm_explore", "edge3_lib")); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E); X = E.X
S, Z, FR, F8, rk = X.load(sys.argv[1], 60); k_ = [S.index(s) for s in X.OLD24]; S = [S[i] for i in k_]; O, Hh, L, C = (Z[k][k_].astype(float) for k in ("O", "H", "L", "C")); FR, F8 = FR[k_], F8[k_]; CF = np.cumsum(FR, 1).astype(float); b = 0
Cp = X.sh(C); lc = np.log(Cp); r1 = lc - X.sh(lc); dv = X.roll(r1, 168, "std", 120) * 24 ** .5; n = len(S)       # daily move from the last 7 days (steadier than 24 h)
m50 = X.roll(Cp, 1200, "mean", 960); btc = np.tile(Cp[b] > m50[b], (n, 1)); own = Cp > m50; edge = lambda c: c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1)
hi = {k: X.roll(X.sh(Hh, 2), k, "max") for k in (72, 168, 480)}; lw = {k: X.roll(X.sh(L, 2), k, "min") for k in (72, 168, 480)}
lo, end = X.hr("2023-01-01"), X.hr("2026-11-01"); rows = []
@E.njit
def run(sg, O, Hh, L, C, CF, lo, end, sd, SS, k, maxh, fee):
    si, di, nt = [], [], []
    for s in range(sg.shape[0]):
        d = lo
        while d < end:
            if sg[s, d] and SS[s, d] > 0:
                g, x = E_sim(O[s], Hh[s], L[s], C[s], d, sd, SS[s, d], k, 0.0, maxh)
                if x >= 0 and g == g: si.append(s); di.append(d); nt.append(g - fee - sd * (CF[s, x] - CF[s, d - 1])); d = x
            d += 1
    return np.array(si), np.array(di), np.array(nt)
E_sim = E.sim2
for sd in (1, -1):
    for hk, cap, st, tr, mh, gate, fu in itertools.product((72, 168, 480), (.02, .025, .03, 9), ("4%", "2dv"), (1., 1.5, 2.), (336, 720), ("none", "btc", "btc+own"), ("any", "crowd against")):
        sg = (Cp > hi[hk]) if sd > 0 else (Cp < lw[hk]); sg = edge(sg) & (dv <= cap)
        g = {"none": None, "btc": btc if sd > 0 else ~btc, "btc+own": (btc & own) if sd > 0 else (~btc & ~own)}[gate]; sg = sg if g is None else sg & g
        if fu != "any": sg = sg & ((F8 <= 0) if sd > 0 else (F8 >= .9e-4))
        SS = np.full(dv.shape, .04) if st == "4%" else np.clip(2 * dv, .015, .04)
        si, di, nt = run(sg, O, Hh, L, C, CF, lo, end, sd, SS, tr, mh, X.FEE)
        if len(nt) < 80: continue
        q = np.linspace(lo, end, 5); per = [nt[(di >= u) & (di < v)].mean() * 100 if ((di >= u) & (di < v)).sum() > 5 else np.nan for u, v in zip(q[:-1], q[1:])]
        rows.append((sd, hk, cap, st, tr, mh, gate, fu, len(nt), nt.mean() * 100, X.boot(nt, di // 24, 500, 7)[0], per))
for sd in (1, -1):
    R = [r for r in rows if r[0] == sd]; print("\nLONG" if sd > 0 else "\nSHORT", len(R), "settings; share with mean > 0:", round(np.mean([r[9] > 0 for r in R]), 2))
    for i, nm in ((1, "breakout h"), (2, "max daily move"), (3, "stop"), (4, "trail"), (5, "hold"), (6, "gate"), (7, "funding")):
        print(f"  {nm:15s}", {str(v): f"{np.mean([r[9] for r in R if r[i] == v]):+.2f}" for v in sorted({r[i] for r in R}, key=str)})
    for r in sorted(R, key=lambda r: r[10])[:14]: print("  ", r[1:8], f"n={r[8]} mean={r[9]:+.2f}% p={r[10]:.3f}", [round(float(v), 2) for v in r[11]])
