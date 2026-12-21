"""THE ONE GATEKEEPER (phase E e; owner, Dec 13 00:41-00:43: "several factors turning trades on and off; centralise them ... they must
work in harmony, never conflicting").

Every rule that can stop a trade is listed HERE, once, with its class, the ONE place in the code where it acts, and what it may do:
  SAFETY BRAKES    hard, not learned, never removed; they may only STOP (never open, never resize) and they come FIRST.
  JUDGEMENT GATES  rules that are really evidence. Each must prove itself with the same "Arbiter with vs without gate X" record on the
                   Arbiter's own calls, ON TOP of all the others; the ones that are evidence move INTO the odds over time (per-state
                   family weights absorb the side switch; squeeze / Fed / events become data families / the event phase), so in the end
                   ONE bar on ONE calibrated probability decides.
THE DECISION PATH (fixed order, one function: referee._cands, which Blitz, the real account's copy and the Arbiter's record all read):
  data -> odds (brain + stacked families, rm/layers.py) -> calibration (recal) -> judgement gates -> the bar -> safety brakes.
Nothing here decides a trade: this module only names the rules, writes ONE decision record per call (R['gate']), keeps a 7-day log of
those records, and runs the weekly CONFLICT CHECK (where a judgement gate vetoed a call whose odds cleared the bar: which part won, why,
and what that veto earned or cost once the call was scored)."""
import time, numpy as np

H = 3600
SAFETY, JUDGEMENT = "safety brake", "judgement gate"
GATES = {
    # judgement gates (evidence) - all inside referee._cands, applied in this order
    "unfamiliar":  {"kind": JUDGEMENT, "home": "referee.score (familiarity) -> _cands grade", "what": "a situation unlike anything in the brain's past gets no call (part of the bar: judged with it, no separate record)"},
    "ladder":      {"kind": JUDGEMENT, "home": "referee._cands grade ladder (S/A/B; B = the relaxed bar)", "what": "THE BAR: calibrated odds over break-even plus the learned margin, with the evidence agreeing (2+ families for, few against)"},
    "sideSwitch":  {"kind": JUDGEMENT, "home": "referee.side_live (via referee._v2_side)", "what": "a side whose live record in this market state (or overall) is losing gets no calls"},
    "squeeze":     {"kind": JUDGEMENT, "home": "squeeze.blocked_shorts (via referee._v2_side)", "what": "no NEW shorts during a short-squeeze wave or within 8 h before a Fed decision"},
    "flowConfirm": {"kind": JUDGEMENT, "home": "flowlab.confirm_skip (contestant config only; not live)", "what": "skips calls the short-term flow points clearly against"},
    # how the calls become trades (not evidence; listed so nothing that stops a trade is hidden)
    "onePerCoin":  {"kind": "trade rule", "home": "shorts._stream (one call per coin, its better side) and Blitz: one trade at a time", "what": "Blitz holds one trade at a time; a coin's better side only"},
    # safety brakes (hard) - they only stop
    "staleData":   {"kind": SAFETY, "home": "referee._trade / Blitz: newest hour older than 4 h", "what": "never enter at a stale price after a data outage"},
    "liquidity":   {"kind": SAFETY, "home": "referee.liquid_coins (top 40)", "what": "only the most liquid coins are scanned"},
    "paperKill":   {"kind": SAFETY, "home": "kill switch on the Arbiter's record (A['paused'])", "what": "the Arbiter's paper record stops opening after a deep fall or a hit rate far below its odds; ONE kill switch with realGuards: one Needs-you card, one Resume button (rm/killswitch.py)"},
    "realGuards":  {"kind": SAFETY, "home": "realcopy.run (paused / kill floor, account mode error, not funded, a position already open, signal older than 2 h, not tradable)", "what": "the real account opens nothing unsafe"},
}
ORDER = ("unfamiliar", "ladder", "sideSwitch", "squeeze", "flowConfirm")
LOG_DAYS = 7
STATUS = ("CATALOGUED AND RECORDED (Dec 13): every rule that can stop a trade is named here with its one place, and every call gets a decision "
          "record. The decisions themselves have NOT been moved yet: the judgement gates still veto directly; each is moved into the odds only "
          "after its record shows it is evidence (owner's plan), one at a time, reviewed.")

def record(R, K, J, rows, pos_new, newest, v2side=None):
    """ONE decision record per call at the newest hour, from the very arrays the decision used (K = referee._cands output with the v2
    config, whose 'gates' arrays ARE the decision: a call is graded exactly when every gate passes). Writes R['gate'] and the 7-day log."""
    calls = []
    for side, k in K.items():
        g = k.get("gates") or {}
        for pos in pos_new:
            i = int(rows[pos]); v = {n: bool(np.asarray(g[n])[pos]) for n in ORDER if n in g}      # True = this gate lets the call through
            fails = [n for n in ORDER if n in v and not v[n]]
            calls.append({"coin": str(J.coin[i]), "side": side, "t": int(J.t[i]), "p": round(float(np.asarray(k["prob"])[pos]), 3),
                          "breakEven": round(float(np.asarray(k["be"])[pos]), 3), "grade": (None if k["grade"][pos] is None else str(k["grade"][pos])),
                          "pass": v, "stoppedBy": fails[0] if fails else None, "alsoBy": fails[1:]})
    S = R.setdefault("gate", {}); S.update(t=int(newest), at=time.strftime("%Y-%m-%d %H:%M", time.gmtime())); S.pop("error", None)
    S["calls"] = sorted(calls, key=lambda c: -(c["p"] - c["breakEven"]))[:20]
    S["stoppedCount"] = {n: sum(1 for c in calls if c["stoppedBy"] == n) for n in ORDER}
    lg = S.setdefault("log", [])
    if not lg or lg[-1][0] != int(newest):                         # only calls the bar (ladder) let through: a later gate stopping one is a disagreement
        keep = sorted([c for c in calls if c["pass"].get("ladder")], key=lambda c: -(c["p"] - c["breakEven"]))[:40]
        lg.append([int(newest), [[c["coin"], c["side"], c["p"], c["breakEven"], c["stoppedBy"], 1 if c["grade"] else 0, c["alsoBy"]] for c in keep]])
    S["log"] = [x for x in lg if x[0] >= int(newest) - LOG_DAYS * 86400]
    return S

