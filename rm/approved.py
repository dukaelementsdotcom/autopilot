"""EVERY APPROVE HAS A BUILDER (owner, Dec 22: "the needs-you buttons must work ... other things that will appear in the future are planned to work as well").

  payoff shape (arbiter:shape)  -> live at the next hourly run on the Arbiter's own record (target / stop width / time limit of its trades; full exit at the target,
                                   exactly what the test measured). Blitz keeps its own exits and size. Decline = the old shape again.
  invented formulas (voter:*)   -> at the next weekly retrain the brain is trained twice: as it is, and with every approved formula moved or removed. The changed brain is
                                   used only if, on months it never saw, its odds are as good (within 0.0005), no side switches, the number of calls holds and a call earns no less.
                                   All are tried together. Either way each approval gets its final answer. Decline of a live one = out again at the next retrain.
  other cards                   -> stay in the list 'Approved, being built' with their age; health warns when one is older than 14 days."""
import re, time
SHAPE = "arbiter:shape"; TOL = 0.0005

def _at(at):
    from .calmtrend import _epoch
    return _epoch(at)

def is_shape(k): return str(k) == "shape" or str(k).startswith("shape-")
def shape_text(T, sx, hold): return f"+{T * 100:g}%, stop x{sx:g}, {hold:g} h"
OLD_EXITS = "half at +2%, the rest trailed, one add, 72 h at most"

def hourly(R, now_iso, log=print):
    """marks every approved weekly-test card at once (it used to wait for next week's test) and switches the payoff shape.
    Every proposed shape has its own card name (arbiter:shape-<target>-<stop>-<hours>; the first one, Dec 21, was plain arbiter:shape), so declining a new proposal never
    touches the live one. An Approve counts only for the card it was pressed on (newer than the card's 'since')."""
    from .challengers import _owner_decisions, _receipt
    ok, no = _owner_decisions(); pend = R.setdefault("arbiterPending", {}); cur = R.get("arbiterShape") or {}
    for k, p in list(pend.items()):
        at, nay = ok.get(f"arbiter:{k}", ""), no.get(f"arbiter:{k}", "")
        if not isinstance(p, dict): continue
        if at and at > nay and at >= str(p.get("since") or "")[:16]: p["approved"] = at
        elif nay and nay >= at and nay >= str(p.get("since") or "")[:16]: pend.pop(k)                     # declined: the card goes now, not at next week's test
    key = cur.get("key") or SHAPE
    if cur and no.get(key, "") > (cur.get("approvedAt") or ""):
        _receipt(R, key, cur["approvedAt"], f"reversed {now_iso}: new trades of the Arbiter's record use its old exits again ({OLD_EXITS})"); R["arbiterShape"] = cur = {}; log("payoff shape: reversed by the owner")
    todo = sorted((p["approved"], k) for k, p in pend.items() if is_shape(k) and isinstance(p, dict) and p.get("approved") and p["approved"] > no.get(f"arbiter:{k}", ""))
    for at, k in todo:
        m = re.search(r"target ([\d.]+)%, stop x([\d.]+), (\d+) h", str(pend[k].get("verdict") or "")); q = pend[k].get("pick") or ({"target": round(float(m.group(1)) / 100, 5), "stopx": float(m.group(2)), "hold": int(m.group(3))} if m else None)
        if not q or at <= (cur.get("approvedAt") or ""): continue
        R["arbiterShape"] = cur = {"target": q["target"], "stopx": q["stopx"], "hold": int(q["hold"]), "since": now_iso, "approvedAt": at, "key": f"arbiter:{k}", "verdict": pend[k].get("verdict")}
        _receipt(R, f"arbiter:{k}", at, f"applied {now_iso}: new trades of the Arbiter's record aim at {shape_text(cur['target'], cur['stopx'], cur['hold'])} at most; Blitz keeps its own exits"); log(f"payoff shape: live, {shape_text(cur['target'], cur['stopx'], cur['hold'])}")
        pend.pop(k, None)
    return R.get("arbiterShape") or {}

def shape_of(R, cfg, A=None):
    """the approved payoff shape for a new trade of the Arbiter's own record (that one account, found by identity); {} for everybody else"""
    from .lanes import arbiter_acct
    s = (R or {}).get("arbiterShape") or {}
    return s if s.get("target") and A is not None and A is arbiter_acct(R) and cfg.get("active") and not cfg.get("volTarget") else {}

def waiting(R):
    """approved cards that still need a hand-built change: [{key, at, days}]"""
    out = []
    for pre, q in (("lab", "labPending"), ("arbiter", "arbiterPending"), ("aftershock", "aftershockPending"), ("calm", "calmPending"), ("fluid", "fluidPending"), ("impulse", "impulsePending")):
        for k, p in (R.get(q) or {}).items():
            if isinstance(p, dict) and p.get("approved"): out.append({"key": f"{pre}:{k}", "at": p["approved"], "days": round((time.time() - _at(p["approved"])) / 86400, 1)})
    n = [c for _, c in voter_waiting(R) if c.get("approvedAt")]
    if n: out.append({"key": f"{len(n)} invented formulas: tried at the next weekly retrain", "at": min(c.get("approvedAt") or "" for c in n), "days": round((time.time() - min(_at(c.get("approvedAt")) for c in n)) / 86400, 1)})
    return out

# ── the invented formulas ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def voter_waiting(R):
    """[(formula id, change)] approved and not tried yet"""
    return [(f, c) for f, c in (R.get("voterChanges") or {}).items() if isinstance(c, dict) and str(c.get("state") or "").startswith(("approved, waiting", "waiting for Monday"))]

