"""CALM TREND, CONFIRMATION. FROZEN AND COMMITTED BEFORE THE UNTOUCHED DATA WAS READ FOR THIS IDEA (see the git history).

WHY it should work: at 20x a stop cannot be wider than about 4%. In a wild coin that is inside one day's noise, so trends get stopped out at random; in a CALM
coin (daily move <= 2.5%) a 4% stop is outside the noise, and a trailed trade can ride a trend for weeks.
CALM = the coin's last 7 days of hourly moves, scaled to a day, <= 2.5%.
 LONG : first close above the 7-day (168 h) high, Bitcoin ABOVE its 50-day average.
 SHORT: first close below the 7-day low, Bitcoin BELOW its 50-day average, and the crowd still paying to be long (last settled funding >= +0.009% per 8 h).
 Exit both: stop 4%, trailed 8% behind the best price (raised only after a bar closes), 30 days at most. Entry = open of the next hour. One trade per coin at a time.
DATA the exploration never used: T = 2020-03 .. 2022-12 every coin; N = 2023-01 .. 2026-10 only coins outside the 24 explored ones. Each day only the top 40 by
the dollar volume of the 30 days before (delisted coins included; no stablecoins, metals, stocks, indices). Costs 0.25% + funding really paid / received.
PASS (per side, all): 28-day-block bootstrap p after HOLM OVER 4 TESTS (these two + the two trapped-short tests that failed on the same data) <= 0.05;
mean > 0 in T and in N; >= 3 of 4 equal periods > 0; >= 30 entry days; > 0 one hour late; > 0 without its best 1% of trades.
Not part of the pass: the same rule in coins that are NOT calm (the mechanism says it must be worse), and by market state."""
import sys, json, numpy as np, importlib.util
sp = importlib.util.spec_from_file_location("e3", __file__.replace("edge3_calm_confirm", "edge3_lib")); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E); X = E.X
S, Z, FR, F8, rk = X.load(sys.argv[1], 40); O, Hh, L, C = (Z[k].astype(float) for k in ("O", "H", "L", "C")); CF = np.cumsum(FR, 1).astype(float); b = S.index("BTCUSDT"); n = len(S); stocks = set(sys.argv[2].split(","))
uni = np.repeat(rk <= 40, 24, axis=1)[:, :X.NH] & ~np.array([s[:-4] in stocks for s in S])[:, None]; old = np.array([s in X.OLD24 for s in S])
Cp = X.sh(C); lc = np.log(Cp); dv = X.roll(lc - X.sh(lc), 168, "std", 120) * 24 ** .5; btc = np.tile(Cp[b] > X.roll(Cp[b:b + 1], 1200, "mean", 960)[0], (n, 1)); kn = np.isfinite(X.roll(Cp[b:b + 1], 1200, "mean", 960)[0])[None]
edge = lambda c: c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1); lo, mid, end = X.hr("2020-03-01"), X.hr("2023-01-01"), X.hr("2026-11-01")
setm = np.zeros((n, X.NH), bool); setm[:, lo:mid] = True; setm[~old, mid:end] = True; st = np.where(btc[0], 0, 2) + (np.asarray(E.pd.Series(X.roll((lc - X.sh(lc))[b:b + 1], 24, "std", 20)[0]).rolling(2160, min_periods=500).rank(pct=True)) >= .7)
raw = {"LONG": (1, edge(Cp > X.roll(X.sh(Hh, 2), 168, "max")) & btc & kn), "SHORT": (-1, edge(Cp < X.roll(X.sh(L, 2), 168, "min")) & ~btc & kn & (F8 >= .9e-4))}
def run(sd, sg, late=0, S_=.04, k=2.0, mh=720):
    si, di, xi, nt = [], [], [], []; sg = sg & uni & setm
    for s in range(n):
        d = lo
        for e in np.flatnonzero(sg[s]):
            if e < d: continue
            g, x = E.sim2(O[s], Hh[s], L[s], C[s], e + late, sd, S_, k, 0.0, mh)
            if x >= 0 and g == g: si.append(s); di.append(e); xi.append(x); nt.append(g - X.FEE - sd * (CF[s, x] - CF[s, e + late - 1])); d = x + 1
    return np.array(si), np.array(di), np.array(xi), np.array(nt)
def d_(nt, di): 
    if len(nt) < 5: return f"n={len(nt)}"
    p, l5 = X.boot(nt, di // 24, 5000, 28); return f"n={len(nt):4d} days={len(np.unique(di//24)):4d} mean={nt.mean()*100:+.2f}% win={np.mean(nt>0)*100:.0f}% low5={l5*100:+.2f}% p={p:.4f}"
out = {}; P = {"trapped A": .3325, "trapped B": .2823}
for nm, (sd, sg) in raw.items():
    si, di, xi, nt = run(sd, sg & (dv <= .025)); T_ = di < mid; P[nm], l5 = X.boot(nt, di // 24, 5000, 28); q = np.linspace(di.min(), di.max() + 1, 5); per = [float(nt[(di >= u) & (di < v)].mean()) if ((di >= u) & (di < v)).any() else None for u, v in zip(q[:-1], q[1:])]
    late = run(sd, sg & (dv <= .025), 1)[3]; trim = np.sort(nt)[:-max(1, len(nt) // 100)]
    print(f"\n{nm}: POOLED {d_(nt, di)}\n   T 2020-22   {d_(nt[T_], di[T_])}\n   N new coins {d_(nt[~T_], di[~T_])}\n   periods {[None if v is None else round(v*100,2) for v in per]} | late {late.mean()*100:+.2f}% | without best 1% {trim.mean()*100:+.2f}% | median hold {np.median(xi-di):.0f} h | coins {len(set(si))}")
    for a, u in ((.025, .035), (.035, .05), (.05, 9)): c = run(sd, sg & (dv > a) & (dv <= u)); print(f"   NOT calm, daily move {a:.1%}-{u:.1%}: {d_(c[3], c[1])}")
    for g, nn in enumerate(("up-calm", "up-wild", "down-calm", "down-wild")):
        if (st[di] == g).any(): print(f"   {nn}: {d_(nt[st[di]==g], di[st[di]==g])}")
    out[nm] = dict(p=P[nm], n=len(nt), mean=float(nt.mean()), T=float(nt[T_].mean()), N=float(nt[~T_].mean()), per=per, late=float(late.mean()), trim=float(trim.mean()), days=int(len(np.unique(di // 24))))
    np.save(sys.argv[3] + f"/calm_{nm}.npy", np.column_stack([si, di, xi, nt]))
mx = 0; hol = {}
for r, (k, p) in enumerate(sorted(P.items(), key=lambda z: z[1])): mx = max(mx, min(1, p * (4 - r))); hol[k] = mx
for nm, o in out.items():
    ch = {"holm(4)<=0.05": hol[nm] <= .05, "T>0": o["T"] > 0, "N>0": o["N"] > 0, "3 of 4 periods": sum(1 for v in o["per"] if v and v > 0) >= 3, "30 days": o["days"] >= 30, "late>0": o["late"] > 0, "without best 1%>0": o["trim"] > 0}; o.update(holm=hol[nm], checks=ch); o["pass"] = all(ch.values()); print("\n", nm, "Holm p", round(hol[nm], 4), ch, "=> PASS" if o["pass"] else "=> no")
json.dump(out, open(sys.argv[4], "w"), indent=1, default=str)
