"""EXPLORATION (24 coins, 2023-26, used data): a market-NEUTRAL arm that trades in every market: long some coins, short others, equal risk. Proves nothing."""
import sys, numpy as np, pandas as pd, importlib.util
def imp(n, f): sp = importlib.util.spec_from_file_location(n, __file__.replace("neutral_explore", f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
X = imp("lib", "long_edge2_lib"); D = imp("d", "dial_lib"); S, Z, FR, F8, rk = X.load(sys.argv[1], 60); k = [S.index(s) for s in X.OLD24]; O, C, V, TB = (Z[q][k].astype(float) for q in ("O", "C", "V", "TB")); FR = FR[k].astype(float)
op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); a, b = X.hr("2023-01-01") // 24, X.hr("2026-11-20") // 24; T, vol, f = G["trend"], G["vol"], G["fund"]; r28 = G["r28"][0]; reg = np.where(r28 > .05, 0, np.where(r28 < -.05, 2, 1))
lc = pd.DataFrame(np.log(cl).T).shift(1); r = lc.diff(); dn = lambda x, w: pd.DataFrame(x[:, :w * 24].reshape(len(k), w, 24).sum(2).T).shift(1); W_ = O.shape[1] // 24; dv, tb = dn(np.nan_to_num(V), W_), dn(np.nan_to_num(TB), W_)
live = np.isfinite(T) & np.isfinite(vol)
def z(x):
    x = np.where(live, np.asarray(x, float), np.nan); 
    with np.errstate(all="ignore"): return np.clip(np.nan_to_num((x - np.nanmean(x, 0)) / (np.nanstd(x, 0) + 1e-12)), -2, 2) / 2
bt = r[0]; beta = pd.DataFrame({c: r[c].rolling(60, min_periods=40).cov(bt) / bt.rolling(60, min_periods=40).var() for c in r}); res = r.sub(beta.mul(bt, axis=0))
F = {"trend": z(T), "crowd": -z(f), "calm": -z(np.log(vol)), "rev 1d": -z(r.values.T), "rev 3d": -z(r.rolling(3).sum().values.T), "own move 28d (without BTC)": z(res.rolling(28).sum().values.T), "own move 7d": z(res.rolling(7).sum().values.T), "low beta": -z(beta.values.T),
     "buyers 7d": z((2 * tb.rolling(7).sum() / dv.rolling(7).sum() - 1).values.T), "volume up": z((np.log(dv.rolling(5).mean()) - np.log(dv.rolling(60).mean())).values.T), "near 60d high": z((lc - lc.rolling(60).max()).values.T), "steady (low max day)": -z(r.abs().rolling(28).max().values.T), "skew low": -z(r.rolling(60).skew().values.T)}
N = np.maximum(live.sum(0), 1); iv = .40 / 365 ** .5 / vol / N ** .5
def show(t, x, band=.01, smooth=0, q=None):
    x = np.where(live, x, 0.0); x = x - np.where(live, x.sum(0) / N, 0); W = np.nan_to_num(iv * x); W = np.where(live, W - (W.sum(0) / N), 0.0)
    if smooth: W = pd.DataFrame(W.T).ewm(halflife=smooth).mean().values.T * live
    R, tv, net, gr = D.port(op, fd, W, band=band); R = R[a:b]; g = reg[a:b]; s = D.stats(R); y = [D.stats(R[X.hr(f"{q}-01-01") // 24 - a:(X.hr(f"{q+1}-01-01") // 24 if q < 2026 else b) - a], B=10)["sharpe"] for q in range(2023, 2027)]
    print(f"{t:34s} {D.fmt(s)} | rising {R[g==0].mean()*36500:+.0f} flat {R[g==1].mean()*36500:+.0f} falling {R[g==2].mean()*36500:+.0f} | years {' '.join(f'{v:+.1f}' for v in y)} | traded/day {tv[a:b].mean():.2f} gross {gr[a:b].mean():.2f} changes/day {(np.abs(np.diff(np.where(True, W, 0)[:, a:b], axis=1)) > band).sum(0).mean():.1f}"); return R
for n, x in F.items(): show(n, x)
for n, x in F.items(): show(n + " (slow)", x, smooth=5)
