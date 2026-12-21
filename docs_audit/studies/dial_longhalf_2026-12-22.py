"""Is the Dial's LONG half more than 'crypto went up'? (analysis after the confirmation; the long half was in its 'reported only' list, so this is evidence, not a pre-registered pass)
Compared, per era: holding every coin all the time with the same risk rule (HOLD), and the timing alpha = what is left after regressing on HOLD, 28-day blocks."""
import sys, io, contextlib, numpy as np
src = open(__file__.replace("dial_longhalf", "dial_confirm")).read()
KEEP = []
src = src.replace("def judge(", "def judge0(").replace("S, Z, FR, F8, rk = X.load", "judge = JUDGE\nS, Z, FR, F8, rk = X.load").split("r = np.concatenate([rP")[0]
def JUDGE(nm, O, C, FR, uni, b, lo, hi): KEEP.append((nm, O, C, FR, uni, b, lo, hi)); return None, None
g = {"JUDGE": JUDGE, "__name__": "x", "__file__": __file__.replace("dial_longhalf", "dial_confirm")}; exec(compile(src, "c", "exec"), g); X, D, rule, fills = g["X"], g["D"], g["rule"], g["fills"]
S_, Z, FR, F8, rk = X.load(sys.argv[1], 60); k = [S_.index(s) for s in X.OLD24]; KEEP.append(("E explored 2023-26", Z["O"][k].astype(float), Z["C"][k].astype(float), FR[k].astype(float), np.ones((24, X.NH // 24), bool), 0, X.hr("2023-01-01") // 24, X.hr("2026-11-20") // 24))
acc = {}
def ab(y, x, seed=3):
    bta = np.cov(y, x)[0, 1] / x.var(); a = y - bta * x; return bta, D.stats(a)
for nm, O, C, FRx, uni, b, lo, hi in KEEP:
    op, cl, fd = D.daily(O, C, FRx); G = D.signals(cl, fd); op = fills(O, C); q = slice(lo, hi); r28 = G["r28"][b][q]; reg = np.where(r28 > .05, 0, np.where(r28 < -.05, 2, 1)); W = rule(G, uni, b); G1 = dict(G, trend=np.where(np.isfinite(G["trend"]), 1.0, np.nan)); H = rule(G1, uni, b, "trend"); go = lambda w: D.port(op, fd, w, band=.02)[0][q]
    c = np.where(uni & np.isfinite(G["fund"]), G["fund"], np.nan); rich = np.nan_to_num(np.nanmean(c, 0)) > .05
    sh = np.minimum(W, 0); up = G["r28"][b] > 0; print("\n" + nm)
    for t, w in (("HOLD everything", H), ("long half", np.maximum(W, 0)), ("full dial", W), ("shorts", sh), ("shorts only in calm coins (<=2.5%)", sh * (G["vol"] <= .025)), ("shorts only where the crowd pays", sh * (np.nan_to_num(G["fund"]) >= .09))):
        r = go(w); s = D.stats(r); R = [r[reg == j].mean() * 36500 / max(s["vol"], 1e-9) * .4 for j in range(3)]; line = f"  {t:36s} {D.fmt(s)} | at 40% risk rising {R[0]:+.0f} flat {R[1]:+.0f} falling {R[2]:+.0f}"
        if t != "HOLD everything": be, a = ab(r, go(H)); line += f" | beta {be:.2f} alpha Sharpe {a['sharpe']:+.2f} p={a['p']:.4f}"; acc.setdefault(t, []).append((r, go(H), nm))
        print(line)
print("\nUNSEEN ERAS JOINED (F + P), each scaled to 40% risk")
for t, L in acc.items():
    L = [z for z in L if z[2][0] in "FP"]
    if any(z[0].std() == 0 for z in L): continue
    y = np.concatenate([z[0] / z[0].std() for z in L]) * .4 / 365 ** .5; x = np.concatenate([z[1] / z[1].std() for z in L]) * .4 / 365 ** .5; be, a = ab(y, x); print(f"  {t:36s} {D.fmt(D.stats(y))} | alpha over HOLD Sharpe {a['sharpe']:+.2f} p={a['p']:.4f}")
