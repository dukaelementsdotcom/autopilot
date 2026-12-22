"""THE ARBITER'S CALLS OVER FOUR YEARS (owner, Dec 22: lower Blitz's falls with a long edge and sharper shorts, at 30% x 20x). STUDY ONLY: writes nothing live.
Blitz's own calls exist for a few weeks of one falling market. Here the Arbiter's brain is retrained at every step using only data before that step, then scores every hour
of the next 120 days, which it never saw. Output labtest.npz: every coin and hour with both sides' odds, each group's odds, and prices, so any entry or exit idea can be
judged on calls from rising and falling markets. Invented formulas are left out (they were found with recent data). The first 3 days of each window are dropped, because the
combiner's last labels look 48 hours ahead. Newest window first; every finished window is saved."""
import json, sys, time, numpy as np
from . import config as C, features, referee as RF
from .judge import Judge
DAY = 86400; STEP = C.HOLDOUT_DAYS * DAY; MIN_LEARN = 500 * DAY; BUDGET = 285 * 60
EXTRA = ("r24", "r72", "r168", "tr50", "p_vol24", "p_r24", "p_r72", "p_r168", "p_pos24", "p_glob", "p_topPos", "p_oi24", "p_timb4", "p_timb24", "p_basis", "p_btc_r24", "rsi14", "_qv24")

def main(folds=13):
    t0 = time.time(); log = lambda *a: print(*a, flush=True)
    from .labtest_matrix import data; data(log); J = Judge(features.build(blocks=[])); P = J.P; orig = RF.fam_cols; RF.fam_cols = lambda P_, changes=None: {k: v for k, v in orig(P_).items() if k != "invented"}
    coins = sorted(set(map(str, J.coin))); ci = {c: i for i, c in enumerate(coins)}; cid = np.array([ci[str(c)] for c in J.coin], np.int16); end = int(J.t_end); extra = [c for c in EXTRA if c in P.columns]
    fams = list(RF.fam_cols(P)) + ["similar"]; parts = []; meta = {"coins": coins, "extra": extra, "fams": fams, "folds": []}; log("panel", len(P), "rows", len(coins), "coins", round(time.time() - t0), "s")
    base = {"all_c": cid, "all_t": J.t.astype(np.int64), "O": J.O.astype(np.float32), "H": J.H.astype(np.float32), "L": J.L.astype(np.float32), "C": J.Cl.astype(np.float32), "dvol": J.dvol.astype(np.float32)}
    def save():
        out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]} if parts else {}
        with open("labtest.npz", "wb") as f: np.savez_compressed(f, meta=json.dumps(meta), **base, **out)
    for k in range(folds):
        te = end - k * STEP; h0 = te - STEP; v0 = h0 - C.VALID_DAYS * DAY
        if v0 - int(J.t.min()) < MIN_LEARN or time.time() - t0 > BUDGET: break
        t1 = time.time(); J.t_end, J.hold0, J.val0 = te, h0, v0
        try: B = RF.train(J, log=lambda *a: None)
        except Exception as e: log("window skipped:", repr(e)[:200]); break
        X = RF._rows(J, h0 + 3 * DAY, te, every=1); S = {}
        for sd in B["sides"].values(): sd["knn"].n_jobs = -1
        for a in range(0, len(X), 20000):
            s = RF.score(J, B, X[a:a + 20000])
            for n, v in s.items():
                q = S.setdefault(n, {"prob": [], "unf": [], "f": []}); q["prob"].append(v["prob"]); q["unf"].append(v["unfamiliar"]); q["f"].append(np.column_stack([v["fams"][f] for f in fams]))
        p = {"row": X.astype(np.int64), "fold": np.full(len(X), k, np.int8), "x": np.column_stack([P[c].values[X].astype(np.float32) for c in extra])}
        for n, q in S.items(): p[f"{n}_prob"] = np.concatenate(q["prob"]).astype(np.float32); p[f"{n}_unf"] = np.concatenate(q["unf"]); p[f"{n}_f"] = np.concatenate(q["f"]).astype(np.float16)
        parts.append(p); info = {"k": k, "from": h0 + 3 * DAY, "to": te, "sides": {n: {q: sd.get(q) for q in ("base", "margin", "off", "live", "valMonthly", "exam", "weights")} for n, sd in B["sides"].items()}}
        meta["folds"].append(info); save(); log(f"window {k} {time.strftime('%Y-%m-%d', time.gmtime(h0))} to {time.strftime('%Y-%m-%d', time.gmtime(te))}: {len(X)} rows, {time.time() - t1:.0f} s", {n: (v["margin"], v["live"], (v["exam"] or {}).get("trades"), (v["exam"] or {}).get("monthly")) for n, v in info["sides"].items()})
    log("done", round((time.time() - t0) / 60), "min")

if __name__ == "__main__": main(int(sys.argv[1]) if len(sys.argv) > 1 else 13)
