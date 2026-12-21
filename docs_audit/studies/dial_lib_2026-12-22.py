"""THE DIAL: a daily long/short portfolio whose lean moves continuously from fully long to fully short. Engine only."""
import numpy as np, pandas as pd
COST = 0.00125            # per side, of the traded amount (= 0.25% a round trip)
LOOKS = (7, 14, 28, 56, 112)
def daily(O, C, FRh, V=None):
    """hourly [coin, hour] -> daily arrays: open at 00:00 (the fill), funding of the day"""
    n, m = O.shape; d = m // 24; o = O[:, :d * 24].reshape(n, d, 24); c = C[:, :d * 24].reshape(n, d, 24); f = np.nansum(FRh[:, :d * 24].reshape(n, d, 24), 2)
    cl = pd.DataFrame(c[:, :, 23].T).values.T; op = o[:, :, 0].copy(); return op, cl, f
def signals(cl, fund):
    """row d uses closes of days <= d-1 and funding of days <= d-1"""
    lc = pd.DataFrame(np.log(cl).T).shift(1); r = lc.diff(); vol = r.ewm(halflife=20, min_periods=20).std(); vol = vol.clip(lower=.01)
    tr = [((lc - lc.shift(L)) / (vol * L ** .5)).clip(-1.5, 1.5) / 1.5 for L in LOOKS]; T = sum(x.fillna(0) for x in tr) / sum(x.notna().astype(float) for x in tr).replace(0, np.nan)
    fd = pd.DataFrame(fund.T).shift(1).rolling(3, min_periods=2).mean() * 365          # yearly rate paid by longs
    return dict(trend=T.values.T, vol=vol.values.T, fund=fd.values.T, r28=(lc - lc.shift(28)).values.T)
def port(op, fund, W, cost=COST, band=0.0):
    """W[coin, day] = wanted weight (share of the account) from the open of day d to the open of d+1; returns the account's daily returns, turnover, net lean, gross"""
    n, m = op.shape; ret = np.full((n, m), np.nan); ret[:, :-1] = op[:, 1:] / op[:, :-1] - 1; W = np.where(np.isfinite(W) & np.isfinite(ret), W, 0.0)
    if band:                                                                       # trade only when the wanted weight has moved by more than the band
        H = np.zeros_like(W)
        for d in range(1, m): H[:, d] = np.where((np.abs(W[:, d] - H[:, d - 1]) > band) | (W[:, d] == 0), W[:, d], H[:, d - 1])
        W = H
    tv = np.abs(np.diff(W, axis=1, prepend=0)).sum(0); return np.nansum(W * np.nan_to_num(ret), 0) - np.nansum(W * fund, 0) - tv * cost, tv, W.sum(0), np.abs(W).sum(0)
def stats(r, blocks=28, B=5000, seed=5):
    r = np.asarray(r); eq = np.cumprod(1 + r); dd = 1 - (eq / np.maximum.accumulate(np.r_[1, eq])[1:]); g = np.arange(len(r)) // blocks; s = np.bincount(g, r); k = np.bincount(g).astype(float); ix = np.random.default_rng(seed).integers(0, len(s), (B, len(s)))
    p = float((1 + (s[ix].sum(1) <= 0).sum()) / (B + 1)); return dict(sharpe=float(r.mean() / r.std() * 365 ** .5), year=float(r.mean() * 365), vol=float(r.std() * 365 ** .5), mdd=float(dd.max()), x=float(eq[-1]), p=p, days=len(r))
def fmt(s): return f"Sharpe {s['sharpe']:+.2f} year {s['year']*100:+.0f}% vol {s['vol']*100:.0f}% worst fall {s['mdd']*100:.0f}% x{s['x']:.2f} p={s['p']:.4f} ({s['days']} d)"
