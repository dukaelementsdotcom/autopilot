"""PROFIT-TAKING AND STOP STUDY (owner, Dec 2): blitz stays at 30% margin, 20x, full target at +22.5% on margin (the maximum). Only the exits vary:
  stop width (x of the Arbiter's stop), a move to break-even once a trade is ahead by a set amount, and taking half at a set profit with the rest run to break-even.
Scored calls replayed on blitz's rules, one trade at a time, compounding at 30% margin. Walk-forward: chosen on the first half by time (best growth with max drawdown <= 30%), judged on the second.
Robustness: results split by the regime at entry (every regime the data holds, so outlier periods show) and the worst 10% of trades.
Also: every short in the ledger split by regime at entry (does shorting work in up-trend regimes?). Output: rm/studies/profit_stop_study.json."""
import json, os, numpy as np
from . import config as C, features, shorts as SH
from .judge import Judge

H = 3600; LEV = SH.BLITZ_LEV; TGT = SH.BLITZ_ROE; COST = C.FEE * LEV * 100; F = 0.30
KS = (0.6, 0.8, 1.0, 1.2); BE = (None, 5.0, 10.0); PART = (None, 8.0, 12.0)

def replay(bars, t, px, sd, stop, k, be_roe, part_roe):
    """net return on margin (%) and hours held, blitz's rules with the profit-taking and stop variants"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j + 14 >= len(T) or T[j] != t: return None
    cap = SH._session_cap(t); st = stop * k; armed = False; part_done = False; banked = 0.0; frac = 1.0
    for kk in range(1, cap + 1):
        b = j + kk; hi, lo, cl = Hh[b], Ll[b], Cc[b]
        adverse = (lo / px - 1) if sd > 0 else (1 - hi / px)
        lvl = 0.0 if armed else -st
        if adverse <= lvl: return (banked + frac * lvl * LEV * 100 - COST, kk)
        fav = (hi / px - 1) if sd > 0 else (1 - lo / px); roe_f = fav * LEV * 100
        if fav >= TGT / LEV: return (banked + frac * TGT - COST, kk)
        if part_roe is not None and not part_done and roe_f >= part_roe: banked = 0.5 * part_roe; frac = 0.5; part_done = True; armed = True
        if be_roe is not None and roe_f >= be_roe: armed = True
    return (banked + frac * sd * (Cc[j + cap] / px - 1) * LEV * 100 - COST, cap)

def account(trades):
    eq = 1.0; peak = 1.0; dd = 0.0; free = 0; n = 0
    for t, roe, hrs in trades:
        if t < free: continue
        eq *= 1 + F * roe / 100; free = t + hrs * H; n += 1; peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
    return {"growth": round(eq, 3), "maxDrawdown": round(dd * 100, 1), "trades": n}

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
        rows.append((int(c["t"]), coin, float(px), 1 if c.get("side") == "long" else -1, float(stop), str(c.get("reg") or "unknown")))
    rows.sort(); out = {"calls": len(rows), "note": "hypothetical replay of scored live calls on blitz's rules (30% margin, 20x, +22.5% full target fixed); only profit-taking and stop vary; no fills"}
    if len(rows) < 400: out["verdict"] = "too few calls"; _save(out); return
    cut = rows[len(rows) // 2][0]
    def trades(cfg, which, sides=None):
        res = []
        for t, coin, px, sd, stop, reg in rows:
            if which == "train" and t >= cut or which == "test" and t < cut: continue
            if sides and sd != sides: continue
            r = replay(cache[coin], t, px, sd, stop, *cfg) if cfg else replay(cache[coin], t, px, sd, stop, 1.0, None, None)
            if r: res.append((t, r[0], r[1], reg, sd))
        return res
    grid = []
    for k in KS:
        for be in BE:
            for pt in PART:
                cfg = (k, be, pt); tr = trades(cfg, "train"); te = trades(cfg, "test")
                grid.append({"stopX": k, "breakevenAt%": be, "takeHalfAt%": pt, "train": account([(a, b, c) for a, b, c, _, _ in tr]), "test": account([(a, b, c) for a, b, c, _, _ in te])})
    ok = [g for g in grid if g["train"]["maxDrawdown"] <= 30.0]
    base = next(g for g in grid if g["stopX"] == 1.0 and g["breakevenAt%"] is None and g["takeHalfAt%"] is None)
    chosen = max(ok, key=lambda g: g["train"]["growth"]) if ok else None
    out["grid"] = grid; out["baseline_blitz_rules"] = {"train": base["train"], "test": base["test"]}
    if chosen:
        cfg = (chosen["stopX"], chosen["breakevenAt%"], chosen["takeHalfAt%"]); te = trades(cfg, "test"); bte = trades(None, "test")
        regs = sorted({r for *_, r, _ in te})
        out["chosen_on_train"] = {"config": {"stopX": cfg[0], "breakevenAt%": cfg[1], "takeHalfAt%": cfg[2]}, "test": chosen["test"]}
        out["by_regime_test"] = {reg: {"chosen_meanRoe": round(float(np.mean([a for _, a, _, r, _ in te if r == reg])), 2), "blitz_meanRoe": round(float(np.mean([a for _, a, _, r, _ in bte if r == reg])), 2),
                                       "n": sum(1 for *_, r, _ in te if r == reg)} for reg in regs if sum(1 for *_, r, _ in te if r == reg) >= 20}
        worst = np.sort(np.asarray([a for _, a, _, _, _ in te]))[: max(1, len(te) // 10)]
        out["worst10pct_meanRoe_test"] = {"chosen": round(float(worst.mean()), 2), "blitz": round(float(np.mean(np.sort(np.asarray([a for _, a, _, _, _ in bte]))[: max(1, len(bte) // 10)])), 2)}
        better = chosen["test"]["growth"] > base["test"]["growth"] and chosen["test"]["maxDrawdown"] <= base["test"]["maxDrawdown"]
        out["verdict"] = ("the chosen profit-taking and stop beat blitz's rules out of sample on growth and do not raise drawdown" if better else
                          "no profit-taking or stop setting beats blitz's rules out of sample on both growth and drawdown: no change")
    else: out["verdict"] = "no setting kept train drawdown under 30%"
    sh = [(reg, roe) for _, roe, _, reg, _ in trades(None, "train", sides=-1) + trades(None, "test", sides=-1)]   # every short in the ledger: (regime at entry, net roe on margin)
    out["shorts_by_regime_all"] = {reg: {"n": sum(1 for rr, _ in sh if rr == reg), "meanRoe": round(float(np.mean([a for rr, a in sh if rr == reg])), 2)}
                                   for reg in sorted({rr for rr, _ in sh}) if sum(1 for rr, _ in sh if rr == reg) >= 20}
    _save(out)

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/profit_stop_study.json", "w"), indent=1, default=str); print(json.dumps(out.get("verdict")))

if __name__ == "__main__": main()