def brakes(R, newest=None):
    """the safety brakes' state right now, read from where they act"""
    from . import lanes as LN
    A = LN.arbiter_acct(R) or {}; X = R.get("real") or {}; now = time.time(); out = {}
    out["staleData"] = ({"on": None, "why": "no decision record yet"} if not newest else
                        {"on": newest < now - 4 * H, "why": "newest hour is older than 4 h" if newest < now - 4 * H else "data fresh"})
    out["liquidity"] = {"on": False, "why": "always on: only the top 40 coins are scanned"}
    out["paperKill"] = {"on": bool(A.get("paused")), "why": str(A.get("paused") or "not tripped")}
    stop = X.get("paused") or X.get("error") or X.get("waiting")
    busy = bool(X.get("pos"))
    out["realGuards"] = {"on": bool(stop), "why": str(stop) if stop else ("one trade at a time: a position is open" if busy else "all clear")}
    return out

def board(R):
    """for the dashboard's 'What decides right now': every gate, its class, where it acts, and its state with the reason"""
    S = R.get("gate") or {}; br = brakes(R, S.get("t")); sc = S.get("stoppedCount") or {}; cf = (R.get("gateConflicts") or {})
    rows = []
    for n, g in GATES.items():
        if g["kind"] == SAFETY: state, why = ("STOPPING" if br.get(n, {}).get("on") else "no record yet" if br.get(n, {}).get("on") is None else "clear"), br.get(n, {}).get("why")
        elif n not in ORDER: state, why = "applies after the gates", ""
        else:
            k = sc.get(n, 0)
            state = ("no decision record yet" if not S.get("at") else f"stopped {k} call{'s' if k != 1 else ''} this hour" if k else "let every call through this hour")
            why = (cf.get("gates") or {}).get(n, {}).get("summary") or ""
        rows.append({"name": n, "kind": g["kind"], "home": g["home"], "what": g["what"], "state": state, "why": why})
    return {"at": S.get("at"), "gates": rows, "conflicts": cf.get("summary"), "conflictAt": cf.get("at"), "status": STATUS, "error": S.get("error")}

def conflict_check(R, scored=None, force=False):
    """WEEKLY (owner's harmony rule; every 7 days from its first run): over the last 7 days of decision records, a call the bar (the grade
    ladder: odds + agreement) let through but a later judgement gate stopped is a disagreement between two parts. Shows which part won
    (the gate, while it stays a gate) and, once those calls are scored (48 h), what the calls ONLY that gate stopped would have earned per
    day: that is the 'with vs without gate X' evidence for moving the gate into the odds or keeping it. One market move = one coin, side
    and 6 hours (the ledger's unit), counted once."""
    S = R.get("gate") or {}; now = time.time(); prev = R.get("gateConflicts") or {}
    if not force and prev.get("t") and now - prev["t"] < 6.5 * 86400: return prev
    if scored is None:
        from . import integrity as IG; scored = IG._scored(R)
    idx = {(x.get("coin"), x.get("side"), int(x["t"]) // (6 * H)): x for x in scored if x.get("t") is not None}
    seen = {}; days = set()
    for entry in S.get("log") or []:
        t, calls = entry[0], entry[1]; days.add(t // 86400)
        for c in calls:
            coin, side, stopped = c[0], c[1], c[4]; also = c[6] if len(c) > 6 else []
            if not stopped or stopped == "ladder": continue
            seen.setdefault((coin, side, t // (6 * H)), (stopped, also))
    out = {n: {"vetoed": 0, "only": 0, "scored": 0, "won": 0, "ret": 0.0} for n in ORDER}
    for key, (stopped, also) in seen.items():
        for n in [stopped] + list(also): out[n]["vetoed"] += 1
        if also: continue                                              # stopped by more than one gate: not evidence for any single one
        o = out[stopped]; o["only"] += 1; x = idx.get(key)
        if x is not None and x.get("y") is not None: o["scored"] += 1; o["won"] += int(x["y"]); o["ret"] += float(x.get("ret") or 0)
    nd = max(1, len(days)); gates = {}
    for n, o in out.items():
        if not o["vetoed"]: continue
        per = round(o["ret"] * 100 / nd, 3) if o["scored"] else None
        verdict = ("the calls only it stopped would have lost: it earns its place" if per is not None and per < 0 else
                   "the calls only it stopped would have won: candidate to move into the odds or retire" if per is not None and per > 0 else "waiting for the vetoed calls to be scored")
        gates[n] = {**o, "ret": round(o["ret"] * 100, 2), "perDay": per,
                    "summary": f"stopped {o['vetoed']} market moves the bar had passed in {nd} days ({o['only']} by this gate alone); "
                               + (f"scored {o['scored']}: won {o['won']}, {per:+.2f}% a day if taken -> {verdict}" if per is not None else verdict)}
    n_conf = len(seen)
    res = {"t": now, "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "days": nd, "gates": gates, "conflicts": n_conf,
           "summary": (f"{n_conf} disagreements in {nd} days (a gate stopped a call the bar had passed); the gate won each time (it is a judgement gate)" if n_conf
                       else f"no disagreement in {nd} days")}
    R["gateConflicts"] = res
    return res