def voter_changes(R):
    """{full formula id: ('remove', None) or ('rehome', group)}: approved ones waiting for their trial, and the ones already live"""
    out = {}
    for fid, c in (R.get("voterChanges") or {}).items():
        if isinstance(c, dict) and str(c.get("state") or "").startswith(("approved, waiting", "waiting for Monday", "live since")) and c.get("action") in ("remove", "rehome"): out[c.get("id") or fid] = (c["action"], c.get("group"))
    return out

def fams_with(fams, changes):
    """the brain's groups after the changes: a removed formula leaves its group, a re-homed one moves; a group left with fewer than 2 measurements goes"""
    out = {f: list(c) for f, c in fams.items()}
    for fid, (act, grp) in (changes or {}).items():
        col = f"p_{fid}"
        if not any(col in c for c in out.values()): continue
        if act == "rehome" and grp not in out: continue
        for c in out.values():
            if col in c: c.remove(col)
        if act == "rehome": out[grp].append(col)
    return {f: c for f, c in out.items() if len(c) >= 2}

def exam_loss(J, B):
    """log loss of the brain's odds on the exam months it never trained on, both sides (one look every 6 hours)"""
    import numpy as np
    from . import referee as RF
    X = RF._rows(J, J.hold0, J.t_end - RF.HORIZON * RF.H, every=6); S = RF.score(J, B, X); out = {}; stp = RF.stop_pct(J.dvol[X])
    for name in B["sides"]:
        y, _ = RF.barrier(J, X, 1 if name == "long" else -1, RF.TARGET, stp, RF.HORIZON); p = np.clip(S[name]["prob"], 1e-3, 1 - 1e-3); out[name] = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return out

def exam_calls(R, J, B):
    """the calls the Arbiter would have graded on the same unseen months: how many a day, and what each earned after costs (+2% / stop / 48 h)"""
    import numpy as np
    from . import arbiter_tests as AT, config as C
    from .risklab import first_exit
    E = AT.calls(J, B, R)
    if E is None or not E["gated"].any(): return {"n": 0, "net": None, "sides": {}}
    g = E["gated"]; T, sx, hold = AT.NOW_SHAPE; raw, _ = first_exit(E["H"][g], E["L"][g], E["C"][g], E["entry"][g], E["sd"][g], np.full(int(g.sum()), T), np.clip(E["stop"][g] * sx, 0.004, 0.12), hold)
    sd = E["sd"][g]; return {"n": int(g.sum()), "net": round(float(raw.mean() - C.FEE) * 100, 3), "sides": {s: int((sd == v).sum()) for s, v in (("long", 1), ("short", -1))}}

def trial(R, J, plain, train, now_iso, log=print):
    """plain = the freshly trained brain with the groups as they are live. Trains the changed one and compares on the months neither has seen. The changed brain is used only if
    (1) its odds are as good, (2) no side switches on or off, (3) it grades at least 9 calls for every 10 and at most 13, (4) a graded call earns no less.
    Grading counts how many groups agree, so moving formulas can change WHICH calls are taken even when the odds stay the same (review, Dec 22)."""
    new = voter_waiting(R)
    if not new: return plain
    cols = {c for f in plain["fams"].values() for c in f}; todo = [x for x in new if f"p_{x[1].get('id') or x[0]}" in cols]
    for f, c in new:
        if (f, c) not in todo: c.update(state=f"tested {now_iso}, nothing to change: the formula is no longer in the brain", answeredAt=now_iso)
    if not todo: return plain
    B2 = train(voter_changes(R)); a, b = exam_loss(J, plain), exam_loss(J, B2); d = {s: round(b[s] - a[s], 5) for s in a}; bad = []
    if not (sum(d.values()) / len(d) <= TOL and max(d.values()) <= 2 * TOL): bad.append("the odds got worse")
    sw = [s for s in a if any(bool(plain["sides"][s].get(q)) != bool(B2["sides"][s].get(q)) for q in ("live", "off"))]
    if sw: bad.append(f"it would switch {' and '.join(sw)} on or off")
    x, y = exam_calls(R, J, plain), exam_calls(R, J, B2)
    if x["n"] and not (.9 * x["n"] <= y["n"] <= 1.3 * x["n"]): bad.append(f"it changes the number of calls too much ({x['n']} to {y['n']})")
    for s, n_ in x["sides"].items():                                                                       # each side by itself too (a small side moves more by chance)
        if n_ >= 50 and not (.8 * n_ <= y["sides"].get(s, 0) <= 1.5 * n_): bad.append(f"it changes the number of {s} calls too much ({n_} to {y['sides'].get(s, 0)})")
    if x["n"] and y["n"] and y["net"] < x["net"]: bad.append(f"a call did not earn as much, so it is not shown to be safe ({x['net']:+.2f}% to {y['net']:+.2f}%)")
    if not x["n"]: bad.append("no graded calls to compare on")
    note = "odds error on the unseen months " + ", ".join(f"{s} {a[s]:.4f} -> {b[s]:.4f}" for s in a) + f"; graded calls {x['n']} -> {y['n']}, each {x['net']}% -> {y['net']}% after costs"
    log(f"invented formulas ({len(todo)} together): {note}: {'USED' if not bad else 'kept as before: ' + '; '.join(bad)}")
    for _, c in todo: c.update(state=(f"live since {now_iso}: {note}" if not bad else f"tested {now_iso} together with the others, not used: {'; '.join(bad)} ({note})"), answeredAt=now_iso)
    return plain if bad else B2
