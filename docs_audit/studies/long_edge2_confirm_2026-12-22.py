"""LONG EDGE 2, step 2 = CONFIRMATION. FROZEN AND COMMITTED BEFORE THE UNTOUCHED DATA WAS OPENED (see the git history).

IDEA "trapped shorts": the crowd is short and PAYING to stay short (last settled funding <= -0.01% per 8 h) and price still breaks out to a new high, so
those shorts are under water and must buy back; Bitcoin above its 50-day average (squeezes run in a rising market, fade in a falling one).
Long at the open of the next hour. Exit: stop S = clip(the coin's daily move, 1%, 3%), trailed 4S behind the best high, longest hold 168 h.
TWO frozen variants, Holm-corrected (2): A = first close above the 72-hour high; B = first close above the 24-hour high.

UNTOUCHED DATA (the exploration used 24 coins, 2023-2026 only):
  T = 2020-03 .. 2022-12, every coin (2020-21 rise and the 2022 crash)          N = 2023-01 .. 2026-11, only coins that are NOT among those 24
  Universe each day = top 40 by dollar volume of the 30 days before (delisted coins included: no survivor bias; stablecoins, metals, stocks, indices out).
Costs 0.25% + funding really paid or received. One trade per coin per 24 h. In one bar the stop counts first.
PASS (all): pooled T+N block-bootstrap p (3-day blocks) after Holm <= 0.05; mean > 0 in T AND in N; >= 3 of 4 equal time periods positive; >= 30 days;
still > 0 when entered one hour late; still > 0 without its best 1% of trades.
Printed for understanding, not part of the pass: the same breakout WITHOUT negative funding, the same trade without the Bitcoin gate, Blitz's current exits."""
import sys, json, numpy as np, importlib.util
sp = importlib.util.spec_from_file_location("lib", __file__.replace("confirm", "lib")); X = importlib.util.module_from_spec(sp); sp.loader.exec_module(X)
S, Z, FR, F8, rk = X.load(sys.argv[1], 40); O, Hh, L, C = (Z[k] for k in ("O", "H", "L", "C")); CF = np.cumsum(FR, 1); b = S.index("BTCUSDT"); n = len(S)
STOCKS = set((sys.argv[2] if len(sys.argv) > 2 else "").split(","))
uni = np.repeat(rk <= 40, 24, axis=1)[:, :X.NH] & ~np.array([s[:-4] in STOCKS for s in S])[:, None]; old = np.array([s in X.OLD24 for s in S])
Cp = X.sh(C); lc = np.log(Cp); dv = X.roll(lc - X.sh(lc), 24, "std", 20) * 24 ** .5; Sx = np.clip(dv, .01, .03); btc50 = np.tile(Cp[b] > X.roll(Cp[b:b + 1], 1200, "mean", 960)[0], (n, 1))
edge = lambda c: c & ~np.concatenate([np.zeros((n, 1), bool), c[:, :-1]], 1); hi = lambda k: X.roll(X.sh(Hh, 2), k, "max")
lo, mid, end = X.hr("2020-03-01"), X.hr("2023-01-01"), X.hr("2026-11-20"); setm = np.zeros((n, X.NH), bool); setm[:, lo:mid] = True; setm[~old, mid:end] = True
def trades(sig, k=4.0, tgt=0.0, mh=168, late=0, S_=None, m=None):
    si, di = X.entries(sig & uni & (setm if m is None else m), lo, end); s_ = (Sx if S_ is None else S_)[si, di].astype(float); net, xb = X.run_all(si, di + late, s_, O, Hh, L, C, F8, CF, k, tgt, mh, 0, X.FEE)
    ok = np.isfinite(net) & np.isfinite(s_); return net[ok], di[ok], si[ok], xb[ok]
V = {"A 72h": edge((F8 <= -1e-4) & (Cp > hi(72)) & btc50), "B 24h": edge((F8 <= -1e-4) & (Cp > hi(24)) & btc50)}; out = {}; ps = []
for nm, sg in V.items():
    a, d, s, x = trades(sg); day = d // 24; p, l5 = X.boot(a, day); T_ = d < mid; ed = np.linspace(d.min(), d.max() + 1, 5); per = [float(a[(d >= u) & (d < v)].mean()) if ((d >= u) & (d < v)).any() else None for u, v in zip(ed[:-1], ed[1:])]
    late = trades(sg, late=1)[0]; best = np.sort(a)[:-max(1, len(a) // 100)]
    print(f"\n{nm}  POOLED {X.desc(a, day)}\n   T 2020-22   {X.desc(a[T_], day[T_])}\n   N new coins {X.desc(a[~T_], day[~T_])}\n   periods {[None if v is None else round(v*100,2) for v in per]} | one hour late {late.mean()*100:+.3f}% | hold {np.median(x-d):.0f} h median")
    out[nm] = dict(p=p, mean=float(a.mean()), T=float(a[T_].mean()), N=float(a[~T_].mean()), per=per, late=float(late.mean()), trim=float(best.mean()), days=int(len(np.unique(day))), n=len(a)); ps.append((p, nm))
    c1 = trades(sg & (dv > 0), k=0.0, tgt=0.01125, mh=9, S_=np.clip(1.25 * dv, .015, .04)); print("   Blitz's current exits:", X.desc(c1[0], c1[1] // 24))
for nm, k in (("A 72h", 72), ("B 24h", 24)):
    c = trades(edge((F8 > 0) & (Cp > hi(k)) & btc50)); print(f"{nm} CONTROL same breakout, funding POSITIVE:", X.desc(c[0], c[1] // 24)); c = trades(edge((F8 <= -1e-4) & (Cp > hi(k)) & ~btc50)); print(f"{nm} CONTROL Bitcoin BELOW its 50-day:", X.desc(c[0], c[1] // 24))
ps.sort(); hol = {}; mx = 0
for r, (p, nm) in enumerate(ps): mx = max(mx, min(1, p * (2 - r))); hol[nm] = mx
for nm, o in out.items():
    o["holm"] = hol[nm]; ch = {"holm<=0.05": hol[nm] <= .05, "T>0": o["T"] > 0, "N>0": o["N"] > 0, "3 of 4 periods": sum(1 for v in o["per"] if v and v > 0) >= 3, "30 days": o["days"] >= 30, "late>0": o["late"] > 0, "without best 1%>0": o["trim"] > 0}
    o["pass"] = all(ch.values()); print("\n", nm, "Holm p", round(hol[nm], 4), ch, "=> PASS" if o["pass"] else "=> no")
json.dump(out, open(sys.argv[3], "w"), indent=1)
