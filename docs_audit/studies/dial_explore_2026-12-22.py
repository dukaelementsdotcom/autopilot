"""EXPLORATION on used data (24 coins, 2023-01..2026-11). Proves nothing."""
import sys, numpy as np, pandas as pd, importlib.util
def imp(n, f): sp = importlib.util.spec_from_file_location(n, __file__.replace("dial_explore", f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
X = imp("lib", "long_edge2_lib"); D = imp("d", "dial_lib"); S, Z, FR, F8, rk = X.load(sys.argv[1], 60); k = [S.index(s) for s in X.OLD24]; O, C, FR = Z["O"][k].astype(float), Z["C"][k].astype(float), FR[k].astype(float)
op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); a, b = X.hr("2023-01-01") // 24, X.hr("2026-11-20") // 24; n = len(k); T, vol, f = G["trend"], G["vol"], G["fund"]; bt = cl[0]; m50 = pd.Series(bt).shift(1).rolling(50).mean().values; r28 = G["r28"][0]
reg = np.where(r28 > .05, 0, np.where(r28 < -.05, 2, 1)); ann = .40 / 365 ** .5                        # each coin's risk target; the book is spread over the coins
live = np.isfinite(T) & np.isfinite(vol); N = np.maximum(live.sum(0), 1); iv = ann / vol / N ** .5 / 1.0
def show(t, W, **kw):
    r, tv, net, gr = D.port(op, fd, W, **kw); q = slice(a, b); s = D.stats(r[q]); R = [r[q][reg[q] == g] for g in range(3)]; yr = [D.stats(r[X.hr(f"{y}-01-01") // 24:X.hr(f"{y + 1}-01-01") // 24 if y < 2026 else b])["sharpe"] for y in range(2023, 2027)]
    print(f"{t:44s} {D.fmt(s)} | rising {R[0].mean()*36500:+.0f}%/y flat {R[1].mean()*36500:+.0f} falling {R[2].mean()*36500:+.0f} | years {' '.join(f'{v:+.1f}' for v in yr)} | turn/day {tv[q].mean():.2f} gross {gr[q].mean():.2f}")
    return r
mkt = np.nanmean(np.where(live, T, np.nan), 0); xs = T - mkt; cr = np.where(live, f, np.nan); cz = -(cr - np.nanmean(cr, 0)) / (np.nanstd(cr, 0) + 1e-9); cz = np.clip(np.nan_to_num(cz), -2, 2) / 2; ca = -np.clip((f - .11) / .3, -1, 1)
show("hold everything (long)", iv * live); show("trend per coin", iv * T); show("trend per coin, band", iv * T, band=.02); show("market trend only (same lean every coin)", iv * mkt * live); show("Bitcoin trend decides all", iv * T[0] * live)
show("coin vs market trend", iv * xs); show("crowd (cheap funding long, dear short)", iv * cz * live); show("crowd vs a normal rate", iv * np.nan_to_num(ca) * live)
show("trend + crowd", iv * (T + .5 * cz) * live, band=.02); show("market trend + crowd", iv * (mkt + .5 * cz) * live, band=.02)
calm = np.clip(.035 / vol, 0, 1.5); show("trend, calm coins heavier", iv * calm * T, band=.02); show("trend + crowd, calm heavier", iv * calm * (T + .5 * cz) * live, band=.02)
for L in D.LOOKS:
    lc = pd.DataFrame(np.log(cl).T).shift(1); x = (((lc - lc.shift(L)) / (pd.DataFrame(vol.T) * L ** .5)).clip(-1.5, 1.5) / 1.5).values.T; show(f"trend {L} days alone", iv * x, band=.02)
long_, short_ = np.maximum(T, 0), np.minimum(T, 0); show("trend, long part", iv * long_, band=.02); show("trend, short part", iv * short_, band=.02)
