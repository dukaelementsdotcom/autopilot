"""PATTERN LAB (owner, Dec 3): forge and test trading patterns on the full history, not on the three days of trades.

Every hourly row, both sides, is an event. Outcome = the main exit (+2% target, 48h, the stop from the volatility rule), taken from the
same label columns the Arbiter trains on. Hypotheses are written here BEFORE the test and never changed afterwards.
Each one is checked in three time windows (thirds of the history). A pattern "holds" only if its edge is at least 5 points of hit rate,
in the same direction, with at least 100 events, in EVERY window. Part 2 tests every stop/target variant by regime (the stop study).
Nothing is saved live. Output: rm/studies/pattern_lab.json."""
import json, os, numpy as np
from . import config as C, features, referee as RF
from .judge import Judge

MIN_N, MIN_EDGE = 100, 0.05

def main():
    log = lambda *a: print(*a, flush=True)
    blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: log("no blocks:", e)
    J = Judge(features.build(blocks=blocks)); P = J.P
    ts_all = np.unique(J.t); RF.REGIME_OF.clear(); RF.REGIME_OF.update(RF.regimes(J, ts_all))
    rows = RF._rows(J, int(J.t.min()), int(J.t_end), every=3)
    t = J.t[rows]; reg = np.array([RF.REGIME_OF.get(int(x), "?") for x in t])
    hr = (t // 3600) % 24; sess = np.select([hr < 7, hr < 13, hr < 21], ["Asia", "London", "NY"], "Late")
    F = lambda c: (P[c].values[rows].astype(float) if c in P.columns else np.full(len(rows), np.nan))
    main_ex = next(k for k, ex in C.EXITS.items() if ex[0] != "ret" and abs(ex[0] - 0.02) < 1e-9 and ex[2] == 48)
    yL = F("L_" + main_ex) > 0; yS = F("S_" + main_ex) > 0          # hit = target before stop
    L_fin = np.isfinite(F("L_" + main_ex)); S_fin = np.isfinite(F("S_" + main_ex))
    r24, r72, r4, timb, oiz, vol24 = F("r24"), F("r72"), F("r4"), F("timb24"), F("oiz"), F("vol24")
    vol_hi = vol24 > np.nanmedian(vol24)
    cut = np.quantile(t, [1 / 3, 2 / 3]); win = np.digitize(t, cut)           # 0, 1, 2 = the three windows
    # ---- hypotheses, fixed before the test ----
    H = {
      "H1 avoid Asia shorts in high volatility": ("short", (sess == "Asia") & vol_hi, yS, S_fin, "in", "rest"),
      "H2 uptrend pullback longs": ("long", (r72 > 0) & (r4 < 0), yL, L_fin, "in", "all"),
      "H3 exhaustion shorts after a 24h run-up with sellers": ("short", (r24 > 0.05) & (timb < 0), yS, S_fin, "in", "all"),
      "H4 shorts when longs are crowded (open interest z-score high)": ("short", oiz > 1, yS, S_fin, "in", "all"),
      "H5 longs when takers buy (taker imbalance top fifth)": ("long", timb > np.nanquantile(timb, 0.8), yL, L_fin, "in", "all"),
    }
    res = {"main_exit": main_ex, "events": int(len(rows)), "span": [int(t.min()), int(t.max())], "rule": f"edge >= {MIN_EDGE:.0%} in the same direction, n >= {MIN_N}, in all 3 windows",
           "hypotheses": {}, "stops_by_regime": {}}
    for name, (side, cond, y, fin, _, base) in H.items():
        out = []
        for w in range(3):
            m = (win == w) & fin & np.isfinite(cond.astype(float))
            a = m & cond; b = m & ~cond
            out.append({"n": int(a.sum()), "hit_in": round(float(y[a].mean()), 3) if a.sum() else None,
                        "hit_rest": round(float(y[b].mean()), 3) if b.sum() else None})
        ok = all(o["n"] >= MIN_N and o["hit_in"] is not None and o["hit_rest"] is not None for o in out)
        eff = [round(o["hit_in"] - o["hit_rest"], 3) if o["hit_in"] is not None and o["hit_rest"] is not None else None for o in out]
        signs = [np.sign(e) for e in eff if e is not None]
        holds = ok and all(abs(e) >= MIN_EDGE for e in eff) and len(set(signs)) == 1
        res["hypotheses"][name] = {"side": side, "windows": out, "edge_per_window": eff, "verdict": "holds in all 3 windows" if holds else "not stable"}
        log(f"{name}: edge {eff} -> {res['hypotheses'][name]['verdict']}")
    # ---- part 2: the stop / target study, by regime (outcome of every exit variant, both sides) ----
    for name, ex in C.EXITS.items():
        if ex[0] == "ret": continue
        row = {}
        for side, pre in (("long", "L_"), ("short", "S_")):
            v = F(pre + name); fin = np.isfinite(v)
            for g in ("down-calm", "down-wild", "up-calm", "up-wild"):
                m = fin & (reg == g)
                if m.sum() < MIN_N: continue
                row[f"{side} {g}"] = {"n": int(m.sum()), "hit": round(float((v[m] > 0).mean()), 3), "avg": round(float(v[m].mean()) * 100, 2)}
        res["stops_by_regime"][name] = {"tp": ex[0], "sl": ex[1], "hold_h": ex[2], "by": row}
        log(f"exit {name}: tp {ex[0]} sl {ex[1]} hold {ex[2]}h — {len(row)} regime cells")
    path = os.path.join(os.path.dirname(__file__), "studies", "pattern_lab.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: json.dump(res, f, indent=1, default=str)
    log("saved", path)

if __name__ == "__main__": main()
