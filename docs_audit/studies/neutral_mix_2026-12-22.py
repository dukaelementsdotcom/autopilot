"""usage: ... raw spot stocks edge E|FP. E = exploration on the used years (24 coins 2023-26). FP = the single judgement on 2020-22 and 2017-20 (run only after the commit that freezes it).
FROZEN: equal mix of trend, crowd, buyers (7 days), volume (5 vs 60 days); weights smoothed with a 5-day half-life; band 1% of the account; 24 most traded coins; costs 0.25% a round trip + funding.
LEVELS set before FP: PROVEN = joined p x 8 <= 0.05 and > 0 in both eras; SUPPORTED = joined p <= 0.05 and > 0 in both eras; else FAILED. (Spot 2017-20 has no funding and no buyer data in this download: trend + volume only.)"""
import sys, os, numpy as np, pandas as pd, importlib.util
def imp(n, f): sp = importlib.util.spec_from_file_location(n, __file__.replace("neutral_mix", f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
X, D, M = imp("lib", "long_edge2_lib"), imp("d", "dial_lib"), imp("m", "neutral_lib"); mode = sys.argv[5]
def judge(nm, O, C, V, TB, FR, uni, b, lo, hi, singles=False):
    op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); live = uni & np.isfinite(G["trend"]) & np.isfinite(G["vol"]); dv, tb = M.daysum(V), M.daysum(TB); P = M.parts(G, dv, tb, live); c = C[:, :C.shape[1] // 24 * 24].reshape(len(C), -1, 24)[:, :, 23]; nx = np.isnan(op[:, 1:]) & np.isfinite(c[:, :-1]); op[:, 1:][nx] = c[:, :-1][nx]
    r28 = G["r28"][b][lo:hi]; g = np.where(r28 > .05, 0, np.where(r28 < -.05, 2, 1)); keep = None
    for t, p in [("MIX", P)] + ([(k, {k: v}) for k, v in P.items()] if singles else []):
        W = M.weights(p, G["vol"], live); r, tv, net, gr = D.port(op, fd, W, band=.01); r = r[lo:hi]; s = D.stats(r); print(f"{nm} {t:8s} {D.fmt(s)} | rising {r[g==0].mean()*36500:+.0f}% flat {r[g==1].mean()*36500:+.0f}% falling {r[g==2].mean()*36500:+.0f}% | gross {gr[lo:hi].mean():.2f} traded/day {tv[lo:hi].mean():.2f}")
        if keep is None: keep = r
    r2 = D.port(op, fd, M.weights(P, G["vol"], live), band=.01, cost=2 * D.COST)[0][lo:hi]; print("   double costs", D.fmt(D.stats(r2))); return keep
S, Z, FR, F8, rk = X.load(sys.argv[1], 60 if mode == "E" else 24); f8 = lambda q, k=slice(None): Z[q][k].astype(np.float32)
if mode == "E":
    k = [S.index(s) for s in X.OLD24]; judge("E 2023-26", *(Z[q][k].astype(float) for q in ("O", "C", "V", "TB")), FR[k].astype(float), np.ones((24, X.NH // 24), bool), 0, X.hr("2023-01-01") // 24, X.hr("2026-11-20") // 24, True)
else:
    no = set(sys.argv[3].split(",")) | {"BZ", "CL"}; uni = (rk <= 24) & ~np.array([s[:-4] in no for s in S])[:, None]; a = judge("F 2020-22", *(f8(q) for q in ("O", "C", "V", "TB")), FR, uni, S.index("BTCUSDT"), X.hr("2020-04-01") // 24, X.hr("2023-01-01") // 24, True); del Z
    T0 = int(pd.Timestamp("2017-08-01", tz="UTC").timestamp()); NH = 24 * 943; A, nm = [], []
    for f in sorted(os.listdir(sys.argv[2])):
        q = np.load(f"{sys.argv[2]}/{f}")
        if len(q) < 1500: continue
        z = np.full((5, NH), np.nan); ix = ((q[:, 0] - T0) // 3600).astype(int); ok = (ix >= 0) & (ix < NH) & (q[:, 5] > 0); z[:, ix[ok]] = q[ok, 1:6].T; A.append(z); nm.append(f[:-4])
    A = np.array(A); v = A[:, 4].reshape(len(nm), -1, 24); dv = np.nansum(v, 2); dv[np.isfinite(v).sum(2) < 20] = np.nan; u = pd.DataFrame(pd.DataFrame(dv.T).rolling(30, min_periods=30).mean().shift(1).values.T).rank(ascending=False).values <= 24
    p = judge("P 2017-20", A[:, 0], A[:, 3], A[:, 4], np.zeros_like(A[:, 0]), np.zeros_like(A[:, 0]), u, nm.index("BTCUSDT"), 75, 943, True)
    j = D.stats(np.concatenate([p / p.std(), a / a.std()]) * .02); both = a.mean() > 0 and p.mean() > 0; print("JOINED", D.fmt(j), "p x 8 =", round(min(1, 8 * j["p"]), 4), "=>", "PROVEN" if both and 8 * j["p"] <= .05 else "SUPPORTED" if both and j["p"] <= .05 else "FAILED")
