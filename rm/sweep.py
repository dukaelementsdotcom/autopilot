"""UNIVERSAL BLITZ SWEEP (owner, Nov 28): find ONE fixed way to size, lever, stop and exit that could trade anything, and only let it graduate if it survives data it never saw.

Design, written BEFORE the run so nothing is tuned afterwards:
  entries    the Arbiter's own live-rule entries (the same ones the blitz accounts take), one trade at a time, best edge first
  grid       margin share of equity  x  stop multiple of the volatility stop  x  starting profit target  x  profit-target floor  x  time cap
             (leverage is NOT free: it follows the stop, so a full stop costs at most MAX_STOP_LOSS of the margin, capped at 20x)
  exit       every hour the trade is alive, the profit needed to exit shrinks: target(k) = max(floor, start * (1 - k / cap)).
             At the cap the trade exits at the close. A stop is always hit first inside a bar. Costs: C.FEE per round trip on the position.
  folds      walk-forward: the newest fold is the TEST, the two before it are TRAIN. The brain is retrained for each fold as in rm.blitz_backtest.
  choose     on TRAIN only: configs whose monthly result is positive in every train fold, drawdown at most 50% in every train fold, at least 30 trades per train fold.
             The one with the best MEDIAN train monthly result is the candidate. Its TEST result is reported once, with the trial count.
  graduate   only if the TEST fold is positive, drawdown at most 50%, and at least 30 trades. Otherwise it is reported as not graduated.
  trials     the full grid size is written next to every result, so a winner is judged against the number of tries.
usage: python -m rm.sweep  ->  rm/studies/sweep.json"""
import json, time, os, numpy as np, pandas as pd
from . import config as C, features, referee as RF
from .judge import Judge
from .blitz import MAX_STOP_LOSS
from .blitz_backtest import fold_candidates

DAY = 86400; H = 3600
MARGINS = (0.2, 0.35, 0.5, 0.7, 0.9)
STOPX = (0.75, 1.0, 1.5, 2.0)
STARTS = (0.02, 0.04, 0.06, 0.10)
FLOORS = (0.0, 0.01)
CAPS = (4, 8, 12, 24)
GRID = [dict(margin=m, stopx=s, start=t, floor=f, cap=c) for m in MARGINS for s in STOPX for t in STARTS for f in FLOORS for c in CAPS]
FOLDS = 3

