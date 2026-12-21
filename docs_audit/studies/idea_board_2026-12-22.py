"""THE IDEA BOARD'S UNTESTED IDEAS (on the board since Nov 28), each with its written rule, both sides, 24 coins, Jan 2023 - Nov 2026, 0.25% costs + funding, one trade per coin a day.
Two standard exits: B = +2% target, stop 1.25 x the daily move (1.5-4%), 48 h (the Arbiter's shape); T = the same stop trailed 3 stops behind, 7 days.
RULE fixed before the run: an idea is 'worth a second look' only if one exit has mean > 0 with p x 24 <= 0.05 (6 ideas x 2 sides x 2 exits, 7-day blocks); otherwise 'not an edge'.
Token unlocks stay open: no free unlock history for these years. usage: raw metrics_dir"""
import sys, os, numpy as np, pandas as pd, importlib.util
sp = importlib.util.spec_from_file_location("e3", __file__.replace("idea_board", "edge3_lib")); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E); X = E.X
S, Z, FR, F8, rk = X.load(sys.argv[1], 60); k = [S.index(s) for s in X.OLD24]; S = [S[i] for i in k]; O, Hh, L, C, V = (Z[q][k].astype(float) for q in ("O", "H", "L", "C", "V")); CF = np.cumsum(FR[k], 1).astype(float); n = len(S); sh = X.sh; Cp = sh(C); lc = np.log(Cp); dv = X.roll(lc - sh(lc), 24, "std", 20) * 24 ** .5; SS = np.clip(1.25 * dv, .015, .04)
day = np.arange(X.NH) // 24; hod = np.arange(X.NH) % 24; dow = ((X.T0 // 86400 + day) + 3) % 7; edge = lambda c: c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1)
def dly(x, how): d = getattr(np, how)(x[:, :X.NH // 24 * 24].reshape(n, -1, 24), 2); return np.repeat(np.concatenate([np.full((n, 1), np.nan), d[:, :-1]], 1), 24, 1)[:, :X.NH]      # yesterday's value, all day
with np.errstate(all="ignore"):
    import warnings; warnings.simplefilter("ignore"); ph, pl = dly(Hh, "nanmax"), dly(L, "nanmin"); hp, lp = sh(Hh), sh(L); tp = (Hh + L + C) / 3
wk = (X.T0 // 86400 + day + 3) // 7; cv, cp = np.nancumsum(np.nan_to_num(V), 1), np.nancumsum(np.nan_to_num(V * tp), 1); st = np.maximum.accumulate(np.where(np.r_[True, wk[1:] != wk[:-1]], np.arange(X.NH), 0)); v0 = np.where(st > 0, cv[:, st - 1], 0); p0 = np.where(st > 0, cp[:, st - 1], 0); av = sh((cp - p0) / np.maximum(cv - v0, 1e-9)); c2 = sh(Cp); a2 = sh(av)
r24 = lc - sh(lc, 24); oi = np.full((n, X.NH), np.nan)
for i, s in enumerate(S):
    P = [np.load(f"{sys.argv[2]}/m_{s[:-4]}_{d.date()}.npy") for d in pd.date_range("2022-12-01", "2026-11-30") if os.path.exists(f"{sys.argv[2]}/m_{s[:-4]}_{d.date()}.npy")]; m = np.vstack([p for p in P if p.ndim == 2 and p.shape[1] == 5 and len(p)]); m = m[np.argsort(m[:, 0])]; m = m[m[:, 1] > 0]; hh = X.T0 + np.arange(X.NH) * 3600; j = np.searchsorted(m[:, 0], hh, side="right") - 1; g = (j >= 0) & (hh - m[np.clip(j, 0, None), 0] <= 3 * 3600); oi[i, g] = m[j[g], 1]
o24 = np.log(oi) - sh(np.log(oi), 24); hi24, lo24 = X.roll(sh(Hh, 2), 24, "max"), X.roll(sh(L, 2), 24, "min")
# volume profile: the price band (0.5% wide) of the last 7 days with the most volume, recomputed every 6 hours
poc = np.full((n, X.NH), np.nan)
for i in range(n):
    for d in range(X.hr("2022-12-20"), X.NH, 6):
        w = slice(d - 168, d); p, v = tp[i, w], V[i, w]; g = np.isfinite(p) & np.isfinite(v)
        if g.sum() > 120: b = np.round(np.log(p[g]) / .005).astype(int); u, q = np.unique(b, return_inverse=True); poc[i, d:d + 6] = np.exp(u[np.argmax(np.bincount(q, v[g]))] * .005)
wkend = (dow >= 5)
I = {"previous-day high/low sweep and reclaim": (edge((lp < pl) & (Cp > pl)), edge((hp > ph) & (Cp < ph))), "open-interest divergence (price up, open interest falling = short; reverse = long)": (edge((r24 < -.03) & (o24 < -.05)), edge((r24 > .03) & (o24 < -.05))),
     "open interest confirms (new money with the move)": (edge((r24 > .03) & (o24 > .05)), edge((r24 < -.03) & (o24 > .05))), "weekly anchored VWAP reclaim": ((Cp > av) & (c2 <= a2), (Cp < av) & (c2 >= a2)), "volume-profile rejection (touch of the busiest price, close back)": (edge((lp < poc) & (Cp > poc * 1.003)), edge((hp > poc) & (Cp < poc / 1.003))), "weekend breakouts": (edge(Cp > hi24) & wkend, edge(Cp < lo24) & wkend)}
lo, end = X.hr("2023-01-01"), X.hr("2026-11-20"); print(__doc__.split("\n")[0])
for nm, (a, b) in I.items():
    for sd, sg in ((1, a), (-1, b)):
        si, di = X.entries(sg & (SS > 0), lo, end); line = f"{nm[:62]:62s} {'long ' if sd > 0 else 'short'}"
        for t, kk, tg, mh in (("B", 0., .02, 48), ("T", 3., 0., 168)):
            q = np.array([E.sim2(O[s], Hh[s], L[s], C[s], d, sd, SS[s, d], kk, tg, mh) for s, d in zip(si, di)]); ok = np.isfinite(q[:, 0]) & (q[:, 1] >= 0); x = q[ok, 1].astype(int); r = q[ok, 0] - X.FEE - sd * (CF[si[ok], x] - CF[si[ok], di[ok] - 1]); p, _ = X.boot(r, di[ok] // 24, 2000, 7); line += f" | {t}: n={ok.sum():6d} {r.mean()*100:+.2f}% p={p:.3f}{' SECOND LOOK' if 24 * p <= .05 and r.mean() > 0 else ''}"
        print(line)
