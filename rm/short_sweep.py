"""SHORT-FIRST SWEEP (owner, Nov 30; revised Nov 30 after the first run): find one fixed, tradeable way to short, sized and levered within owner limits, with a profit target that decays in time, a duration cap and a market-shift gate, and only let it graduate if it survives data it never saw. Longs run through a smaller grid as an opposite-direction control; they are never eligible to graduate.

Fixed by the owner (not tuned here):
  margin      35%, 42.5%, 50% of equity per trade (never above 50%)
  leverage    the highest whole number, between 10x and 35x, at which the liquidation distance (about 1/L minus a 0.5% maintenance buffer) is at least 1.5 x the stop. With a 4% stop that is 15x, with 5% it is 12x. 35x is a ceiling, not a target.
  stop        4% or 5% adverse PRICE move, taken first inside an hourly bar (conservative)
  target      profit ON MARGIN (leverage x price move). Starts at 10%, 20% or 30% of margin and decays linearly to a floor (0% or 5%) at the duration cap.
  duration    cap of 4, 8 or 12 hours (never more than 12). At the cap the trade closes at the close.
  session     'none' = every entry; 'ny_cap4' = New York-open entries (13-21 UTC) get at most 4 hours; 'ny_skip' = no New York-open entries
  momentum    'off', or a high bar: the trade has moved at least 2% in our favour over the last 2 hours. Then either
              'suspend' (the decay is paused, the target stays at its start level: the owner's original idea) or
              'reverse' (the target is halved: take profit faster, the test you asked for).
              The duration cap is never extended.
  gate        'none', or 'down30d' (market shift): a short is taken only when the coin's close over the prior 30 days is below the close 30 days earlier. Shorts only in a downtrend.
  costs       C.FEE per round trip on the position, applied on margin as leverage x fee

Design, written BEFORE the run:
  entries     the Arbiter's own live-rule candidates (rm.blitz_backtest.fold_candidates), one trade at a time, best edge first
  folds       walk-forward: the newest fold is TEST, the two before are TRAIN; the brain is retrained for each fold, as in rm.sweep
  choose      on TRAIN only: trades >= 30 in every fold, monthly result > 0 in every fold, max drawdown <= 50% in every fold (owner, Nov 30: loosened from 30%). Best MEDIAN train monthly result is the candidate.
  graduate    only if TEST is positive, drawdown <= 50%, trades >= 30. The TEST result is also split into two halves in time, to show whether it survives a market shift inside the window.
  control     longs through a smaller grid (gate none, momentum off), reported only, never graduated
  trials      full grid size written next to every result

usage: python -m rm.short_sweep  ->  rm/studies/short_sweep.json"""
import json, time, os, numpy as np, pandas as pd
from . import config as C, features, referee as RF
from .judge import Judge
from .blitz_backtest import fold_candidates

DAY = 86400; H = 3600
MARGINS = (0.35, 0.425, 0.5)
STOPS = (0.04, 0.05)
STARTS = (0.10, 0.20, 0.30)
FLOORS = (0.0, 0.05)
CAPS = (4, 8, 12)
SESSIONS = ("none", "ny_cap4", "ny_skip")
MOMENTUM = (None, "suspend", "reverse")
GATES = ("none", "down30d")
LEV_MIN, LEV_MAX, LIQ_BUFFER, LIQ_K = 10, 35, 0.005, 1.5
MOM_BAR = 0.02; GATE_BARS = 30 * 24
GRID = [dict(margin=m, stop=s, start=t, floor=f, cap=c, session=x, veto=v, gate=g)
        for m in MARGINS for s in STOPS for t in STARTS for f in FLOORS for c in CAPS for x in SESSIONS for v in MOMENTUM for g in GATES]
LONG_GRID = [g for g in GRID if g["gate"] == "none" and g["veto"] is None]
FOLDS = 3; MIN_TRADES = 30; DD_LIMIT = 50.0

def lev_for(stop):
    """highest whole leverage in [10, 35] whose liquidation distance (~1/L - buffer) is still at least LIQ_K x the stop"""
    cap = 1.0 / (LIQ_K * stop + LIQ_BUFFER)
    return int(max(LEV_MIN, min(LEV_MAX, np.floor(cap))))

