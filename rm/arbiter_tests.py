"""ARBITER TESTS (owner, Dec 9: items 5 and 6 of the Active Arbiter audit). Two questions, tested the same honest way as everything else.
They change nothing by themselves: a proven answer goes under "Needs you" (Approve / Decline). Approve of a payoff shape = live on the Arbiter's own
record at the next hourly run (rm/approved.py); Approve of the agreement rules = built in a reviewed change.

  5. PAYOFF SHAPE: the Arbiter aims for +2% with a stop ~4% away, so it must win ~70% of the time just to break even. Would another
     target / stop width / hold do better on the same calls? 24 shapes (targets 1% .. 3%, stop x0.75 or x1, hold 24 or 48 h).
  6. AGREEMENT RULES: a call needs 2+ evidence families for and at most 1 against. Do the calls those rules remove make money?

Material: the Active Arbiter v2's calls (one look every 6 hours, one call per coin and hour) on the brain's FINAL-EXAM months, which the
brain never trained on. Shape: picked on the older half, graded on the newer half against today's shape, paired per call, after the
measured cost; proven = the newer-half gain's day-block bootstrap 5% bound is above zero AND the gain is at least 0.05% a trade.
Rules: proven = the removed calls make money after costs in BOTH halves and the newer half's 5% bound is above zero.
Runs once per brain (weekly), time-gated, like the risk search."""
import time, numpy as np
from . import config as C

H, DAY = 3600, 86400
EVERY = 6
TARGETS = (0.01, 0.01125, 0.015, 0.02, 0.025, 0.03)
STOPX = (0.75, 1.0)
HOLDS = (24, 48)
NOW_SHAPE = (0.02, 1.0, 48)            # today's Arbiter shape: +2%, the volatility stop, 48 h
MIN_CALLS, MIN_GAIN = 30, 0.0005

def calls(J, B, R):
    """v2-graded calls with and without the agreement rules on the exam months: paths for the next 48 bars"""
    from . import referee as RF, shorts as SH
    hold0 = int((B.get("split") or [0, J.hold0])[1]); t_end = int(J.t.max()) - 49 * H
    live = RF.liquid_coins(J)
    rows = np.flatnonzero((J.t >= hold0) & (J.t <= t_end) & (J.t % (EVERY * H) == 0) & np.isin(J.coin, list(live)) & np.isfinite(J.dvol) & np.isfinite(J.Cl))
    if not len(rows): return None
    S = RF.score(J, B, rows); REG = RF.regimes(J, np.unique(J.t[rows])); cfg = SH._entry_cfg(R, history=True)     # no live-state leakage into past months
    Kg = RF._cands(J, B, R, None, cfg, rows, S, REG); Kn = RF._cands(J, B, R, None, {**cfg, "nogates": True}, rows, S, REG)
    out = {}
    for side, sdn in (("long", 1), ("short", -1)):
        if side not in Kg: continue
        g1 = np.array([bool(x) for x in Kg[side]["grade"]]); g0 = np.array([bool(x) for x in Kn[side]["grade"]])
        for p in np.flatnonzero(g0 | g1):
            key = (int(J.t[rows[p]]), int(rows[p])); ev = float((Kg if g1[p] else Kn)[side]["ev"][p])
            if key not in out or ev > out[key][0]: out[key] = (ev, sdn, float(RF.stop_pct(J.dvol[rows[p]])), bool(g1[p]))
    if not out: return None
    keys = sorted(out); I = np.array([k[1] for k in keys]); t = np.array([k[0] for k in keys], np.int64)
    sd = np.array([out[k][1] for k in keys], float); stp = np.array([out[k][2] for k in keys]); gated = np.array([out[k][3] for k in keys])
    Hh = np.full((len(I), 48), np.nan); Ll = Hh.copy(); Cl = Hh.copy(); entry = J.Cl[I].astype(float); idx = {}
    for c in np.unique(J.coin[I]):
        m = np.flatnonzero(J.coin == c); idx[c] = (J.t[m], m)
    for j, i in enumerate(I):
        tt, m = idx[J.coin[i]]; a = np.searchsorted(tt, J.t[i] + H); rr = m[a:a + 48]; rr = rr[(J.t[rr] - J.t[i]) <= 48 * H]
        Hh[j, :len(rr)] = J.H[rr]; Ll[j, :len(rr)] = J.L[rr]; Cl[j, :len(rr)] = J.Cl[rr]
    return {"t": t, "sd": sd, "stop": stp, "gated": gated, "entry": entry, "H": Hh, "L": Ll, "C": Cl}

