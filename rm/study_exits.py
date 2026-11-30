"""EXIT-TIMING STUDY on the live scored-call ledger (owner, Nov 30): learn how long a trade should be held and when a time-decaying profit target should shrink, from the calls we actually made.

Why the ledger: each row is a call the system made live, with the information available at that moment, and it was scored later. It is not a fitted backtest, so it is the closest thing we have to out-of-sample evidence. It is hypothetical (no real fills), so the result is a hypothesis to test forward, not a proof.

For every call we walk the hourly bars after entry (price as the owner sees it: entry at the call's price, moves measured on price):
  reach[x][h]      share of calls that have reached a favourable move of x by hour h, before the stop
  hazard[x][h]     of the calls still open and not stopped at hour h-1, the share that reach x in hour h (the decay signal)
  timeClose[h]     mean favourable return if the trade is closed at the close of hour h (the pure time-exit curve)
  by session       the same reach numbers split by the UTC hour of entry (Asia 00-07, London 07-13, New York 13-21, late 21-24) and by regime
Outputs rm/studies/exit_curve.json. Nothing is changed live; the numbers only decide which exits get tested forward."""
import json, os, numpy as np
from . import config as C, features
from .judge import Judge

HOUR = 3600; MAXH = 48
XS = (0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.05)
SESS = (("Asia 00-07", 0, 7), ("London 07-13", 7, 13), ("New York 13-21", 13, 21), ("Late 21-24", 21, 24))

def walk(bars, t, px, sd, stop):
    """per-hour favourable path of one call, or None if the entry bar is missing"""
    T, O, Hh, Ll, Cc = bars; j = int(np.searchsorted(T, t))
    if j + MAXH >= len(T) or T[j] != t: return None
    fav = np.full(MAXH, np.nan); close = np.full(MAXH, np.nan); stopped = np.zeros(MAXH, bool); dead = False
    mom2 = sd * (Cc[j + 2] / Cc[j] - 1)                                   # favourable move over the first 2 hours (the veto signal)
    for k in range(1, MAXH + 1):
        if dead: break
        hi, lo, cl = Hh[j + k], Ll[j + k], Cc[j + k]
        adverse = (lo / px - 1) if sd > 0 else (1 - hi / px)
        if adverse <= -stop: stopped[k - 1:] = True; dead = True; break        # stop before target inside the bar (conservative)
        fav[k - 1] = (hi / px - 1) if sd > 0 else (1 - lo / px); close[k - 1] = sd * (cl / px - 1)
    return fav, close, stopped, mom2