def replay(bars, t, sd, cfg):
    """one trade from the open of the bar at time t. Returns (reason, net return on margin, hours used, leverage, hour of entry) or None"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j <= GATE_BARS or j >= len(T) - 1 or T[j] != t: return None
    hour = (int(t) // H) % 24; cap = cfg["cap"]; ny = 13 <= hour < 21
    if cfg["session"] == "ny_skip" and ny: return None
    if cfg["session"] == "ny_cap4" and ny: cap = min(cap, 4)
    if cfg["gate"] == "down30d" and sd < 0 and not (Cc[j - 1] / Cc[j - 1 - GATE_BARS] - 1.0 < 0): return None
    if j + cap >= len(T): return None
    sl = cfg["stop"]; lev = lev_for(sl); entry = float(O[j]); stop_px = entry * (1.0 - sd * sl)
    reason, move, hrs = "TIME", None, cap
    for k in range(1, cap + 1):
        hi, lo, cl = Hh[j + k], Ll[j + k], Cc[j + k]
        if (sd > 0 and lo <= stop_px) or (sd < 0 and hi >= stop_px):
            reason, move, hrs = "SL", -sl, k; break                       # stop first inside the bar
        prof = sd * (cl / entry - 1.0)
        target = max(cfg["floor"], cfg["start"] * (1.0 - k / cap))
        if cfg["veto"] and k >= 2 and sd * (Cc[j + k] / Cc[j + k - 2] - 1.0) >= MOM_BAR:
            target = cfg["start"] if cfg["veto"] == "suspend" else target * 0.5
        if k < cap and lev * prof >= target:
            reason, move, hrs = "TP", prof, k; break
        if k == cap: move = prof
    if move is None: move = 0.0
    net = max(-1.0, lev * move - lev * C.FEE)                             # fee on the position, expressed on margin
    return reason, net, hrs, lev, hour

def run_config(cands, cache, J, cfg):
    eq = 1.0; peak = 1.0; dd = 0.0; free_at = 0; trades = []
    for t, g in cands.groupby("t", sort=True):
        if t < free_at: continue
        b = g.sort_values("edge", ascending=False).iloc[0]; coin = str(b.coin)
        if coin not in cache: cache[coin] = J._bars(coin)
        r = replay(cache[coin], t, int(b.side), cfg)
        if r is None: continue
        why, net, hrs, lev, hour = r
        eq = max(0.0, eq * (1.0 + cfg["margin"] * net)); free_at = t + hrs * H
        peak = max(peak, eq); dd = max(dd, 1 - eq / peak if peak > 0 else 1.0)
        trades.append((int(t), why, net))
        if eq <= 0.0: break
    return summarise(trades, eq, dd, cands)

def summarise(trades, eq, dd, cands):
    n = len(trades)
    span = max(DAY, float(cands.t.max() - cands.t.min())) if len(cands) else DAY
    why = [x[1] for x in trades]
    return {"trades": n, "monthly%": round(100 * (eq ** (30.4 * DAY / span) - 1), 2) if n else None,
            "maxDrawdown%": round(100 * dd, 1), "win%": round(100 * float(np.mean([x[2] > 0 for x in trades])), 1) if n else None,
            "endEquityX": round(eq, 3), "exits": {k: why.count(k) for k in ("TP", "SL", "TIME")}, "_trades": trades}

def key(cfg):
    m = {None: "nomom", "suspend": "mom-suspend", "reverse": "mom-reverse"}[cfg["veto"]]
    return f"m{cfg['margin']*100:g} stop{cfg['stop']*100:g}% lev{lev_for(cfg['stop'])}x start{cfg['start']*100:.0f}% floor{cfg['floor']*100:.0f}% cap{cfg['cap']}h {cfg['session']} {m} {cfg['gate']}"

def halves(trades, cands):
    """test-fold result split into two halves in time, to see whether it survives a market shift inside the window"""
    if not trades: return {}
    mid = (cands.t.min() + cands.t.max()) / 2; out = {}
    for name, part in (("firstHalf", [x for x in trades if x[0] < mid]), ("secondHalf", [x for x in trades if x[0] >= mid])):
        n = len(part); mean = float(np.mean([x[2] for x in part])) * 100 if n else None
        out[name] = {"trades": n, "meanNetPerTrade%ofMargin": round(mean, 2) if mean is not None else None,
                     "win%": round(100 * float(np.mean([x[2] > 0 for x in part])), 1) if n else None}
    return out

def main():
    t0 = time.time(); blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: print("no memory:", e)
    J = Judge(features.build(blocks=blocks)); orig = RF.fam_cols; RF.fam_cols = lambda P_: {k: v for k, v in orig(P_).items() if k != "invented"}
    end = int(J.t_end)
    out = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "gridSize": len(GRID), "longControlGridSize": len(LONG_GRID),
           "sides": "shorts graded; longs control only", "rules": {"minTrades": MIN_TRADES, "drawdownLimit%": DD_LIMIT, "leverage": "highest 10-35x with liquidation >= 1.5x stop",
           "margins": MARGINS, "stops": STOPS, "momentum": MOMENTUM, "gate": GATES}, "folds": []}
    folds = []
    for k in range(FOLDS):
        te = end - k * C.HOLDOUT_DAYS * DAY; h0 = te - C.HOLDOUT_DAYS * DAY; v0 = h0 - C.VALID_DAYS * DAY
        if v0 - int(J.t.min()) < 500 * DAY: break
        if time.time() - t0 > 240 * 60: print("time budget reached"); break
        J.t_end, J.hold0, J.val0 = te, h0, v0
        try:
            Bk = RF.train(J, log=lambda *a: None); cands = fold_candidates(J, Bk, h0, te - RF.HORIZON * H)["live"]
        except Exception as e: print("fold skipped:", str(e)[:120]); break
        folds.append({"k": k, "role": "test" if k == 0 else "train", "window": f"{pd.to_datetime(h0, unit='s').date()} to {pd.to_datetime(te, unit='s').date()}",
                      "short": cands[cands.side == -1], "long": cands[cands.side == 1]})
        out["folds"].append({"k": k, "role": folds[-1]["role"], "window": folds[-1]["window"], "shortEntries": len(folds[-1]["short"]), "longEntries": len(folds[-1]["long"])})
    if len(folds) < 2: out["note"] = "not enough history for walk-forward"; _save(out); return
    cache = {}; res = {"short": {}, "long": {}}; grids = {"short": GRID, "long": LONG_GRID}
    for f in folds:
        for side in ("short", "long"):
            res[side][f["k"]] = {key(cfg): run_config(f[side], cache, J, cfg) for cfg in grids[side]}
        print(f"fold {f['k']} {f['window']}: {len(f['short'])} short / {len(f['long'])} long entries", flush=True)
    train = [f["k"] for f in folds if f["role"] == "train"]; test = [f["k"] for f in folds if f["role"] == "test"][0]
    out["trialsCounted"] = (len(GRID) + len(LONG_GRID)) * len(folds)

    def ok_on_train(side, kk):
        tr = [res[side][k][kk] for k in train]
        return all(x["trades"] >= MIN_TRADES and x["monthly%"] is not None and x["monthly%"] > 0 and x["maxDrawdown%"] <= DD_LIMIT for x in tr)

    def rule_counts(side):
        c = {"trades": 0, "monthlyPositive": 0, "drawdownOk": 0, "all": 0}
        for g in grids[side]:
            kk = key(g); tr = [res[side][k][kk] for k in train]
            a = all(x["trades"] >= MIN_TRADES for x in tr); b = all((x["monthly%"] or -1) > 0 for x in tr); d = all(x["maxDrawdown%"] <= DD_LIMIT for x in tr)
            c["trades"] += a; c["monthlyPositive"] += b; c["drawdownOk"] += d; c["all"] += (a and b and d)
        return c
    out["trainRulePassCounts"] = {"short": rule_counts("short"), "long": rule_counts("long")}
    out["perConfig"] = {side: {key(g): [{k2: res[side][f["k"]][key(g)][k2] for k2 in ("trades", "monthly%", "maxDrawdown%", "win%", "exits")} for f in folds] for g in grids[side]} for side in ("short", "long")}
    out["foldOrder"] = [{"k": f["k"], "role": f["role"]} for f in folds]

    ok = [(float(np.median([res["short"][k][key(c)]["monthly%"] for k in train])), key(c), c) for c in GRID if ok_on_train("short", key(c))]
    ok.sort(key=lambda z: -z[0])
    out["shortTrainQualified"] = len(ok)
    out["top5"] = [{"config": kk, "trainMedianMonthly%": round(v, 2), "test": {x: y for x, y in res["short"][test][kk].items() if x != "_trades"}} for v, kk, _ in ok[:5]]
    if ok:
        v, kk, cfg = ok[0]; tst = res["short"][test][kk]
        grad = bool(tst["trades"] >= MIN_TRADES and tst["monthly%"] is not None and tst["monthly%"] > 0 and tst["maxDrawdown%"] <= DD_LIMIT)
        out["candidate"] = {"config": kk, "params": dict(cfg), "trainMedianMonthly%": round(v, 2),
                            "test": {x: y for x, y in tst.items() if x != "_trades"}, "testHalves": halves(tst["_trades"], folds[0]["short"]),
                            "graduated": grad,
                            "verdict": "GRADUATES as the short candidate (still needs live paper proof)" if grad else "does NOT graduate: the test fold did not confirm it"}
    else:
        out["candidate"] = {"verdict": "no short configuration was positive with drawdown at most 50% on every training fold"}
    lok = [(float(np.median([res["long"][k][key(c)]["monthly%"] or -99 for k in train])), key(c), c) for c in LONG_GRID if ok_on_train("long", key(c))]
    lok.sort(key=lambda z: -z[0])
    out["longControl"] = {"trainQualified": len(lok), "bestTrainConfig": lok[0][1] if lok else None,
                          "bestTrainTest": {x: y for x, y in res["long"][test][lok[0][1]].items() if x != "_trades"} if lok else None,
                          "note": "reported only; never eligible to graduate"}
    _save(out)

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/short_sweep.json", "w"), indent=1, default=str)
    print(json.dumps({k: out.get(k) for k in ("gridSize", "trialsCounted", "shortTrainQualified", "candidate")}, default=str)[:1500])

if __name__ == "__main__": main()
