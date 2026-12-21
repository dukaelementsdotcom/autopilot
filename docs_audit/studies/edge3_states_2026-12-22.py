import sys, pickle, os, numpy as np, importlib.util
sp = importlib.util.spec_from_file_location("e3", __file__.replace("edge3_states", "edge3_lib")); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E)
R = E.build(sys.argv[1], 40, set(sys.argv[2].split(","))); M, K, ds, old = R["M"], R["K"], R["ds"], R["old"]; X = R["X"]; X_ = R.pop("X"); pickle.dump(R, open(sys.argv[3], "wb")); R["X"] = X_
print(len(R["S"]), "coins", len(ds), "times")
disc = old[:, None] & ((ds >= X.hr("2023-01-01")) & (ds < X.hr("2026-11-20")))[None]      # EXPLORATION set only
def show(t, m):
    print(f"{t:34s}", " | ".join(f"{p}: " + ("-" if (e := E.ev(R, disc & m, p, 600)) is None else f"{e[2]*100:+.2f} p{e[3]:.2f}") for p in R["pay"]), f"| n {int((disc & m & R['uni']).sum())}")
up, wild = M["tr50"] > 0, M["volpct"] >= .7
for t, m in (("ALL", up | ~up), ("up-calm", up & ~wild), ("up-wild", up & wild), ("down-calm", ~up & ~wild), ("down-wild", ~up & wild)): show(t, np.broadcast_to(m, disc.shape))
for f in ("tr200", "volpct", "btc24", "btc7d", "btc30d", "breadth", "mktfund", "negfund", "mkt24", "disp24"):
    v = M[f]; q = np.nanquantile(v[disc.any(0)], [.1, .3, .7, .9]); print()
    for i, (a, b) in enumerate(zip([-np.inf, *q], [*q, np.inf])): show(f"{f} {'lowest10 low20 mid40 high20 top10'.split()[i]}", np.broadcast_to((v > a) & (v <= b), disc.shape))
for f, v in K.items():
    q = np.nanquantile(v[disc & R["uni"]], [.1, .3, .7, .9]); print()
    for i, (a, b) in enumerate(zip([-np.inf, *q], [*q, np.inf])): show(f"coin {f} {'lowest10 low20 mid40 high20 top10'.split()[i]}", (v > a) & (v <= b))
