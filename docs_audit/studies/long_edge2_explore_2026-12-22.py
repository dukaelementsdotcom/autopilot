"""LONG EDGE 2, step 1 = EXPLORATION on data that was ALREADY USED (24 coins, 2023-01 .. 2026-11; the Dec 22 tournament looked at all of it).
Everything here is free to be tuned and proves nothing. Whatever is chosen is frozen and judged once on untouched data (long_edge2_confirm)."""
import sys, numpy as np, importlib.util
sp = importlib.util.spec_from_file_location("lib", __file__.replace("explore", "lib")); X = importlib.util.module_from_spec(sp); sp.loader.exec_module(X)
D = sys.argv[1]
S, Z, FR, F8, rk = X.load(D, 60); keep = [S.index(s) for s in X.OLD24 if s in S]; S = [S[i] for i in keep]; Z = {k: v[keep] for k, v in Z.items()}; FR, F8 = FR[keep], F8[keep]
O, Hh, L, C, V, TB = (Z[k] for k in ("O", "H", "L", "C", "V", "TB")); CF = np.cumsum(FR, 1); b = S.index("BTCUSDT"); print(len(S), "coins")
F = X.features if hasattr(X, "features") else None
Cp = X.sh(C); lc = np.log(Cp); r = lc - X.sh(lc); v24 = X.roll(r, 24, "std", 20); dv = v24 * 24 ** .5; Sx = np.clip(dv, .01, .03)
sma50 = X.roll(Cp, 1200, "mean", 960); btc50 = np.tile(Cp[b] > sma50[b], (len(S), 1)); r6 = lc - X.sh(lc, 6); r24 = lc - X.sh(lc, 24); hi = lambda n: X.roll(X.sh(Hh, 2), n, "max")      # high of the n bars before the last completed one
edge = lambda c: c & ~np.concatenate([np.zeros((c.shape[0], 1), bool), c[:, :-1]], 1)
def stretch(neg):                                      # hours since the coin's funding turned negative, and the highest high since then (before the last bar)
    n = np.zeros(neg.shape, np.int32); top = np.full(neg.shape, np.nan, np.float32); H2 = X.sh(Hh, 2)
    for s in range(neg.shape[0]):
        k = 0; t = np.nan
        for d in range(neg.shape[1]):
            if neg[s, d]:
                k += 1; h = H2[s, d]
                if k > 1 and h == h: t = h if t != t else max(t, h)
            else: k = 0; t = np.nan
            n[s, d] = k; top[s, d] = t
    return n, top
lo, hi_ = X.hr("2023-01-01"), X.hr("2026-11-20"); mid = X.hr("2025-01-01")
sig = {}
for th in (0, -5e-5, -1e-4, -2e-4):
    for rs in (.01, .02, .03): sig[f"squeeze f<={th*1e4:.1f}bp r6>={rs:.0%}"] = edge((F8 <= th) & (r6 >= rs))
for th in (0, -5e-5, -1e-4):
    n, top = stretch(F8 <= th)
    for k in (8, 24, 48): sig[f"underwater f<={th*1e4:.1f}bp {k}h"] = edge((n >= k) & (Cp > top))
    sig[f"neg & 24h breakout f<={th*1e4:.1f}bp"] = edge((F8 <= th) & (Cp > hi(24)))
    sig[f"neg & 72h breakout f<={th*1e4:.1f}bp"] = edge((F8 <= th) & (Cp > hi(72)))
ex = {"trail2S 72h": (2, 0, 72, 0), "trail3S 72h": (3, 0, 72, 0), "trail3S 168h": (3, 0, 168, 0), "trail4S 168h": (4, 0, 168, 0), "trail3S fuel 168h": (3, 0, 168, 1), "no trail 72h": (0, 0, 72, 0)}
rows = []
for nm, sg in sig.items():
    for gn, g in (("all", None), ("btc50", btc50)):
        si, di = X.entries(sg if g is None else sg & g, lo, hi_)
        if len(si) < 60: continue
        for en, (k, t, mh, fu) in ex.items():
            net, _ = X.run_all(si, di, Sx[si, di].astype(float), O, Hh, L, C, F8, CF, float(k), float(t), mh, fu, X.FEE); ok = np.isfinite(net); a, d = net[ok], di[ok]
            q = [a[(d >= p) & (d < e)].mean() if ((d >= p) & (d < e)).sum() > 9 else np.nan for p, e in zip(np.linspace(lo, hi_, 5)[:-1], np.linspace(lo, hi_, 5)[1:])]
            rows.append((min(q), nm, gn, en, len(a), a.mean(), X.boot(a, d // 24, 800)[0], q))
rows.sort(key=lambda z: z[6]); 
for z in rows[:45]: print(f"{z[1]:34s} {z[2]:6s} {z[3]:18s} n={z[4]:5d} mean={z[5]*100:+.3f}% p={z[6]:.3f} quarters " + " ".join(f"{v*100:+.2f}" for v in z[7]))
