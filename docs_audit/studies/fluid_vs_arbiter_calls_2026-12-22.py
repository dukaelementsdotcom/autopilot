"""Does the Fluid lean (frozen before, no fitting here) separate the ARBITER'S OWN calls? Every scored candidate Aug 21 - Dec 19 2026, both sides; a call is WITH the lean when its side equals the sign of the
coin's book weight that morning. usage: raw spot stocks edge memory.json hist.jsonl ledger.jsonl [edge/dec daily files]"""
import sys, json, os, glob, numpy as np, pandas as pd
src = open(__file__.replace("fluid_vs_arbiter_calls", "fluid3")).read().split("S, Z, FR, F8, rk = X.load(sys.argv[1], 60)")[0]; g = {"__name__": "x", "__file__": __file__.replace("fluid_vs_arbiter_calls", "fluid3")}; exec(compile(src, "f", "exec"), g); X, D, M, longs, held = (g[k] for k in ("X", "D", "M", "longs", "held")); sys.path.insert(0, "/home/claude/autopilot"); from rm import config as C_, layers as LY
E = sys.argv[4]; coins = [c for c in C_.COINS if c not in C_.DEAD]; t0 = int(pd.Timestamp("2025-06-01", tz="UTC").timestamp()); ND = 570; n = len(coins); O, C, V, TB, FR = (np.full((n, ND * 24), np.nan) for _ in range(5)); FR[:] = 0
for i, c in enumerate(coins):
    a = np.load(f"{E}/raw/{c}USDT_k.npy"); dec = [np.load(f) for f in sorted(glob.glob(f"{E}/dec/{c}_*.npy"))]; dec = np.vstack([d for d in dec if len(d)]) if any(len(d) for d in dec) else np.zeros((0, 5))
    for z, full in ((a, True), (dec, False)):
        ix = ((z[:, 0] - t0) // 3600).astype(int); ok = (ix >= 0) & (ix < ND * 24); O[i, ix[ok]] = z[ok, 1]; C[i, ix[ok]] = z[ok, 4]
        if full: V[i, ix[ok]] = z[ok, 5]; TB[i, ix[ok]] = z[ok, 6]
    f = np.load(f"{E}/raw/{c}USDT_f.npy"); ix = np.round((f[:, 0] - t0) / 3600).astype(int); ok = (ix >= 0) & (ix < ND * 24); np.add.at(FR[i], ix[ok], f[ok, 1])
last = (int(pd.Timestamp("2026-12-01", tz="UTC").timestamp()) - t0) // 3600          # the daily December files have no volume here: November's last week is carried on
for z in (V, TB): z[:, last:last + 480] = np.tile(z[:, last - 168:last], (1, 3))[:, :480]
op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); live = np.isfinite(G["trend"]) & np.isfinite(G["vol"]); dv = M.daysum(V); rk = pd.DataFrame(pd.DataFrame(np.where(dv > 0, dv, np.nan).T).rolling(30, min_periods=20).mean().shift(1).values.T).rank(ascending=False).values
ALL = longs(G, live) + 2 * M.weights(M.parts(G, dv, M.daysum(TB), live), G["vol"], live); lean = ALL / (.40 / 365 ** .5 / G["vol"] / np.maximum(live.sum(0), 1) ** .5)
R = json.load(open(sys.argv[5]))["referee"]; rows = {}
for f in sys.argv[6:8]:
    for l in open(f): x = json.loads(l); rows[(x["coin"], x["side"], x["t"])] = x
for x in R["ledger"]: rows[(x["coin"], x["side"], x["t"])] = x
Q = [x for x in rows.values() if x.get("y") is not None and x.get("ret") is not None and x["coin"] in coins and x.get("fams")]; ci = {c: i for i, c in enumerate(coins)}
s = np.array([lean[ci[x["coin"]], (x["t"] - t0) // 86400] * (1 if x["side"] == "long" else -1) if (x["t"] - t0) // 86400 < 567 else np.nan for x in Q]); t = np.array([x["t"] for x in Q]); ret = np.array([x["ret"] for x in Q], float); hist = np.array([bool(x.get("hist")) for x in Q]); old = np.array([x["y"] == 1 and abs(x["ret"] - .019) < 1e-6 for x in Q]); ret = np.where((t <= t[old].max()) & ~hist, ret - .0015, ret); side = np.array([x["side"] for x in Q]); reg = np.array([x.get("reg") for x in Q]); ok = np.isfinite(s); print(ok.sum(), "calls")
def line(nm, m):
    a = m & ok; p, l5 = X.boot(ret[a], t[a] // 86400, 2000, 3); print(f"  {nm:44s} n={a.sum():6d} days={len(np.unique(t[a]//86400)):3d} avg {ret[a].mean()*100:+.2f}% p={p:.3f}")
for sd in ("long", "short"):
    print(sd.upper()); line("against the lean", (side == sd) & (s < -.05)); line("no clear lean", (side == sd) & (abs(s) <= .05)); line("with the lean", (side == sd) & (s > .05)); line("strongly with the lean (> 0.3)", (side == sd) & (s > .3))
for rg in ("up-calm", "up-wild", "down-calm", "down-wild"): print(rg.upper()); line("with the lean (either side)", (reg == rg) & (s > .05)); line("against", (reg == rg) & (s < -.05))
gr = np.array([((x.get("cp") or {}).get("champion") or {}).get("g") in ("A", "B") for x in Q]); print("THE ARBITER'S GRADED CALLS"); line("all graded", gr); line("graded, with the lean", gr & (s > .05)); line("graded, against", gr & (s < -.05))
U = [dict(x, cp={**(x.get("cp") or {}), "sig-fluid": {"p": float(1 / (1 + np.exp(-(np.log(np.clip(x["prob"], 1e-3, .999) / (1 - np.clip(x["prob"], 1e-3, .999))) + np.clip(v, -1, 1)))))}}) for x, v in zip(Q, s) if np.isfinite(v) and x.get("prob")]
for nm, sub in (("all rows", U), ("live ledger only", [x for x in U if not x.get("hist")])): r = LY.walk_forward(sub, [], ["sig-fluid"]); print("add-on test,", nm, {k: r.get(k) for k in ("moves", "gain", "t", "p", "folds", "callsPerDay", "earnPerDay")})
