"""EVERY MEASUREMENT WE COLLECT, EVERY HOUR, EVERY COIN (owner, Dec 22: invent how the voters should work together, longs and shorts, inside Blitz). STUDY ONLY: writes nothing live.
Each column is stored as its place among 254 equal-count steps (255 = missing): enough for tree models and rules, small enough to move. Prices are stored exactly."""
import json, time, numpy as np
from . import config as C, features, fetch_ext, fetch_more
from .judge import Judge
DROP = ("L_", "S_", "p_u_", "u_", "e_")

def data(log):
    for n, f in (("extras", fetch_ext.update), ("spot + Hyperliquid", fetch_more.update)):          # a fresh runner has no data/ext: without it the mood group is empty
        try: f(log=log)
        except Exception as e: log(n, "failed", repr(e)[:160])

def main():
    t0 = time.time(); log = lambda *a: print(*a, flush=True); data(log); P = features.build(blocks=[]); J = Judge(P)
    try:
        from . import events as EV; EV.add_features(P)
    except Exception as e: log("events skipped", repr(e)[:120])
    coins = sorted(set(map(str, J.coin))); ci = {c: i for i, c in enumerate(coins)}; cols, Q, info = [], [], {}
    for c in P.columns:
        if c in ("coin", "t") or c.startswith(DROP) or P[c].dtype.kind not in "fiub": continue
        x = P[c].values.astype(np.float32); ok = np.isfinite(x)
        if ok.mean() < .02: info[c] = "too little"; continue
        e = np.unique(np.quantile(x[ok][::7], np.linspace(0, 1, 254)[1:-1])); q = np.searchsorted(e, x, side="right").astype(np.uint8); q[~ok] = 255; cols.append(c); Q.append(q)
        yr = P.t.values // 31557600 + 1970; info[c] = {int(y): round(float(ok[yr == y].mean()), 2) for y in np.unique(yr)}; info[c]["mid"] = float(np.searchsorted(e, 0.0)) if e[0] < 0 < e[-1] else None
    log(len(cols), "columns", len(P), "rows", round(time.time() - t0), "s"); log(json.dumps({k: v for k, v in info.items()}))
    with open("labtest.npz", "wb") as f:
        np.savez_compressed(f, meta=json.dumps({"coins": coins, "cols": cols, "info": info}), c=np.array([ci[str(x)] for x in J.coin], np.int16), t=J.t.astype(np.int64), O=J.O.astype(np.float32), H=J.H.astype(np.float32), L=J.L.astype(np.float32),
                            C=J.Cl.astype(np.float32), dvol=J.dvol.astype(np.float32), qv=(P["_qv24"].values.astype(np.float32) if "_qv24" in P else np.zeros(len(P), np.float32)), Q=np.stack(Q))
    log("done", round(time.time() - t0), "s")

if __name__ == "__main__": main()
