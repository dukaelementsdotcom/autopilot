"""EDGE 3: market states x payoffs, both sides (engine). Every 6 hours, every coin of the set: net result of five standard trades."""
import numpy as np, pandas as pd, importlib.util
from numba import njit
sp = importlib.util.spec_from_file_location("lib", __file__.replace("edge3_lib", "long_edge2_lib")); X = importlib.util.module_from_spec(sp); sp.loader.exec_module(X)
@njit
def sim2(O, Hh, L, C, e, sd, S, k, tgt, maxh):
    """sd = +1 long / -1 short; same rules as X.sim (stop first, trail raised after the bar closes)"""
    n = len(O); e0 = O[e]
    if not (e0 > 0) or e + maxh >= n: return np.nan, -1
    stop = -S; best = 0.0; last = 0.0; x = e
    for j in range(e, e + maxh):
        if O[j] != O[j]: continue
        if sd > 0: a, w, o, c = Hh[j] / e0 - 1, L[j] / e0 - 1, O[j] / e0 - 1, C[j] / e0 - 1
        else: a, w, o, c = 1 - L[j] / e0, 1 - Hh[j] / e0, 1 - O[j] / e0, 1 - C[j] / e0
        if w <= stop: return min(stop, o), j
        if tgt > 0 and a >= tgt: return tgt, j
        if a > best: best = a
        if k > 0: stop = max(stop, best - k * S)
        last = c; x = j
    return last, x
@njit
def grid(O, Hh, L, C, CF, ds, sd, SS, k, tgt, maxh, fee):
    n, m = O.shape[0], len(ds); out = np.full((n, m), np.nan, np.float32)
    for s in range(n):
        for q in range(m):
            d = ds[q]; S = SS[s, d]
            if not (S > 0): continue
            g, x = sim2(O[s], Hh[s], L[s], C[s], d, sd, S, k, tgt, maxh)
            if x >= 0 and g == g: out[s, q] = g - fee - sd * (CF[s, x] - CF[s, d - 1])
    return out
def build(D, topn=40, stocks=()):
    S, Z, FR, F8, rk = X.load(D, topn); O, Hh, L, C = (Z[k].astype(np.float64) for k in ("O", "H", "L", "C")); CF = np.cumsum(FR, 1).astype(np.float64); b = S.index("BTCUSDT"); n = len(S)
    Cp = X.sh(C); lc = np.log(Cp); r1 = lc - X.sh(lc); v24 = X.roll(r1, 24, "std", 20); dv = v24 * 24 ** .5; S_ = np.clip(1.25 * dv, .015, .04); ds = np.arange(X.hr("2020-03-01"), X.NH - 175, 6)
    P = {"L barrier": (1, S_, 0., .02, 48), "L trail": (1, S_, 3., 0., 168), "S barrier": (-1, S_, 0., .02, 48), "S trail": (-1, S_, 3., 0., 168), "S blitz": (-1, S_, 0., .01125, 9), "L blitz": (1, S_, 0., .01125, 9)}
    pay = {k: grid(O, Hh, L, C, CF, ds, *v[:2], *v[2:], X.FEE) for k, v in P.items()}
    uni = np.repeat(rk <= topn, 24, axis=1)[:, :X.NH] & ~np.array([s[:-4] in stocks for s in S])[:, None]
    one = lambda a: a[b]; bl = lc[b:b + 1]; rk90 = lambda x: pd.Series(x).rolling(2160, min_periods=500).rank(pct=True).values
    M = {"tr50": one(lc) - np.log(X.roll(Cp[b:b + 1], 1200, "mean", 960)[0]), "tr200": one(lc) - np.log(X.roll(Cp[b:b + 1], 4800, "mean", 3000)[0]), "volpct": rk90(v24[b]), "btc24": one(lc) - X.sh(bl, 24)[0], "btc7d": one(lc) - X.sh(bl, 168)[0], "btc30d": one(lc) - X.sh(bl, 720)[0], "btc6h": one(lc) - X.sh(bl, 6)[0]}
    up = Cp > X.roll(Cp, 1200, "mean", 960); known = np.isfinite(X.roll(Cp, 1200, "mean", 960)) & uni
    M["breadth"] = np.where(known.sum(0) >= 8, (up & known).sum(0) / np.maximum(known.sum(0), 1), np.nan); f = np.where(uni, F8, np.nan); M["mktfund"] = pd.DataFrame(f).median().values; M["negfund"] = np.nanmean(np.where(np.isfinite(f), f < 0, np.nan), 0)
    r24 = lc - X.sh(lc, 24); M["mkt24"] = pd.DataFrame(np.where(uni, r24, np.nan)).median().values; M["disp24"] = pd.DataFrame(np.where(uni, r24, np.nan)).std().values
    K = {"fund": F8, "r24": r24, "r7d": lc - X.sh(lc, 168), "r30d": lc - X.sh(lc, 720), "rel7d": (lc - X.sh(lc, 168)) - M["btc7d"][None], "dv": dv, "don20": (Cp - X.roll(X.sh(L), 480, "min")) / (X.roll(X.sh(Hh), 480, "max") - X.roll(X.sh(L), 480, "min"))}
    return dict(S=S, ds=ds, pay=pay, uni=uni[:, ds], M={k: np.asarray(v)[ds] for k, v in M.items()}, K={k: v[:, ds].astype(np.float32) for k, v in K.items()}, old=np.array([s in X.OLD24 for s in S]), X=X)
def ev(R, mask, pay, B=2000):
    """mean per trade, 3-day-block p for mean <= 0, days; every (coin, time) in mask is one trade"""
    a = R["pay"][pay]; m = mask & np.isfinite(a) & R["uni"]; n = int(m.sum())
    if n < 200: return None
    day = np.broadcast_to(R["ds"] // 24, a.shape)[m]; p, lo = R["X"].boot(a[m].astype(float), day, B); return n, len(np.unique(day)), float(a[m].mean()), p, lo