def main():
    blocks = []
    try: blocks = json.load(open(f"{C.STATE_DIR}/memory.json")).get("blocks") or []
    except Exception as e: print("no blocks:", e)
    J = Judge(features.build(blocks=blocks))
    mem = json.load(open(f"{C.STATE_DIR}/memory.json")); calls = (mem.get("referee") or {}).get("ledger") or []
    cache = {}; rows = []
    for c in calls:
        coin = c.get("coin"); px = c.get("px"); stop = c.get("stop")
        if not coin or not px or not stop: continue
        if coin not in cache:
            try: cache[coin] = J._bars(coin)
            except Exception: cache[coin] = None
        if cache[coin] is None: continue
        sd = 1 if c.get("side") == "long" else -1
        w = walk(cache[coin], int(c["t"]), float(px), sd, float(stop))
        if w is None: continue
        hr = int((int(c["t"]) // HOUR) % 24)
        rows.append({"fav": w[0], "close": w[1], "stopped": w[2], "mom2": float(w[3]), "hour": hr, "reg": c.get("reg") or "unknown", "side": "long" if sd > 0 else "short",
                     "grade": c.get("grade") or "none", "stop": float(stop), "prob": c.get("prob"), "be": c.get("be"), "need": c.get("need"),
                     "nfor": c.get("nfor", 0), "nag": c.get("nag", 0), "unf": bool(c.get("unf")), "y": c.get("y"), "ret": c.get("ret")})
    n = len(rows)
    out = {"calls": n, "note": "hypothetical live calls scored on the hourly path; no fills; a hypothesis to test forward", "reach": {}, "hazard": {}, "timeClose": {}, "bySession": {}, "byRegime": {}, "bySide": {}}
    if n < 100:
        out["verdict"] = "too few calls with a usable path"; _save(out); return
    SHOW = (0, 1, 3, 5, 7, 11, 23, 47)                                   # hours 1, 2, 4, 6, 8, 12, 24, 48
    def block(sub):
        R = {}
        for x in XS:
            hit = np.zeros(MAXH); hz = np.zeros(MAXH); at_risk = np.zeros(MAXH)
            for r in sub:
                f, st = r["fav"], r["stopped"]
                first = next((k for k in range(MAXH) if not np.isnan(f[k]) and f[k] >= x and not st[k]), None)
                if first is not None: hit[first:] += 1
                for k in range(MAXH):
                    if k == 0 or (not st[k - 1] and (first is None or first >= k)):
                        at_risk[k] += 1
                        if first == k: hz[k] += 1
            R[f"{x*100:g}%"] = {"reachByHour": {str(h + 1): round(float(hit[h] / len(sub)), 3) for h in SHOW},
                                "hazardByHour": {str(h + 1): round(float(hz[h] / max(1, at_risk[h])), 4) for h in SHOW}}
        tc = []
        for h in range(MAXH):
            v = [r["close"][h] for r in sub if not np.isnan(r["close"][h]) and not r["stopped"][h]]
            tc.append(round(float(np.mean(v)) * 100, 3) if v else None)
        return R, {str(h + 1): tc[h] for h in SHOW}
    out["reach"], out["timeClose"] = block(rows)
    out["veto"] = veto_study(rows)
    out["capStopAware"] = cap_study(rows)
    out["grades"] = grade_study(rows)
    out["gradeScored"] = {g: arbiter_score([r for r in rows if r["grade"] == g]) for g in ("S", "A", "B", "none")}
    out["gradeBars"] = bar_study(rows)
    for name, a, b in SESS:
        sub = [r for r in rows if a <= r["hour"] < b]
        if len(sub) >= 100: out["bySession"][name] = {"calls": len(sub), "timeClose_pct": block(sub)[1]}
    for reg in sorted({r["reg"] for r in rows}):
        sub = [r for r in rows if r["reg"] == reg]
        if len(sub) >= 100: out["byRegime"][reg] = {"calls": len(sub), "timeClose_pct": block(sub)[1]}
    for side in ("long", "short"):
        sub = [r for r in rows if r["side"] == side]
        if len(sub) >= 100: out["bySide"][side] = {"calls": len(sub), "timeClose_pct": block(sub)[1]}
    _save(out)

def veto_study(rows):
    """Does a strong 2-hour favourable move predict more gain later? Calls still open and not stopped at hour 2.
    veto = favourable move over the first 2 hours >= 2% (the high bar used in rm/short_sweep.py).
    For each group: how many, mean further favourable move from hour 2 to hour 12 (close to close, stops first), and share that gain 2% or more."""
    out = {}
    for name, sub in (("all", rows), ("short", [r for r in rows if r["side"] == "short"]), ("long", [r for r in rows if r["side"] == "long"])):
        g = {"vetoed": [], "not_vetoed": []}
        for r in sub:
            if r["stopped"][:2].any() or np.isnan(r["close"][1]) or np.isnan(r["close"][11]): continue
            if np.isnan(r["mom2"]): continue
            if r["stopped"][11]: continue
            further = (r["close"][11] - r["close"][1]) * 100                  # % favourable price move from hour 2 close to hour 12 close
            g["vetoed" if r["mom2"] >= 0.02 else "not_vetoed"].append(further)
        out[name] = {k: {"calls": len(v), "meanFurther12hPct": round(float(np.mean(v)), 3) if v else None,
                         "share2pctPlus": round(float(np.mean([x >= 2 for x in v])), 3) if v else None} for k, v in g.items()}
    return out

def net_at(r, h):
    """net return of a call closed at the close of hour h (1-based), stop first, after the round-trip fee. Stopped calls count as the full stop."""
    if r["stopped"][h - 1]: return -r["stop"] - C.FEE
    v = r["close"][h - 1]
    return None if np.isnan(v) else float(v) - C.FEE

def _summ(vals):
    v = [x for x in vals if x is not None]
    if not v: return {"calls": 0}
    a = np.array(v) * 100
    return {"calls": len(v), "meanNetPct": round(float(a.mean()), 3), "winPct": round(float((a > 0).mean() * 100), 1)}

def cap_study(rows):
    """stop-aware, fee-aware: what a time cap does to the net result (same calls, same stop; only the duration differs)"""
    out = {}
    for name, sub in (("all", rows), ("short", [r for r in rows if r["side"] == "short"]), ("long", [r for r in rows if r["side"] == "long"])):
        out[name] = {f"{h}h": _summ([net_at(r, h) for r in sub]) for h in (1, 2, 4, 8, 12, 24, 48)}
    return out

def grade_study(rows):
    """are the bars right? net result of each grade held to 12 hours (stop first, fee after), by side and by market regime"""
    out = {}
    for g in ("S", "A", "B", "none"):
        sub = [r for r in rows if r["grade"] == g]
        out[g] = {"all": _summ([net_at(r, 12) for r in sub]),
                  "short": _summ([net_at(r, 12) for r in sub if r["side"] == "short"]),
                  "long": _summ([net_at(r, 12) for r in sub if r["side"] == "long"]),
                  "byRegime": {reg: _summ([net_at(r, 12) for r in sub if r["reg"] == reg]) for reg in sorted({r["reg"] for r in sub})}}
    return out

def arbiter_score(sub):
    """the Arbiter's own scoring (ledger y = hit target before stop within its horizon; ret = realized return, after fee)"""
    v = [r for r in sub if r.get("y") is not None and r.get("ret") is not None]
    if not v: return {"calls": 0}
    return {"calls": len(v), "hitPct": round(100 * float(np.mean([r["y"] for r in v])), 1), "meanRetPct": round(100 * float(np.mean([r["ret"] for r in v])), 3),
            "breakEvenHitPct": round(100 * float(np.mean([r["be"] for r in v if r.get("be") is not None])), 1) if any(r.get("be") is not None for r in v) else None}

def bar_study(rows):
    """descriptive: how many calls pass each relaxed version of the grade bars, and what they earned held 12 hours (net of stop and fee).
    Bar = break-even + margin x k (k=1 is the current A bar; the current B bar is k=0.5), support = families for, against = families against."""
    rs = [r for r in rows if r.get("prob") is not None and r.get("be") is not None and r.get("need") is not None]
    out = {"calls": len(rs), "rows": []}
    for k in (1.0, 0.5, 0.25, 0.0):
        for sup in (2, 1, 0):
            for agn in (1, 2, 9):
                for unf_ok in (False, True):
                    sel = []
                    for r in rs:
                        m = r["need"] - r["be"]
                        if (not unf_ok) and r["unf"]: continue
                        if r["prob"] >= r["be"] + m * k and r["nfor"] >= sup and r["nag"] <= agn: sel.append(r)
                    if len(sel) < 30: continue
                    sh = [r for r in sel if r["side"] == "short"]
                    out["rows"].append({"barK": k, "minSupport": sup, "maxAgainst": agn, "unfamiliarAllowed": unf_ok, "scored": arbiter_score(sel), "scoredShort": arbiter_score(sh)})
    return out

def _save(out):
    os.makedirs("rm/studies", exist_ok=True); json.dump(out, open("rm/studies/exit_curve.json", "w"), indent=1)
    print(json.dumps({k: out.get(k) for k in ("calls", "timeClose")}, default=str)[:1200])

if __name__ == "__main__": main()
