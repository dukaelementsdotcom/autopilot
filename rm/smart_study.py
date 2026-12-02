"""SMART-EXIT STUDY (owner, Dec 2): do the blitz-smart exit rules beat a fixed target and the session hold cap, on the scored live calls?
Each call is replayed hour by hour with blitz's own rules: 30% margin at 20x, stop first, full exit at +22.5% on margin, hold cap by session (4-12h), fees.
Smart variant: the hourly exit rules of rm/shorts.py (give-back, stall, bigger and lower trend turns) with a grid of thresholds.
Walk-forward: thresholds are chosen on the first half of the calls (by time) and judged on the second half. Not in this study: the better-trade swap (needs the live candidate stream)
and the regime-flip exit (the ledger holds the regime only at entry). Output: rm/studies/smart_study.json."""
import json, itertools, os, numpy as np
from . import config as C, features, shorts as SH
from .judge import Judge

H = 3600; LEV = SH.BLITZ_LEV; TGT = SH.BLITZ_ROE                  # 0.225 on margin = 0.01125 of price
COST = C.FEE * LEV * 100                                           # fees in % of margin (one round trip, as the account books it)

def sim(bars, t, px, sd, stop, P=None, smart=False):
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j + 12 >= len(T) or T[j] != t: return None
    cap = SH._session_cap(t); p = {"sd": sd, "entry": px, "lev": LEV, "mfe": 0.0}
    for k in range(1, cap + 1):
        b = j + k; hi, lo, cl = Hh[b], Ll[b], Cc[b]
        adverse = (lo / px - 1) if sd > 0 else (1 - hi / px)
        if adverse <= -stop: return (-stop * LEV * 100 - COST, "stop", k)
        fav = (hi / px - 1) if sd > 0 else (1 - lo / px)
        if fav >= TGT / LEV: return (TGT * 100 - COST, "target", k)
        p["mfe"] = max(p["mfe"], fav)
        if smart:
            why = SH.smart_reason(p, Cc, b, P)
            if why: return (sd * (cl / px - 1) * LEV * 100 - COST, why.split(":")[1].split("(")[0].strip()[:30], k)
    return (sd * (Cc[j + cap] / px - 1) * LEV * 100 - COST, "time", cap)

GRID = [dict(bank=b, giveback=g, stall_h=s, small_roe=r) for b, g, s, r in itertools.product((12.0, 15.0, 18.0, 20.0), (0.4, 0.5, 0.6), (2, 3, 4), (4.0, 8.0, 12.0))]

def stats(v):
    v = np.asarray(v, float)
    if not len(v): return None
    return {"n": int(len(v)), "meanRoe": round(float(v.mean()), 2), "winShare": round(float((v > 0).mean() * 100), 1), "sumRoe": round(float(v.sum()), 1)}

def main():
    blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: print("no blocks:", e)
    J = Judge(features.build(blocks=blocks))
    calls = (json.load(open(f"{C.STATE_DIR}/memory.json")).get("referee") or {}).get("ledger") or []
    cache = {}; rows = []
    for c in calls:
        coin, px, stop = c.get("coin"), c.get("px"), c.get("stop")
        if not coin or not px or not stop: continue
        if coin not in cache:
            try: cache[coin] = J._bars(coin)
            except Exception: cache[coin] = None
        if cache[coin] is None: continue
        sd = 1 if c.get("side") == "long" else -1
        rows.append((int(c["t"]), coin, float(px), sd, float(stop)))
    rows.sort(); out = {"calls": len(rows), "note": "hypothetical replay of scored live calls on blitz's rules; no fills; the better-trade swap and the regime flip are not in this study"}
    if len(rows) < 400: out["verdict"] = "too few calls"; _save(out); return
    cut = rows[len(rows) // 2][0]
    def run(P=None, smart=False, which=None):
        res = []
        for t, coin, px, sd, stop in rows:
            if which == "train" and t >= cut or which == "test" and t < cut: continue
            r = sim(cache[coin], t, px, sd, stop, P, smart)
            if r is not None: res.append(r)
        return res
    base_tr, base_te, base_all = run(), run(which="test"), None
    out["baseline_fixed"] = {"train": stats([r[0] for r in run(which="train")]), "test": stats([r[0] for r in base_te])}
    best = None; table = []
    for P in GRID:
        tr = run(P, True, "train")
        if len(tr) < 200: continue
        m = float(np.mean([r[0] for r in tr])); table.append((m, P))
    table.sort(key=lambda x: -x[0])
    out["grid_size"] = len(GRID); out["train_top5"] = [{"params": P, "trainMeanRoe": round(m, 2)} for m, P in table[:5]]
    if table:
        P = table[0][1]; te = run(P, True, "test")
        out["chosen_on_train"] = {"params": P, "test": stats([r[0] for r in te]), "exitReasons": {k: sum(1 for r in te if r[1].startswith(k)) for k in ("target", "stop", "time", "smart", "gave", "stalled", "bigger", "lower")}}
        out["chosen_on_train"]["gate_pass"] = bool(out["chosen_on_train"]["test"] and out["baseline_fixed"]["test"] and out["chosen_on_train"]["test"]["meanRoe"] > out["baseline_fixed"]["test"]["meanRoe"])
    ch = out.get("chosen_on_train", {}); te_ = (ch.get("test") or {}).get("meanRoe")
    if ch.get("gate_pass") and te_ is not None and te_ > 0:
        out["verdict"] = "the smart exit beat the fixed exit out of sample and is positive there (thresholds chosen on the first half)"
    elif ch.get("gate_pass"):
        out["verdict"] = "the smart exit is better than the fixed exit out of sample, but still loses money there: the exit does not make these calls profitable"
    else:
        out["verdict"] = "no evidence the smart exit beats the fixed exit out of sample"
    _save(out)

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/smart_study.json", "w"), indent=1, default=str); print(json.dumps(out, indent=1, default=str)[:3000])

if __name__ == "__main__": main()
