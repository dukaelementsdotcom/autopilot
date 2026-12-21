"""THE PAIRS ARM: every day long the coins that look best and short the ones that look worst, the two sides equal in money (market-neutral). Equal mix of slow signals."""
import numpy as np, pandas as pd
def zs(x, live):
    x = np.where(live, np.asarray(x, float), np.nan)
    with np.errstate(all="ignore"): return np.clip(np.nan_to_num((x - np.nanmean(x, 0)) / (np.nanstd(x, 0) + 1e-12)), -2, 2) / 2
def parts(G, dv, tb, live):
    """dv, tb = [coin, day] dollar volume and dollars bought by aggressive buyers; column d uses days <= d-1. A part without data is left out"""
    v, b = pd.DataFrame(dv.T).shift(1), pd.DataFrame(tb.T).shift(1); P = {"trend": zs(G["trend"], live)}
    if np.isfinite(G["fund"][:, -400:]).any() and np.nanmax(np.abs(np.nan_to_num(G["fund"]))) > 0: P["crowd"] = -zs(G["fund"], live)
    if np.nansum(tb) > 0: P["buyers"] = zs((2 * b.rolling(7).sum() / v.rolling(7).sum() - 1).values.T, live)
    P["volume"] = zs((np.log(v.rolling(5).mean()) - np.log(v.rolling(60).mean())).values.T, live); return P
def weights(P, vol, live, slow=5.0):
    x = sum(P.values()) / len(P); N = np.maximum(live.sum(0), 1); x = np.where(live, x, 0.0); x = x - np.where(live, x.sum(0) / N, 0); W = np.where(live, np.nan_to_num(.40 / 365 ** .5 / vol / N ** .5 * x), 0.0); W = np.where(live, W - W.sum(0) / N, 0.0)
    return pd.DataFrame(W.T).ewm(halflife=slow).mean().values.T * live
def daysum(x): n, m = x.shape; return np.nansum(x[:, :m // 24 * 24].reshape(n, m // 24, 24), 2)