def _boot_lo(v, days, n=2000, seed=5):
    days = np.asarray(days) // 3                               # 3-day blocks: the 48 h paths of neighbouring calls overlap
    rng = np.random.default_rng(seed); ud = np.unique(days); by = [v[days == d] for d in ud]
    ms = [np.concatenate([by[k] for k in rng.integers(0, len(ud), len(ud))]).mean() for _ in range(n)]
    return float(np.percentile(ms, 5))

def shape_test(E, fee, live=NOW_SHAPE):
    """live = the shape the Arbiter's record uses now (an approved shape, else +2% / stop x1 / 48 h, a plain stand-in for its half-and-trail exits)"""
    from .risklab import first_exit
    g = E["gated"]; t = E["t"][g]
    if g.sum() < 2 * MIN_CALLS: return {"verdict": f"waiting: {int(g.sum())} graded calls on the exam months, needs {2 * MIN_CALLS}"}
    mid = int(np.median(t)); old, new = t < mid, t >= mid
    def rets(T, sx, hold):
        raw, _ = first_exit(E["H"][g], E["L"][g], E["C"][g], E["entry"][g], E["sd"][g], np.full(int(g.sum()), T), np.clip(E["stop"][g] * sx, 0.004, 0.12), hold)
        return raw - fee
    now = rets(*live); rows = []
    for T in TARGETS:
        for sx in STOPX:
            for hold in HOLDS:
                r = rets(T, sx, hold); rows.append({"target": T, "stopx": sx, "hold": hold, "older": round(float(r[old].mean()) * 100, 3), "newer": round(float(r[new].mean()) * 100, 3), "_r": r})
    best = max(rows, key=lambda x: x["older"])
    gain = best["_r"][new] - now[new]; lo = _boot_lo(gain, t[new] // DAY)
    proven = bool(lo > 0 and gain.mean() >= MIN_GAIN and (best["target"], best["stopx"], best["hold"]) != tuple(live))
    for x in rows: x.pop("_r")
    return {"calls": int(g.sum()), "split": mid, "now": {"older": round(float(now[old].mean()) * 100, 3), "newer": round(float(now[new].mean()) * 100, 3)},
            "pick": {k: best[k] for k in ("target", "stopx", "hold", "older", "newer")}, "gainNewer": round(float(gain.mean()) * 100, 3), "lo5": round(lo * 100, 3),
            "proven": proven, "verdict": (f"PROVEN: target {best['target']*100:.2f}%, stop x{best['stopx']}, {best['hold']} h beats today's shape by {gain.mean()*100:+.2f}% a trade on unseen calls"
                                          if proven else f"not proven: the best older-half shape (target {best['target']*100:.2f}%, stop x{best['stopx']}, {best['hold']} h) gained {gain.mean()*100:+.2f}% a trade on the newer half (5% bound {lo*100:+.2f}%)"),
            "top": sorted(rows, key=lambda x: -x["older"])[:6]}

def gates_test(E, fee):
    from .risklab import first_exit
    x = ~E["gated"]; t = E["t"][x]
    if x.sum() < 2 * MIN_CALLS: return {"verdict": f"waiting: {int(x.sum())} calls removed by the agreement rules on the exam months, needs {2 * MIN_CALLS}"}
    T, sx, hold = NOW_SHAPE
    raw, _ = first_exit(E["H"][x], E["L"][x], E["C"][x], E["entry"][x], E["sd"][x], np.full(int(x.sum()), T), np.clip(E["stop"][x] * sx, 0.004, 0.12), hold)
    r = raw - fee; mid = int(np.median(t)); old, new = t < mid, t >= mid; lo = _boot_lo(r[new], t[new] // DAY)
    proven = bool(r[old].mean() > 0 and r[new].mean() > 0 and lo > 0)
    return {"removed": int(x.sum()), "older": round(float(r[old].mean()) * 100, 3), "newer": round(float(r[new].mean()) * 100, 3), "lo5": round(lo * 100, 3), "proven": proven,
            "verdict": ("PROVEN: the calls the agreement rules remove made money after costs in both halves; dropping the rules would add them"
                        if proven else "not proven: the calls the agreement rules remove did not make money reliably; the rules stay")}

def live_shape(R):
    s = R.get("arbiterShape") or {}
    return (s["target"], s["stopx"], s["hold"]) if s.get("target") else NOW_SHAPE

def cards(R, out, yes, no, now):
    """the Needs-you cards of this week's answers. A shape's card carries its own name, a Decline hides that card for 14 days, an Approve counts only for the card it was pressed on"""
    from .layers import _age_days
    pend = R.setdefault("arbiterPending", {}); p_ = (out.get("shape") or {}).get("pick") or {}
    want = {"shape-" + "-".join(f"{v:g}" for v in (p_["target"] * 100, p_["stopx"], p_["hold"])): "shape"} if (out.get("shape") or {}).get("proven") else {}
    if (out.get("gates") or {}).get("proven"): want["gates"] = "gates"
    for k in list(pend):
        if k not in want and not (pend.get(k) or {}).get("approved"): pend.pop(k)
    for k, q in want.items():
        nay = max(no.get(f"arbiter:{k}", ""), no.get("arbiter:shape", "") if k == "shape-3-1-48" else "")      # the Dec 21 card for +3% had the plain name
        if nay and nay > yes.get(f"arbiter:{k}", "") and _age_days(nay) < 14: pend.pop(k, None); continue
        pend.setdefault(k, {"since": now}).update(verdict=out[q]["verdict"], **({"pick": {v: p_[v] for v in ("target", "stopx", "hold")}} if q == "shape" else {}))
        if yes.get(f"arbiter:{k}", "") >= pend[k]["since"][:16] and yes.get(f"arbiter:{k}", "") > nay: pend[k]["approved"] = yes[f"arbiter:{k}"]

def maybe_run(J, mem, log=print, time_left=1e9):
    """once per brain (weekly), after the risk search; proven answers go to Needs you"""
    R = mem.setdefault("referee", {}); old = R.get("arbiterTests") or {}
    from . import referee as RF
    B = RF.load()
    if B is None: return
    stamp = B.get("trainedAt")
    if old.get("brain") == stamp and old.get("at"): return
    if time_left < 5 * 60: log("arbiter tests: postponed (not enough time this run)"); return
    t0 = time.time(); fee = float(C.FEE)                       # the assumed cost (the measured one is entry-only; review Dec 9)
    try: E = calls(J, B, R)
    except Exception as e:
        R["arbiterTests"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "brain": stamp, "why": f"failed: {str(e)[:120]}"}; return
    if E is None: R["arbiterTests"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "brain": stamp, "why": "no graded calls on the exam months"}; return
    out = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "brain": stamp, "fee": fee, "shape": shape_test(E, fee, live_shape(R)), "gates": gates_test(E, fee), "secs": round(time.time() - t0, 1)}
    R["arbiterTests"] = out
    try:
        from .challengers import _owner_decisions
        yes, no = _owner_decisions()
    except Exception: yes, no = {}, {}
    cards(R, out, yes, no, out["at"])
    log(f"   arbiter tests: shape - {out['shape']['verdict'][:110]}; agreement rules - {out['gates']['verdict'][:90]}")
