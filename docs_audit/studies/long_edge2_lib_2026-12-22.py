"""LONG EDGE 2: shared engine (data, causal universe, features, exits, statistics). No results here."""
import os, glob, math, numpy as np, pandas as pd
from numba import njit
H = 3600; FEE = 0.0025
T0 = int(pd.Timestamp("2019-12-01", tz="UTC").timestamp()); T1 = int(pd.Timestamp("2026-12-01", tz="UTC").timestamp()); NH = (T1 - T0) // H
hr = lambda s: (int(pd.Timestamp(s, tz="UTC").timestamp()) - T0) // H
OLD24 = [c + "USDT" for c in "BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP SUI APT INJ".split()]
NOT_COINS = {"USDCUSDT", "BUSDUSDT", "TUSDUSDT", "FDUSDUSDT", "USDPUSDT", "USD1USDT", "USDEUSDT", "EURUSDT", "BTCDOMUSDT", "DEFIUSDT", "FOOTBALLUSDT", "BLUEBIRDUSDT", "ALLUSDT", "BTCSTUSDT", "PAXGUSDT", "XAUTUSDT", "XAUUSDT", "XAGUSDT", "XPTUSDT", "XPDUSDT"}
def load(D, topn=40):
    """arrays [sym, hour]; rank[sym, day] = causal dollar-volume rank (mean of the 30 days BEFORE the day). Only symbols that were ever in the top n."""
    syms = sorted(os.path.basename(f)[:-6] for f in glob.glob(f"{D}/*_k.npy")); syms = [s for s in syms if s not in NOT_COINS and s.isascii()]
    ND = NH // 24; DV = np.full((len(syms), ND), np.nan)
    for i, s in enumerate(syms):
        a = np.load(f"{D}/{s}_k.npy")
        if not len(a): continue
        d = ((a[:, 0] - T0) // 86400).astype(int); ok = (d >= 0) & (d < ND); v = np.bincount(d[ok], a[ok, 5], ND); n = np.bincount(d[ok], minlength=ND); v = np.where(n >= 20, v, np.nan); DV[i] = v
    m30 = pd.DataFrame(DV.T).rolling(30, min_periods=30).mean().shift(1).values.T                 # 30 full days of history needed, today excluded
    rk = pd.DataFrame(m30).rank(ascending=False, method="first").values; keep = np.flatnonzero(np.nanmin(np.where(np.isfinite(rk), rk, 1e9), axis=1) <= topn)
    if syms.index("BTCUSDT") not in keep: raise SystemExit("no BTC")
    S = [syms[i] for i in keep]; n = len(S); Z = {k: np.full((n, NH), np.nan, np.float32) for k in ("O", "H", "L", "C", "V", "TB")}; FR = np.zeros((n, NH), np.float32); F8 = np.full((n, NH), np.nan, np.float32)
    for i, s in enumerate(S):
        a = np.load(f"{D}/{s}_k.npy"); ix = ((a[:, 0] - T0) // H).astype(int); ok = (ix >= 0) & (ix < NH) & (a[:, 5] > 0); a, ix = a[ok], ix[ok]
        for k, c in zip(("O", "H", "L", "C", "V", "TB"), range(1, 7)): Z[k][i, ix] = a[:, c]
        f = np.load(f"{D}/{s}_f.npy")
        if len(f):
            f = f[np.argsort(f[:, 0])]; fx = np.round((f[:, 0] - T0) / H).astype(int); gap = np.clip(np.diff(fx, prepend=fx[0] - 8), 1, 8); ok = (fx >= 0) & (fx < NH)
            np.add.at(FR[i], fx[ok], f[ok, 1]); F8[i, fx[ok]] = (f[:, 1] * 8 / gap)[ok]                # F8 = the settled rate as a per-8-hour rate (some coins settle every 4 h or 1 h)
    F8 = pd.DataFrame(F8.T).ffill(limit=9).shift(1).values.T.astype(np.float32)                    # known at decision hour d: settled at an hour <= d-1
    return S, Z, FR, F8, rk[keep]
def sh(x, k=1):
    o = np.full_like(x, np.nan); o[:, k:] = x[:, :-k]; return o
def roll(x, n, how, mp=None):
    r = pd.DataFrame(x.T).rolling(n, min_periods=mp or n); return getattr(r, how)().values.T
@njit(cache=True)
def sim(O, Hh, L, C, F8, cumF, e, S, k, tgt, maxh, fuel, delay_stop):
    """long from the open of bar e. stop = S below entry; k > 0 trails k*S behind the best high (raised only after a bar closes); tgt > 0 = target;
    fuel = 1: leave at the open once the last settled funding is back >= 0 (no more trapped shorts). In one bar the stop counts first."""
    n = len(O); e0 = O[e]
    if not (e0 > 0) or e + maxh >= n: return np.nan, -1
    stop = e0 * (1 - S); best = e0; last = e0; x = e
    for j in range(e, e + maxh):
        if O[j] != O[j]: continue
        if fuel == 1 and j > e and F8[j] == F8[j] and F8[j] >= 0: return O[j] / e0 - 1, j
        if L[j] <= stop: return min(stop, O[j]) / e0 - 1, j
        if tgt > 0 and Hh[j] >= e0 * (1 + tgt): return tgt, j
        if Hh[j] > best: best = Hh[j]
        if k > 0: stop = max(stop, best - k * S * e0)
        last = C[j]; x = j
    return last / e0 - 1, x
@njit(cache=True)
def run_all(si, di, Sx, O, Hh, L, C, F8, CF, k, tgt, maxh, fuel, fee):
    m = len(si); net = np.full(m, np.nan); xb = np.full(m, -1)
    for q in range(m):
        s, d = si[q], di[q]; g, x = sim(O[s], Hh[s], L[s], C[s], F8[s], CF[s], d, Sx[q], k, tgt, maxh, fuel, 0)
        if x >= 0 and g == g: net[q] = g - fee - (CF[s, x] - CF[s, d - 1]); xb[q] = x
    return net, xb
def entries(sig, lo, hi, cool=24):
    si, di = [], []
    for s in range(sig.shape[0]):
        last = -10 ** 9
        for d in np.flatnonzero(sig[s, lo:hi]) + lo:
            if d - last >= cool: si.append(s); di.append(d); last = d
    return np.array(si, np.int64), np.array(di, np.int64)
def boot(net, day, B=5000, block=3, seed=11):
    """resample blocks of 3 consecutive calendar days (trades last up to 3 days): one-sided p of mean <= 0, 5% low bound"""
    rng = np.random.default_rng(seed); g = day // block; u, inv = np.unique(g, return_inverse=True); s = np.bincount(inv, net); n = np.bincount(inv).astype(float)
    ix = rng.integers(0, len(u), (B, len(u))); m = s[ix].sum(1) / n[ix].sum(1); return float((1 + (m <= 0).sum()) / (B + 1)), float(np.percentile(m, 5))
def desc(net, day):
    if not len(net): return "n=0"
    p, lo = boot(net, day); b = np.sort(net)[::-1]; cut = max(1, len(net) // 100)
    return f"n={len(net):5d} days={len(np.unique(day)):4d} mean={net.mean()*100:+.3f}% win={np.mean(net>0)*100:4.1f}% low5={lo*100:+.3f}% p={p:.4f} | without best 1%: {b[cut:].mean()*100:+.3f}%"
