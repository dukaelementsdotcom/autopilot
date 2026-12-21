"""CALM TREND, third untouched period: Binance SPOT 2017-08 .. 2020-02 (before the futures data starts). LONG side only (the frozen SHORT needs funding, which did not exist).
FROZEN before the data was downloaded: identical rule (daily move over 7 days <= 2.5%, first close above the 168 h high, Bitcoin above its 50-day average, stop 4%, trail 8%, 30 days),
0.25% costs, no funding; universe = top 20 USDT pairs by the dollar volume of the 30 days before (the market was smaller), no stablecoins. ONE judgement:
the three independent sets T, N, SPOT pooled, 28-day blocks, p x 5 (Bonferroni: the 4 tests of the confirmation + this second look) <= 0.05, and SPOT itself > 0.
usage: python3 edge3_spot_2026-12-22.py <spot_dir> <dir with calm_LONG.npy>"""
import sys, os, numpy as np, concurrent.futures as cf, importlib.util
def imp(n, f): sp = importlib.util.spec_from_file_location(n, __file__.replace("edge3_spot", f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
D = sys.argv[1]; dl = None; sys.argv = [sys.argv[0], D, *sys.argv[2:]]; dl = imp("dl", "long_edge2_download"); E = imp("e3", "edge3_lib"); X = E.X; H = 3600
def sym(s):
    f = f"{D}/{s}.npy"
    if os.path.exists(f): return
    ks = [k for k in dl.ls(f"data/spot/monthly/klines/{s}/1h/") if k.endswith(".zip") and k[-11:-4] <= "2020-02"]; r = [[float(x[0]) / 1e3, *map(float, x[1:5]), float(x[7])] for k in ks for x in dl.parse(dl.get(dl.B + k))]; np.save(f, np.array(r).reshape(-1, 6))
al = [p.split("/")[-2] for p in dl.ls("data/spot/monthly/klines/", "/")]; al = [x for x in al if x.endswith("USDT") and x.isascii() and not any(x.endswith(y + "USDT") for y in ("UP", "DOWN", "BULL", "BEAR")) and x[:-4] not in ("USDC", "TUSD", "PAX", "USDS", "USDSB", "BUSD", "FDUSD", "DAI", "EUR", "GBP", "AUD", "SUSD", "USDP")]
with cf.ThreadPoolExecutor(24) as ex: list(ex.map(sym, al))
T0 = int(E.pd.Timestamp("2017-08-01", tz="UTC").timestamp()); NH = 24 * 945; A = []; names = []
for s in al:
    a = np.load(f"{D}/{s}.npy")
    if len(a) < 1500: continue
    z = np.full((5, NH), np.nan); ix = ((a[:, 0] - T0) // H).astype(int); ok = (ix >= 0) & (ix < NH) & (a[:, 5] > 0); z[:, ix[ok]] = a[ok, 1:6].T; A.append(z); names.append(s)
A = np.array(A); O, Hh, L, C, V = A.transpose(1, 0, 2); n = len(names); b = names.index("BTCUSDT"); print(n, "spot pairs 2017-08..2020-02")
dvol = np.nansum(V.reshape(n, -1, 24), 2); dvol[np.isfinite(V.reshape(n, -1, 24)).sum(2) < 20] = np.nan; m30 = E.pd.DataFrame(dvol.T).rolling(30, min_periods=30).mean().shift(1).values.T; uni = np.repeat(E.pd.DataFrame(m30).rank(ascending=False, method="first").values <= 20, 24, axis=1)
Cp = X.sh(C); lc = np.log(Cp); dv = X.roll(lc - X.sh(lc), 168, "std", 120) * 24 ** .5; btc = Cp[b] > X.roll(Cp[b:b + 1], 1200, "mean", 960)[0]
c = Cp > X.roll(X.sh(Hh, 2), 168, "max"); sg = c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1) & btc[None] & uni
def run(m):
    di, nt = [], []
    for s in range(n):
        d = 0
        for e in np.flatnonzero(m[s]):
            if e < d: continue
            g, x = E.sim2(O[s], Hh[s], L[s], C[s], e, 1, .04, 2.0, 0.0, 720)
            if x >= 0 and g == g: di.append(e); nt.append(g - X.FEE); d = x + 1
    return np.array(di), np.array(nt)
def show(t, di, nt): p, l = X.boot(nt, di // 24, 5000, 28); print(f"{t}: n={len(nt)} days={len(np.unique(di//24))} mean={nt.mean()*100:+.2f}% win={np.mean(nt>0)*100:.0f}% low5={l*100:+.2f}% p={p:.4f}"); return p
di, nt = run(sg & (dv <= .025)); show("SPOT calm (the frozen rule)", di, nt); d2, n2 = run(sg & (dv > .025)); show("SPOT not calm (reference)", d2, n2)
z = np.load(sys.argv[2] + "/calm_LONG.npy"); off = (X.T0 - T0) // H; p = show("POOLED T + N + SPOT", np.concatenate([di, z[:, 1].astype(int) + off]), np.concatenate([nt, z[:, 3]]))
print("p x 5 =", round(min(1, 5 * p), 4), "| SPOT > 0:", nt.mean() > 0, "=>", "PASS" if 5 * p <= .05 and nt.mean() > 0 else "no")
# After the review: two oil contracts (BZ, CL) had slipped into the N coins; the same pool without them (futures symbols read from the engine), reported next to the above
if len(sys.argv) > 3:
    S_, *_ = X.load(sys.argv[3], 40); k = ~np.isin([S_[int(i)] for i in z[:, 0]], ["BZUSDT", "CLUSDT"]); p = show("POOLED without oil", np.concatenate([di, z[k, 1].astype(int) + off]), np.concatenate([nt, z[k, 3]])); print("p x 5 =", round(min(1, 5 * p), 4))
