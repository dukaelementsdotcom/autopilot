"""ARBITER SHARPNESS STUDY (owner, Dec 3): can the Arbiter be made sharper? Tested the same way as every other change: walk-forward.

Each variant is trained exactly like the live brain (same discovery years, validation year and final exam on the newest months),
with one thing changed:
  base          the live brain, reproduced (regime breakdown of the final exam included)
  drop_<family> the same brain with one family left out (9 tests: the 7 families, invented, similar)
  regime_up     a brain trained only on rising-market hours (BTC above its 50-day average)
  regime_down   a brain trained only on falling-market hours
  cost_stress   the same brain, but every trade costs 0.3% per round trip instead of 0.1% (slippage and funding stress)

Nothing here is saved to the live brain. The final exam is used once per variant, so with many variants a small gain can be luck:
a change counts only if it clears the bar on the exam AND has enough trades. Output: rm/studies/arbiter_study.json."""
import json, os, time, numpy as np
from . import config as C, features, referee as RF
from .judge import Judge

MIN_TRADES = 15       # the same bar the live go / no-go uses
GAIN = 0.5            # %/month the exam must gain over the base brain to count as sharper

def side_view(sd):
    ex = sd.get("exam") or {}
    return {"monthly": ex.get("monthly"), "trades": ex.get("trades"), "win": ex.get("win"), "avg": ex.get("avg"),
            "base": ex.get("base"), "margin": sd.get("margin"), "off": sd.get("off"), "live": sd.get("live"),
            "weights": sd.get("weights"), "byRegime": sd.get("byRegime")}

def run(J, name, log, **kw):
    t0 = time.time()
    B = RF.train(J, log=lambda *a: None, **kw)
    out = {"secs": round(time.time() - t0), "long": side_view(B["sides"]["long"]), "short": side_view(B["sides"]["short"])}
    log(f"  {name}: long {out['long']['monthly']}%/mo ({out['long']['trades']} trades), short {out['short']['monthly']}%/mo ({out['short']['trades']} trades) in {out['secs']}s")
    return out

def verdict(v, base):
    res = {}
    for side in ("long", "short"):
        a, b = v[side], base[side]
        if a["monthly"] is None or b["monthly"] is None: res[side] = "no exam result"; continue
        d = round(a["monthly"] - b["monthly"], 2)
        if (a["trades"] or 0) < MIN_TRADES: res[side] = f"too few exam trades ({a['trades']}), no verdict"
        elif d >= GAIN and a["monthly"] > 0: res[side] = f"sharper on the exam (+{d}%/month)"
        elif d <= -GAIN: res[side] = f"worse on the exam ({d}%/month)"
        else: res[side] = f"no clear change ({d:+}%/month)"
    return res

def main():
    log = lambda *a: print(*a, flush=True)
    blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: log("no blocks:", e)
    J = Judge(features.build(blocks=blocks))
    ts = np.unique(J.t)
    RF.REGIME_OF.clear(); RF.REGIME_OF.update(RF.regimes(J, ts))
    up = lambda J, r: np.array([RF.REGIME_OF.get(int(t), "").startswith("up") for t in J.t[r]])
    down = lambda J, r: np.array([RF.REGIME_OF.get(int(t), "").startswith("down") for t in J.t[r]])
    fams = list(RF.fam_cols(J.P).keys()) + (["similar"] if "similar" not in RF.fam_cols(J.P) else [])
    log(f"arbiter study: families {fams}, regimes seen {sorted(set(RF.REGIME_OF.values()))}")
    res = {"protocol": "walk-forward (discovery, validation, final exam); one change per variant; nothing saved live",
           "bar": {"min_trades": MIN_TRADES, "gain_pct_per_month": GAIN}, "variants": {}}
    base = run(J, "base", log, diag=True); res["variants"]["base"] = base
    for f in fams:
        res["variants"][f"drop_{f}"] = run(J, f"drop_{f}", log, drop=f)
    res["variants"]["regime_up"] = run(J, "regime_up", log, only=up)
    res["variants"]["regime_down"] = run(J, "regime_down", log, only=down)
    fee = C.FEE; C.FEE = 0.003
    try: res["variants"]["cost_stress"] = run(J, "cost_stress", log)
    finally: C.FEE = fee
    res["verdicts"] = {n: verdict(v, base) for n, v in res["variants"].items() if n != "base"}
    res["summary"] = {n: {s: res["variants"][n][s]["monthly"] for s in ("long", "short")} for n in res["variants"]}
    path = os.path.join(os.path.dirname(__file__), "studies", "arbiter_study.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: json.dump(res, f, indent=1, default=str)
    log("saved", path)

if __name__ == "__main__": main()