def replay(bars, t, sd, stp, cfg):
    """one trade from the open of the bar at time t. returns (outcome, net return on margin, hours used) or None"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j >= len(T) - cfg["cap"] or T[j] != t: return None
    entry = float(O[j]); sl = float(np.clip(stp * cfg["stopx"], 0.008, 0.08)); lev = int(max(1, min(20, MAX_STOP_LOSS // sl)))
    stop_px = entry * (1.0 - sd * sl); out = ("TIME", None, cfg["cap"])
    for k in range(1, cfg["cap"] + 1):
        hi, lo, cl = Hh[j + k], Ll[j + k], Cc[j + k]
        if (sd > 0 and lo <= stop_px) or (sd < 0 and hi >= stop_px): out = ("SL", -sl, k); break
        prof = sd * (cl / entry - 1.0); target = max(cfg["floor"], cfg["start"] * (1.0 - k / cfg["cap"]))
        if k < cfg["cap"] and prof >= target: out = ("TP", prof, k); break
        if k == cfg["cap"]: out = ("TIME", prof, k)
    raw = out[1] if out[1] is not None else 0.0
    net = max(-1.0, lev * (raw - C.FEE))
    return out[0], net, out[2], lev

def run_config(cands, bars_cache, J, cfg):
    eq = 1.0; peak = 1.0; dd = 0.0; free_at = 0; trades = []
    for t, g in cands.groupby("t", sort=True):
        if t < free_at: continue
        b = g.sort_values("edge", ascending=False).iloc[0]; coin = str(b.coin)
        if coin not in bars_cache: bars_cache[coin] = J._bars(coin)
        r = replay(bars_cache[coin], t, int(b.side), float(b.stp), cfg)
        if r is None: continue
        why, net, hrs, lev = r
        eq = max(0.0, eq * (1.0 + cfg["margin"] * net)); free_at = t + hrs * H; peak = max(peak, eq); dd = max(dd, 1 - eq / peak if peak > 0 else 1.0)
        trades.append((why, net))
        if eq <= 0.0: break
    n = len(trades)
    return {"trades": n, "monthly%": round(100 * (eq ** (30.4 * DAY / max(1, cands_span(cands))) - 1), 2) if n else None, "maxDrawdown%": round(100 * dd, 1),
            "win%": round(100 * float(np.mean([x[1] > 0 for x in trades])), 1) if n else None, "endEquityX": round(eq, 3)}

def cands_span(cands):
    return max(DAY, float(cands.t.max() - cands.t.min())) if len(cands) else DAY

def key(cfg): return f"m{int(cfg['margin']*100)} s{cfg['stopx']} start{cfg['start']*100:.0f}% floor{cfg['floor']*100:.0f}% cap{cfg['cap']}h"

def main():
    t0 = time.time(); blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: print("no memory:", e)
    J = Judge(features.build(blocks=blocks)); orig = RF.fam_cols; RF.fam_cols = lambda P_: {k: v for k, v in orig(P_).items() if k != "invented"}
    end = int(J.t_end); out = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "gridSize": len(GRID), "folds": [], "design": "see the docstring of rm/sweep.py"}
    folds = []
    for k in range(FOLDS):
        te = end - k * C.HOLDOUT_DAYS * DAY; h0 = te - C.HOLDOUT_DAYS * DAY; v0 = h0 - C.VALID_DAYS * DAY
        if v0 - int(J.t.min()) < 500 * DAY: break
        if time.time() - t0 > 200 * 60: print("time budget reached"); break
        J.t_end, J.hold0, J.val0 = te, h0, v0
        try:
            Bk = RF.train(J, log=lambda *a: None); cands = fold_candidates(J, Bk, h0, te - RF.HORIZON * H)["live"]
        except Exception as e: print("fold skipped:", str(e)[:120]); break
        folds.append({"k": k, "role": "test" if k == 0 else "train", "window": f"{pd.to_datetime(h0, unit='s').date()} to {pd.to_datetime(te, unit='s').date()}", "cands": cands})
    if len(folds) < 2: out["note"] = "not enough history for walk-forward"; _save(out); return
    cache = {}; res = {}
    for f in folds:
        res[f["k"]] = {key(cfg): run_config(f["cands"], cache, J, cfg) for cfg in GRID}
        print(f"fold {f['k']} {f['window']}: {len(f['cands'])} candidate entries, {len(GRID)} configs", flush=True)
    train = [f["k"] for f in folds if f["role"] == "train"]; test = [f["k"] for f in folds if f["role"] == "test"][0]
    ok = []
    for cfg in GRID:
        kk = key(cfg); tr = [res[k][kk] for k in train]
        if all(x["trades"] >= 30 and x["monthly%"] is not None and x["monthly%"] > 0 and x["maxDrawdown%"] <= 50 for x in tr):
            ok.append((float(np.median([x["monthly%"] for x in tr])), kk, cfg))
    ok.sort(key=lambda z: -z[0])
    out["trialsCounted"] = len(GRID) * len(folds); out["trainQualified"] = len(ok)
    top = [{"config": kk, "trainMedianMonthly%": round(v, 2), "test": res[test][kk]} for v, kk, _ in ok[:5]]
    out["top5"] = top
    if ok:
        v, kk, cfg = ok[0]; tst = res[test][kk]
        grad = bool(tst["trades"] >= 30 and tst["monthly%"] is not None and tst["monthly%"] > 0 and tst["maxDrawdown%"] <= 50)
        out["candidate"] = {"config": kk, "params": cfg, "trainMedianMonthly%": round(v, 2), "test": tst, "graduated": grad,
                            "verdict": "GRADUATES as the universal candidate (still needs live paper proof)" if grad else "does NOT graduate: the test fold did not confirm it"}
    else:
        out["candidate"] = {"verdict": "no configuration was positive with acceptable drawdown on the training folds"}
    _save(out)

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/sweep.json", "w"), indent=1, default=str)
    print(json.dumps({k: out.get(k) for k in ("trialsCounted", "candidate")}, default=str)[:1500])

if __name__ == "__main__": main()
