"""ARBITER WINDOWS CHECK (owner, Dec 3): do the candidate changes from arbiter_study hold across different time periods?

The arbiter_study judged each change on ONE final exam (the newest 120 days). Here the same walk-forward split is moved back
in time by 120 days per step, giving three separate final exams. Each window is trained the way the live brain is trained
(discovery, then validation the year before the exam, then the frozen exam). Variants: the base brain, drop_invented, and the
three short-side candidates (drop_positioning, drop_leverage, drop_realmoney). A change counts only if it is sharper in every window,
with at least 15 exam trades each time. Nothing is saved live. Output: rm/studies/arbiter_windows.json."""
import json, os, time
from . import config as C, features, referee as RF
from .judge import Judge

STEP = 120 * 86400          # the exam length, in seconds
WINDOWS = 3
VARIANTS = [("base", {}), ("drop_invented", {"drop": "invented"}), ("drop_positioning", {"drop": "positioning"}),
            ("drop_leverage", {"drop": "leverage"}), ("drop_realmoney", {"drop": "realmoney"})]
MIN_TRADES, GAIN = 15, 0.5

def set_window(J, k):
    """move the split back by k steps: exam = [t_end - (k+1)*STEP, t_end - k*STEP]"""
    t_end = J.t_end0 - k * STEP
    J.t_end = int(t_end); J.hold0 = int(t_end - C.HOLDOUT_DAYS * 86400); J.val0 = int(J.hold0 - C.VALID_DAYS * 86400)

def main():
    log = lambda *a: print(*a, flush=True)
    blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: log("no blocks:", e)
    J = Judge(features.build(blocks=blocks)); J.t_end0 = J.t_end
    res = {"protocol": "walk-forward; exam windows of 120 days, moved back 120 days per step; nothing saved live",
           "bar": {"min_trades": MIN_TRADES, "gain_pct_per_month": GAIN}, "windows": {}}
    for k in range(WINDOWS):
        set_window(J, k); wk = f"window_{k}"; res["windows"][wk] = {}
        import datetime as dt
        res["windows"][wk]["exam_from"] = dt.datetime.utcfromtimestamp(J.hold0).strftime("%Y-%m-%d"); res["windows"][wk]["exam_to"] = dt.datetime.utcfromtimestamp(J.t_end).strftime("%Y-%m-%d")
        for name, kw in VARIANTS:
            t0 = time.time(); B = RF.train(J, log=lambda *a: None, **kw)
            view = {s: {k2: B["sides"][s]["exam"].get(k2) for k2 in ("monthly", "trades", "win")} | {"off": B["sides"][s].get("off"), "margin": B["sides"][s].get("margin")} for s in ("long", "short")}
            res["windows"][wk][name] = view
            log(f"{wk} {name}: long {view['long']['monthly']}%/mo ({view['long']['trades']}), short {view['short']['monthly']}%/mo ({view['short']['trades']}) in {round(time.time()-t0)}s")
            with open(os.path.join(os.path.dirname(__file__), "studies", "arbiter_windows.json"), "w") as f: json.dump(res, f, indent=1, default=str)
    res["verdicts"] = {}
    for name, _ in VARIANTS[1:]:
        out = {}
        for side in ("long", "short"):
            diffs = []; ok = True
            for wk in res["windows"]:
                a = res["windows"][wk][name][side]; b = res["windows"][wk]["base"][side]
                if a["monthly"] is None or b["monthly"] is None or (a["trades"] or 0) < MIN_TRADES: ok = False; diffs.append(None); continue
                d = round(a["monthly"] - b["monthly"], 2); diffs.append(d)
            done = [d for d in diffs if d is not None]
            if len(done) == len(diffs) and all(d >= GAIN for d in done): out[side] = f"sharper in every window {done}"
            elif done and all(d <= -GAIN for d in done): out[side] = f"worse in every window {done}"
            else: out[side] = f"mixed or too few trades {diffs}"
        res["verdicts"][name] = out
    path = os.path.join(os.path.dirname(__file__), "studies", "arbiter_windows.json")
    with open(path, "w") as f: json.dump(res, f, indent=1, default=str)
    log("saved", path)

if __name__ == "__main__": main()
