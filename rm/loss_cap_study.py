"""LOSS-CAP AND MARGIN SWEEP (owner, Dec 2): less drawdown and the most profit, with no single loss allowed to dominate.
Each scored call is replayed with blitz's rules (stop first, full exit at +22.5% on margin, session hold cap, fees) plus an optional loss cap:
a trade is closed at a fixed loss on margin (the cap), or at its own stop, whichever comes first.
The account is simulated one trade at a time, compounding, with margin as a fraction of the account (blitz uses 30%).
Walk-forward: the cap and margin are chosen on the first half of the calls by time (best final growth with max drawdown <= 30%), judged on the second half.
Not in this study: the live exit policy and the better-trade swap. Output: rm/studies/loss_cap_study.json."""
import json, os, numpy as np
from . import config as C, features, shorts as SH
from .judge import Judge

H = 3600; LEV = SH.BLITZ_LEV; TGT = SH.BLITZ_ROE; FEE = C.FEE
CAPS = (None, 20.0, 30.0, 40.0, 60.0)          # loss cap, % of margin
MARGINS = (0.1, 0.2, 0.3)                      # margin as a fraction of the account

def replay(bars, t, px, sd, stop, cap_roe):
    """returns (price return of the trade, hours held, reason) under blitz's rules with an optional loss cap"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j + 14 >= len(T) or T[j] != t: return None
    cap = SH._session_cap(t); thr = stop if cap_roe is None else min(stop, cap_roe / 100 / LEV)
    for k in range(1, cap + 1):
        b = j + k; hi, lo, cl = Hh[b], Ll[b], Cc[b]
        adverse = (lo / px - 1) if sd > 0 else (1 - hi / px)
        if adverse <= -thr: return (-thr, k, "loss cap" if (cap_roe is not None and thr < stop) else "stop")
        fav = (hi / px - 1) if sd > 0 else (1 - lo / px)
        if fav >= TGT / LEV: return (TGT / LEV, k, "target")
    return (sd * (Cc[j + cap] / px - 1), cap, "time")

def account(trades, margin):
    eq = 1.0; peak = 1.0; dd = 0.0; free = 0; worst = 0.0; n = 0
    for t, r, hrs in trades:
        if t < free: continue
        eq *= 1 + margin * LEV * r - margin * LEV * FEE; free = t + hrs * H; n += 1
        peak = max(peak, eq); dd = max(dd, 1 - eq / peak); worst = min(worst, margin * LEV * r)
    return {"growth": round(eq, 3), "maxDrawdown": round(dd * 100, 1), "worstTradeOfAccount": round(worst * 100, 1), "trades": n}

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
        rows.append((int(c["t"]), coin, float(px), 1 if c.get("side") == "long" else -1, float(stop)))
    rows.sort(); out = {"calls": len(rows), "note": "hypothetical replay of scored live calls on blitz's rules; no fills"}
    if len(rows) < 400: out["verdict"] = "too few calls"; _save(out); return
    cut = rows[len(rows) // 2][0]
    def trades_for(cap_roe, which):
        res = []
        for t, coin, px, sd, stop in rows:
            if which == "train" and t >= cut or which == "test" and t < cut: continue
            r = replay(cache[coin], t, px, sd, stop, cap_roe)
            if r: res.append((t, r[0], r[1]))
        return res
    grid = []
    for cap in CAPS:
        for m in MARGINS:
            tr = account(trades_for(cap, "train"), m); te = account(trades_for(cap, "test"), m)
            grid.append({"cap": cap, "margin": m, "train": tr, "test": te})
    ok = [g for g in grid if g["train"]["maxDrawdown"] <= 30.0]
    chosen = max(ok, key=lambda g: g["train"]["growth"]) if ok else None
    base = next(g for g in grid if g["cap"] is None and g["margin"] == 0.3)
    out["grid"] = grid; out["baseline_blitz_rules"] = {"train": base["train"], "test": base["test"]}
    if chosen:
        out["chosen_on_train"] = {"cap": chosen["cap"], "margin": chosen["margin"], "train": chosen["train"], "test": chosen["test"]}
        better_growth = chosen["test"]["growth"] > base["test"]["growth"]; better_dd = chosen["test"]["maxDrawdown"] < base["test"]["maxDrawdown"]
        out["verdict"] = ("the chosen loss cap and margin give more growth AND less drawdown out of sample" if better_growth and better_dd else
                          "the chosen setting gives " + ("more growth" if better_growth else "less growth") + " and " + ("less drawdown" if better_dd else "more drawdown") + " out of sample than blitz's rules: no change unless both improve")
    else: out["verdict"] = "no setting kept train drawdown under 30%"
    _save(out)

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/loss_cap_study.json", "w"), indent=1, default=str); print(json.dumps(out.get("verdict")), json.dumps(out.get("baseline_blitz_rules"), default=str)[:600])

if __name__ == "__main__": main()
