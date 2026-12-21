"""FLUID = the Dial's long half + the frozen calm-trend SHORT (rm/calmtrend.py) as its short arm: 0.5x of the account a trade (2% at the 4% stop), 5 at most.
Reported per era and market type. F was already used to judge each arm once; this only asks whether they fit together. E = explored years."""
import sys, numpy as np, pandas as pd, importlib.util
src = open(__file__.replace("dial_fluid", "dial_break")).read().split('line("AS FROZEN"')[0]; g = {"__name__": "x", "__file__": __file__.replace("dial_fluid", "dial_break")}; exec(compile(src, "b", "exec"), g); KEEP, X, D, run = g["KEEP"], g["X"], g["D"], g["run"]
sp = importlib.util.spec_from_file_location("e3", __file__.replace("dial_fluid", "edge3_lib")); E3 = importlib.util.module_from_spec(sp); sp.loader.exec_module(E3)
import gc
LONG = {z[0]: run(z) for z in KEEP if z[0][0] != "P"}; REG = {}
for z in KEEP:
    if z[0][0] == "P": continue
    q = D.signals(*D.daily(z[1][z[5]:z[5] + 1], z[2][z[5]:z[5] + 1], z[3][z[5]:z[5] + 1])[1:])["r28"][0][z[6]:z[7]]; REG[z[0]] = np.where(q > .05, 0, np.where(q < -.05, 2, 1))
KEEP = [(z[0], None, None, None, None, None, z[6], z[7]) for z in KEEP]; run.__globals__.clear() if False else None
for q in ("KEEP", "Z", "O", "C", "FR", "F8", "acc", "g"): g.pop(q, None)
run = None; src = None; gc.collect(); print("long arm ready", flush=True)
S, Z, FR, F8, rk = X.load(sys.argv[1], 40); Z.pop("V"); Z.pop("TB"); no = set(sys.argv[3].split(",")) | {"BZ", "CL"}; O, Hh, L, C = (Z.pop(q).astype(np.float64) for q in ("O", "H", "L", "C")); CF = np.cumsum(FR, 1).astype(float); n = len(S); b = S.index("BTCUSDT"); Cp = X.sh(C); lc = np.log(Cp); dv = X.roll(lc - X.sh(lc), 168, "std", 120) * 24 ** .5
m50 = X.roll(Cp[b:b + 1], 1200, "mean", 960)[0]; c = Cp < X.roll(X.sh(L, 2), 168, "min"); sg = c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1) & (Cp[b] < m50)[None] & (F8 >= .9e-4) & (dv <= .025) & np.repeat(rk <= 40, 24, 1)[:, :X.NH] & ~np.array([s[:-4] in no for s in S])[:, None]
def shorts(ok, lo, hi):
    T = []
    for s in np.flatnonzero(ok):
        d = lo * 24
        for e in np.flatnonzero(sg[s, :hi * 24]):
            if e < d: continue
            gg, x = E3.sim2(O[s], Hh[s], L[s], C[s], e, -1, .04, 2.0, 0.0, 720)
            if x >= 0 and gg == gg: T.append((dv[s, e], e, x, s, gg)); d = x + 1
    T.sort(key=lambda t: (t[1], t[0])); op, r = [], np.zeros(X.NH // 24 + 1); k = 0
    for v, e, x, s, gg in T:
        op = [y for y in op if y >= e]
        if len(op) >= 5: continue
        op.append(x); k += 1; pr = O[s, e]; d = e // 24                                                                 # marked every midnight, the exit at its real price
        while True:
            end = (d + 1) * 24; last = end > x; q = O[s, e] * (1 - gg) if last else C[s, end - 1]; q = q if q == q else pr; r[d] += -.5 * (q - pr) / O[s, e]; pr = q; d += 1
            if last: break
        r[e // 24] -= .5 * .00125; r[x // 24] -= .5 * .00125; r[x // 24] += .5 * (CF[s, x] - CF[s, e - 1])
    return r[lo:hi], k
old = np.array([s in X.OLD24 for s in S]); tot = []
for z in KEEP:
    if z[0][0] == "P": continue
    lo, hi = z[6], z[7]; L_ = LONG[z[0]]; reg = REG[z[0]]; S_, k = shorts(np.ones(n, bool) if z[0][0] == "F" else old, lo, hi); print("\n" + z[0], k, "shorts"); np.save(sys.argv[4] + f"/short_{z[0][0]}.npy", S_)
    for t, r in (("long arm (Dial)", L_), ("short arm (calm trend)", S_), ("FLUID = both", L_ + S_)): print(f"  {t:24s} {D.fmt(D.stats(r))} | a year: rising {r[reg==0].mean()*36500:+.0f}% flat {r[reg==1].mean()*36500:+.0f}% falling {r[reg==2].mean()*36500:+.0f}%")
    y = pd.to_datetime((X.T0 // 86400 + np.arange(lo, hi)) * 86400, unit="s").year; r = L_ + S_; print("   FLUID by year:", " ".join(f"{q}: {((1+r[y==q]).prod()-1)*100:+.0f}% (longs {((1+L_[y==q]).prod()-1)*100:+.0f}, shorts {((1+S_[y==q]).prod()-1)*100:+.0f})" for q in np.unique(y)), "| both arms move together:", round(float(np.corrcoef(L_, S_)[0, 1]), 2))
