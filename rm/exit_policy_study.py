"""LEARNED EXIT POLICY (owner, Dec 2): replace the clock with a situational decision. Goal: smaller drawdowns, and profits as close to the +22.5% target as possible.

Each scored call is replayed hour by hour with blitz's own rules (30% margin at 20x, stop first, full exit at +22.5% on margin, session hold cap 4-12h, fees).
At every hour a trade is still open, the state is: how long it has run, its return now, its peak so far, the give-back from the peak, the worst move so far,
the recent move and volatility, the session clock, the entry odds (prob, break-even, edge), witnesses for and against, grade and regime at entry.
A gradient-boosted model learns what the trade ends at if it is HELD (labels: the outcome of the same trade under the current rules, from that hour on).
Policy: at each hour, close now if the return now beats the model's estimate of the hold outcome by a margin; otherwise hold. Nothing is hardcoded:
the situation decides, and the margin is chosen on the first half of the calls by time and judged on the second half.
Not in this study: the live probability re-scored each hour (the ledger holds the entry probability only) and the better-trade swap. Output: rm/studies/exit_policy_study.json."""
import json, os, numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as HGBR
from . import config as C, features, shorts as SH
from .judge import Judge

H = 3600; LEV = SH.BLITZ_LEV; TGT = SH.BLITZ_ROE; COST = C.FEE * LEV * 100
MARGINS = (0.0, 1.0, 2.0, 3.0, 5.0)

def next_session_h(t):
    hr = (t // H) % 24; return min(b - hr for b in (7, 13, 21, 24) if b > hr)

def walk(bars, t, px, sd, stop, regcode, entry):
    """the trade's hourly states until it closes under the current rules; returns (states, baseline_result, baseline_hours)"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j + 14 >= len(T) or T[j] != t: return None
    cap = SH._session_cap(t); states = []; peak = 0.0; worst = 0.0; prev = 0.0
    for k in range(1, cap + 1):
        b = j + k; hi, lo, cl = Hh[b], Ll[b], Cc[b]
        adverse = (lo / px - 1) if sd > 0 else (1 - hi / px)
        if adverse <= -stop: return states, (-stop * LEV * 100 - COST), k
        fav = (hi / px - 1) if sd > 0 else (1 - lo / px)
        if fav >= TGT / LEV: return states, (TGT * 100 - COST), k
        roe = sd * (cl / px - 1) * LEV * 100; peak = max(peak, fav * LEV * 100); worst = max(worst, -min(0.0, adverse) * LEV * 100)
        vol = float(np.std(np.diff(np.log(Cc[max(0, b - 12):b + 1])))) * LEV * 100
        states.append([k, roe, peak, peak - roe, worst, roe - prev, vol, next_session_h(t + k * H), entry["edge"], entry["nfor"], entry["nag"], entry["grade"], regcode, entry["hour"], sd])
        prev = roe
    return states, (sd * (Cc[j + cap] / px - 1) * LEV * 100 - COST), cap

def main():
    blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: print("no blocks:", e)
    J = Judge(features.build(blocks=blocks))
    calls = (json.load(open(f"{C.STATE_DIR}/memory.json")).get("referee") or {}).get("ledger") or []
    regs = sorted({str(c.get("reg") or "unknown") for c in calls}); regcode = {r: i for i, r in enumerate(regs)}
    cache = {}; paths = []
    for c in sorted(calls, key=lambda c: int(c.get("t") or 0)):
        coin, px, stop = c.get("coin"), c.get("px"), c.get("stop")
        if not coin or not px or not stop or c.get("prob") is None: continue
        if coin not in cache:
            try: cache[coin] = J._bars(coin)
            except Exception: cache[coin] = None
        if cache[coin] is None: continue
        sd = 1 if c.get("side") == "long" else -1; t = int(c["t"])
        entry = {"edge": float(c["prob"]) - float(c.get("be") or 0.5), "nfor": float(c.get("nfor") or 0), "nag": float(c.get("nag") or 0),
                 "grade": {"A": 2.0, "B": 1.0}.get(str(c.get("grade")), 0.0), "hour": float((t // H) % 24)}
        w = walk(cache[coin], t, float(px), sd, float(stop), float(regcode.get(str(c.get("reg") or "unknown"), -1)), entry)
        if w is None: continue
        paths.append((t, w[0], w[1], w[2]))
    out = {"calls": len(paths), "features": ["hours open", "return now", "peak", "give-back from peak", "worst move", "last-hour move", "volatility", "hours to session change", "edge", "witnesses for", "witnesses against", "grade", "regime at entry", "hour at entry", "side"],
           "note": "hypothetical replay of scored live calls on blitz's rules; no fills; the live probability is not re-scored each hour in this study"}
    if len(paths) < 400: out["verdict"] = "too few calls"; _save(out); return
    cut = paths[len(paths) // 2][0]
    Xtr, ytr = [], []
    for t, st, base, _ in paths:
        if t >= cut: continue
        for s in st: Xtr.append(s); ytr.append(base)
    model = HGBR(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40, random_state=0).fit(np.asarray(Xtr), np.asarray(ytr))
    def run(margin, which):
        res = []
        for t, st, base, _ in paths:
            if which == "train" and t >= cut or which == "test" and t < cut: continue
            if not st or margin is None: res.append((base, 0)); continue
            pred = model.predict(np.asarray(st)); exit_at = None
            for s, v in zip(st, pred):
                if s[1] - COST > v + margin: exit_at = s; break   # both sides net of the round-trip cost
            res.append((exit_at[1] - COST if exit_at else base, int(exit_at[0]) if exit_at else 0))   # state roe already includes no cost: subtract once
        return res
    def stats(res):
        v = np.asarray([r[0] for r in res], float)
        return {"n": int(len(v)), "meanRoe": round(float(v.mean()), 2), "median": round(float(np.median(v)), 2), "p5": round(float(np.percentile(v, 5)), 2),
                "winShare": round(float((v > 0).mean() * 100), 1), "reach20": round(float((v >= 20).mean() * 100), 1), "meanOfWinners": round(float(v[v > 0].mean()), 2) if (v > 0).any() else 0.0}
    out["baseline_test"] = stats(run(None, "test"))
    table = []
    for m in MARGINS:
        tr = run(m, "train"); table.append((float(np.mean([r[0] for r in tr])), m))
    table.sort(reverse=True); chosen = table[0][1]
    out["margins_train_mean"] = {str(m): round(v, 2) for v, m in table}
    out["chosen_margin"] = chosen; out["policy_test"] = stats(run(chosen, "test"))
    b, p_ = out["baseline_test"], out["policy_test"]
    out["verdict"] = ("the learned exit beats the clock out of sample on mean return and the 5th percentile" if p_["meanRoe"] > b["meanRoe"] and p_["p5"] >= b["p5"]
                      else "the learned exit does not beat the clock out of sample on both mean return and the 5th percentile: no change")
    _save(out)

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/exit_policy_study.json", "w"), indent=1, default=str); print(json.dumps(out, indent=1, default=str)[:3000])

if __name__ == "__main__": main()
