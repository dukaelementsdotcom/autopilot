"""FLUID with three arms, and how many trades it makes. Long arm (Dial longs) + Pairs arm x 2 (its own risk is about half) as ONE book per coin (opposite wishes cancel).
Trades = changes of a coin's position that are actually ordered. The band (smallest change worth ordering) decides how many orders the same edge is cut into.
usage: raw spot stocks edge. E explored, F unseen by each arm's rule; the join and the x2 are design choices made after both, so this is a description, not a test."""
import sys, numpy as np, pandas as pd, importlib.util, gc
def imp(n, f): sp = importlib.util.spec_from_file_location(n, __file__.replace("fluid3", f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
X, D, M = imp("lib", "long_edge2_lib"), imp("d", "dial_lib"), imp("m", "neutral_lib")
def longs(G, live):
    T, vol, f = G["trend"], G["vol"], G["fund"]; N = np.maximum(live.sum(0), 1); c = np.where(live, f, np.nan)
    with np.errstate(all="ignore"): cz = -(c - np.nanmean(c, 0)) / (np.nanstd(c, 0) + 1e-9)
    return np.where(live, .40 / 365 ** .5 / vol / N ** .5 * np.clip(.035 / vol, 0, 1.5) * np.maximum(T + .5 * np.clip(np.nan_to_num(cz), -2, 2) / 2, 0), 0.0)
def held(W, band, op):
    H = np.zeros_like(W); W = np.where(np.isfinite(op), W, 0)
    for d in range(1, W.shape[1]): H[:, d] = np.where((np.abs(W[:, d] - H[:, d - 1]) > band) | ((W[:, d] == 0) & (H[:, d - 1] != 0)), W[:, d], H[:, d - 1])
    return H
def go(nm, O, C, V, TB, FR, uni, b, lo, hi):
    op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); live = uni & np.isfinite(G["trend"]) & np.isfinite(G["vol"]); c = C[:, :C.shape[1] // 24 * 24].reshape(len(C), -1, 24)[:, :, 23]; nx = np.isnan(op[:, 1:]) & np.isfinite(c[:, :-1]); op[:, 1:][nx] = c[:, :-1][nx]
    A, B = longs(G, live), M.weights(M.parts(G, M.daysum(V), M.daysum(TB), live), G["vol"], live); r28 = G["r28"][b][lo:hi]; g = np.where(r28 > .05, 0, np.where(r28 < -.05, 2, 1)); print("\n" + nm)
    for t, W, bands in (("longs", A, (.02,)), ("pairs x2", 2 * B, (.02,)), ("BOTH in one book", A + 2 * B, (.03, .02, .01, .005, .0025))):
        for bd in bands:
            H = held(W, bd, op); r, tv, net, gr = D.port(op, fd, H); r = r[lo:hi]; ch = (np.abs(np.diff(H, axis=1, prepend=0)) > 1e-9)[:, lo:hi].sum(0); s = D.stats(r)
            print(f"  {t:17s} band {bd*100:.2f}% {D.fmt(s)} | rising {r[g==0].mean()*36500:+.0f} flat {r[g==1].mean()*36500:+.0f} falling {r[g==2].mean()*36500:+.0f} | trades/day {ch.mean():.1f} (rising {ch[g==0].mean():.1f} flat {ch[g==1].mean():.1f} falling {ch[g==2].mean():.1f}) | gross {gr[lo:hi].mean():.2f} max {gr[lo:hi].max():.2f} | traded/day {tv[lo:hi].mean():.2f}")
        if t.startswith("BOTH"):
            H = held(W, .01, op); r = D.port(op, fd, H)[0][lo:hi]; y = pd.to_datetime((X.T0 // 86400 + np.arange(lo, hi)) * 86400, unit="s").year; print("   by year (band 1%):", " ".join(f"{q}: {((1+r[y==q]).prod()-1)*100:+.0f}%" for q in np.unique(y)), "| months positive", round(np.mean([r[i:i + 28].sum() > 0 for i in range(0, len(r), 28)]) * 100), "% | arms correlation", round(float(np.corrcoef(D.port(op, fd, A, band=.02)[0][lo:hi], D.port(op, fd, B, band=.01)[0][lo:hi])[0, 1]), 2), "| worst 30 days", round(min((1 + r[i:i + 30]).prod() - 1 for i in range(len(r) - 30)) * 100, 1), "%")
S, Z, FR, F8, rk = X.load(sys.argv[1], 60); k = [S.index(s) for s in X.OLD24]; go("E 2023-26", *(Z[q][k].astype(float) for q in ("O", "C", "V", "TB")), FR[k].astype(float), np.ones((24, X.NH // 24), bool), 0, X.hr("2023-01-01") // 24, X.hr("2026-11-20") // 24); del Z, FR, F8; gc.collect()
S, Z, FR, F8, rk = X.load(sys.argv[1], 24); no = set(sys.argv[3].split(",")) | {"BZ", "CL"}; uni = (rk <= 24) & ~np.array([s[:-4] in no for s in S])[:, None]; go("F 2020-22", *(Z[q] for q in ("O", "C", "V", "TB")), FR, uni, S.index("BTCUSDT"), X.hr("2020-04-01") // 24, X.hr("2023-01-01") // 24)
