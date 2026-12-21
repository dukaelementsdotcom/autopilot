"""Trying to BREAK the Dial's long half: best months out, best coins out, start hour, fill delay, costs, universe size, each constant moved, no crowd / no calm part, volatility guess, year by year."""
import sys, numpy as np, pandas as pd
src = open(__file__.replace("dial_break", "dial_longhalf")).read().split("acc = {}")[0]; g = {"__name__": "x", "__file__": __file__.replace("dial_break", "dial_longhalf")}; exec(compile(src, "l", "exec"), g); KEEP, X, D, fills = g["KEEP"], g["X"], g["D"], g["fills"]
def rule(G, uni, crowd=.5, calm=.035, cap=1.5, short=False, clip=2.):
    T, vol, f = G["trend"], G["vol"], G["fund"]; live = uni & np.isfinite(T) & np.isfinite(vol); N = np.maximum(live.sum(0), 1); c = np.where(live, f, np.nan)
    with np.errstate(all="ignore"): cz = -(c - np.nanmean(c, 0)) / (np.nanstd(c, 0) + 1e-9)
    cz = np.clip(np.nan_to_num(cz), -clip, clip) / clip; return np.where(live, .40 / 365 ** .5 / vol / N ** .5 * (np.clip(calm / vol, 0, cap) if calm else 1.) * np.maximum(T + crowd * cz, 0), 0.0)
def run(z, h=0, cost=D.COST, band=.02, looks=None, uni=None, shift=0, detail=False, drop=(), **kw):
    nm, O, C, FR, u, b, lo, hi = z
    if shift: O, C, FR = (np.roll(a, -shift, 1) for a in (O, C, FR)); O[:, -shift:] = np.nan; C[:, -shift:] = np.nan
    old = D.LOOKS; D.LOOKS = looks or old; op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); D.LOOKS = old; W = rule(G, u if uni is None else uni, **kw)
    if len(drop): W[list(drop)] = 0
    o = fills(O, C, h); r, tv, net, gr = D.port(o, fd, W, cost=cost, band=band); return (r[lo:hi], W[:, lo:hi], o[:, lo:hi + 1], tv[lo:hi], gr[lo:hi]) if detail else r[lo:hi]
def line(t, f):
    R = [f(z) for z in KEEP]; j = np.concatenate([R[0] / R[0].std(), R[1] / R[1].std()]) * .4 / 365 ** .5; s = D.stats(j, B=3000); print(f"{t:46s} " + " ".join(f"{z[0][0]} {D.stats(r, B=10)['sharpe']:+.2f}" for z, r in zip(KEEP, R)) + f" | unseen joined {s['sharpe']:+.2f} p={s['p']:.4f}")
line("AS FROZEN", run)
for t, kw in (("filled 1 h late", dict(h=1)), ("filled 6 h late", dict(h=6)), ("double costs", dict(cost=.0025)), ("triple costs", dict(cost=.00375)), ("day starts at 08 UTC", dict(shift=8)), ("day starts at 16 UTC", dict(shift=16)), ("no crowd part", dict(crowd=0.)), ("crowd doubled", dict(crowd=1.)), ("no calm part", dict(calm=0)), ("calm 2.5%", dict(calm=.025)), ("calm 5%", dict(calm=.05)), ("no trading band", dict(band=0.)), ("band 5%", dict(band=.05)), ("only 7-14-28 days", dict(looks=(7, 14, 28))), ("only 28-56-112 days", dict(looks=(28, 56, 112))), ("looks 10-20-40-80-160", dict(looks=(10, 20, 40, 80, 160)))): line(t, lambda z: run(z, **kw))
def nobest(z, m): r = run(z).copy(); k = np.arange(len(r)) // 28; o = np.argsort(np.bincount(k, r))[::-1][:m]; return r[~np.isin(k, o)]
for m in (1, 2, 3): line(f"without its best {m} month(s) of each era", lambda z: nobest(z, m))
def pnl(z): r, W, o, tv, gr = run(z, detail=True); q = np.nan_to_num(o[:, 1:] / o[:, :-1] - 1)[:, :W.shape[1]]; return (W[:, :q.shape[1]] * q).sum(1)
for m in (1, 3): line(f"without its best {m} coin(s) of each era", lambda z: run(z, drop=np.argsort(pnl(z))[::-1][:m]))
b = lambda z: z[5]; line("Bitcoin only", lambda z: run(z, uni=np.arange(len(z[1]))[:, None] * np.ones(z[4].shape[1])[None] == z[5]))
print("\nYEAR BY YEAR"); 
for z in KEEP:
    r, W, o, tv, gr = run(z, detail=True); t0 = (X.T0 if z[0][0] != "P" else int(pd.Timestamp("2017-08-01", tz="UTC").timestamp())) // 86400 + z[6]; y = pd.to_datetime((t0 + np.arange(len(r))) * 86400, unit="s").year
    print(z[0], " ".join(f"{q}: {((1+r[y==q]).prod()-1)*100:+.0f}%" for q in np.unique(y)), f"| invested on average {gr.mean():.2f}x of the account, at most {gr.max():.2f}x, nothing held {np.mean(gr<.02)*100:.0f}% of days, traded a day {tv.mean():.3f}, months positive {np.mean([r[i:i+28].sum()>0 for i in range(0,len(r),28)])*100:.0f}%")
