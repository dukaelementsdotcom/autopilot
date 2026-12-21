"""THE LAST TWO BOARD IDEAS, both sides (the tournament had tried them as longs only): same harness, costs and rule as idea_board_2026-12-22.py; tests now 32 (8 ideas x 2 sides x 2 exits), so the bar is p x 32 <= 0.05.
squeeze breakout: Bollinger bands (20 h, 2 sd) inside Keltner channels (20 h, 1.5 x average range) for at least 6 hours, then the close leaves the Bollinger band = trade that way.
BTC lead-lag: Bitcoin moved 1.5% or more in 3 hours and the coin moved less than a third of that = trade the coin in Bitcoin's direction.   usage: raw"""
import sys, os, numpy as np, pandas as pd, importlib.util
sp = importlib.util.spec_from_file_location("e3", __file__.replace("idea_board_last2", "edge3_lib")); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E); X = E.X
S, Z, FR, F8, rk = X.load(sys.argv[1], 60); k = [S.index(s) for s in X.OLD24]; S = [S[i] for i in k]; O, Hh, L, C, V = (Z[q][k].astype(float) for q in ("O", "H", "L", "C", "V")); CF = np.cumsum(FR[k], 1).astype(float); n = len(S); sh = X.sh; Cp = sh(C); lc = np.log(Cp); dv = X.roll(lc - sh(lc), 24, "std", 20) * 24 ** .5; SS = np.clip(1.25 * dv, .015, .04)
day = np.arange(X.NH) // 24; hod = np.arange(X.NH) % 24; dow = ((X.T0 // 86400 + day) + 3) % 7; edge = lambda c: c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1)
def dly(x, how): d = getattr(np, how)(x[:, :X.NH // 24 * 24].reshape(n, -1, 24), 2); return np.repeat(np.concatenate([np.full((n, 1), np.nan), d[:, :-1]], 1), 24, 1)[:, :X.NH]      # yesterday's value, all day
with np.errstate(all="ignore"):
    import warnings; warnings.simplefilter("ignore"); ph, pl = dly(Hh, "nanmax"), dly(L, "nanmin"); hp, lp = sh(Hh), sh(L); tp = (Hh + L + C) / 3
wk = (X.T0 // 86400 + day + 3) // 7; cv, cp = np.nancumsum(np.nan_to_num(V), 1), np.nancumsum(np.nan_to_num(V * tp), 1); st = np.maximum.accumulate(np.where(np.r_[True, wk[1:] != wk[:-1]], np.arange(X.NH), 0)); v0 = np.where(st > 0, cv[:, st - 1], 0); p0 = np.where(st > 0, cp[:, st - 1], 0); av = sh((cp - p0) / np.maximum(cv - v0, 1e-9)); c2 = sh(Cp); a2 = sh(av)
cs, hs, ls = pd.DataFrame(Cp.T), pd.DataFrame(sh(Hh).T), pd.DataFrame(sh(L).T); ma, sd_ = cs.rolling(20).mean(), cs.rolling(20).std(); atr = np.maximum(hs - ls, np.maximum((hs - cs.shift(1)).abs(), (ls - cs.shift(1)).abs())).rolling(20).mean()
sq = ((2 * sd_ < 1.5 * atr).astype(float).rolling(6).min().shift(1) == 1).values.T; up, dn = (ma + 2 * sd_).shift(1).values.T, (ma - 2 * sd_).shift(1).values.T
b = S.index("BTCUSDT"); m3 = lc - sh(lc, 3); B3 = m3[b][None, :]; nb = np.ones((n, 1), bool); nb[b] = False
I = {"volatility squeeze breakout": (edge(sq & (Cp > up)), edge(sq & (Cp < dn))), "BTC lead-lag (follow Bitcoin)": (edge((B3 > .015) & (m3 < B3 / 3)) & nb, edge((B3 < -.015) & (m3 > B3 / 3)) & nb)}
lo, end = X.hr("2023-01-01"), X.hr("2026-11-20"); print(__doc__.split("\n")[0])
for nm, (a, b) in I.items():
    for sd, sg in ((1, a), (-1, b)):
        si, di = X.entries(sg & (SS > 0), lo, end); line = f"{nm[:62]:62s} {'long ' if sd > 0 else 'short'}"
        for t, kk, tg, mh in (("B", 0., .02, 48), ("T", 3., 0., 168)):
            q = np.array([E.sim2(O[s], Hh[s], L[s], C[s], d, sd, SS[s, d], kk, tg, mh) for s, d in zip(si, di)]); ok = np.isfinite(q[:, 0]) & (q[:, 1] >= 0); x = q[ok, 1].astype(int); r = q[ok, 0] - X.FEE - sd * (CF[si[ok], x] - CF[si[ok], di[ok] - 1]); p, _ = X.boot(r, di[ok] // 24, 2000, 7); line += f" | {t}: n={ok.sum():6d} {r.mean()*100:+.2f}% p={p:.3f}{' SECOND LOOK' if 32 * p <= .05 and r.mean() > 0 else ''}"
        print(line)
