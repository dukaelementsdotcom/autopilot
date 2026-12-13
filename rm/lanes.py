"""TWO LANES (owner, Dec 11 plan, built Dec 12). "Oil and water": the Arbiter decides WHAT to trade; Blitz decides how a trade is
handled (entries, exits, take-profit, stops). A better Arbiter replaces the Arbiter; only a better Blitz replaces Blitz.

ARBITER LANE  data and how evidence is weighed: every odds contestant (data witnesses, full-data, online learning, subtraction tests) and the
              weighing contestants in ARBITER_POLICY. Judged on the Arbiter's own calls (the ledger). Promotes ONLY into the Arbiter, and only
              with the owner's Approve.
EXIT ARMS     (owner, Dec 13: supersedes the Dec 11 "Blitz lane") exits, take-profit and stops belong to the ARBITER: the Blitz Lab arms
              (rm/blitz.py) are the Arbiter's exit/stop contestants, judged on the Arbiter's own best graded calls (the stream Blitz trades),
              all at one flat size (size is never under test). They NEVER promote themselves: a winner goes to "Needs you"; with the owner's
              Approve it becomes the Arbiter's exit rule in a reviewed change, and Blitz and the real account follow it (real money: full review).
BLITZ         = size only (30% margin at 20x, fixed; the owner changes it by hand). The Arbiter makes NO sizing decisions: its record
              ('active') trades every call at one flat size (referee.FLAT_RISK).
RECORDS       not contestants: 'active' is the one Arbiter's own paper record (its calls traded on paper), 'blitz' is Blitz's paper account
              (the real account copies it). They never promote, never retire, never restart.
Anything else (strategies, sizing rules) is retired with its records kept (R['parked'] / the archive)."""

import time
RECORDS = ("active", "blitz")
EXIT_ARMS_LANE = "arbiter"                                 # owner, Dec 13: exit/stop contestants race in the Arbiter lane
ARBITER_POLICY = ("climate-side", "flow-confirm")          # weigh the evidence differently (side switch, filter); still the Arbiter's own calls
GRANDFATHERED = {"events-aware": "2026-12-12 23:59"}        # owner approved it (Dec 12 09:50) before the lanes existed: that approval is honoured once
BLITZ_MARGIN, BLITZ_LEV = 0.30, 20                         # FIXED (owner rule Dec 11). Repeated in rm/shorts.py and rm/blitz.py; a test checks they agree

def lane_of(name, c=None):
    """'record', 'arbiter', 'blitz' or 'retired' for a contestant name (c = its R['chal'] entry, if any)"""
    if name in RECORDS: return "record"
    if name in ARBITER_POLICY: return "arbiter"
    if (c or {}).get("kind") == "odds" or name.startswith(("witness-", "without-", "online-")) or name in ("recal", "full-data"): return "arbiter"
    return "retired"

def promotable(name, c=None, approved_at=None):
    """may this contestant change the Arbiter? Only the Arbiter lane (plus an approval given before the lanes existed)"""
    if lane_of(name, c) == "arbiter": return True
    g = GRANDFATHERED.get(name)
    return bool(g and approved_at and approved_at <= g)

def arbiter_equity_at(R, t):
    """the Arbiter record's equity at time t (its curve), for 'how did the Arbiter do since X' comparisons"""
    A = arbiter_acct(R) or {}; cv = [c for c in (A.get("curve") or []) if c[0] <= (t or 0)]
    return float(cv[-1][1]) if cv else float(A.get("start") or 500.0)

def rebase_once(R, log=print):
    """review Dec 12: 'since birth' baselines were taken from the removed one-a-day account; re-take them from the Arbiter's record, once"""
    if R.get("lanesRebased"): return
    n = 0
    for k, c in (R.get("chal") or {}).items():
        a = c.get("acct")
        if a and k not in RECORDS and a.get("champAtBirth") is not None: a["champAtBirth"] = arbiter_equity_at(R, a.get("bornT")); n += 1
    W = (R.get("wide") or {}).get("acct")
    if W and W.get("champAtBirth") is not None:
        bt = (W.get("curve") or [[None]])[0][0]; W["champAtBirth"] = arbiter_equity_at(R, bt); n += 1
    R["lanesRebased"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); log(f"lanes: {n} 'since birth' baselines re-taken from the Arbiter's record")

def arbiter_acct(R):
    """the one Arbiter's paper record (its calls traded on paper; the Active Arbiter v2's account). None until it exists."""
    return (((R or {}).get("chal") or {}).get("active") or {}).get("acct")

PARKED_KEEP = 60
def trim_parked(R):
    """audit Dec 13: R['parked'] grew without limit; the oldest records move to the permanent archive (state/archive/parked), never lost"""
    P = R.get("parked") or {}
    if len(P) <= PARKED_KEEP: return 0
    old = sorted(P, key=lambda k: str((P[k] or {}).get("parkedAt") or ""))[:len(P) - PARKED_KEEP]
    from . import archive; archive.keep("parked", [{"name": k, **(P[k] or {})} for k in old])
    for k in old: P.pop(k, None)
    return len(old)

def flat_restart_once(R, log=print):
    """audit Dec 13: Arbiter-lane accounts now trade the record's one flat size; their older, grade-sized history is parked once and they
    start fresh, so 'since birth' compares like with like"""
    if R.get("flatRestart"): return 0
    n = 0; now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    for k in ARBITER_POLICY:
        c = (R.get("chal") or {}).get(k) or {}; a = c.pop("acct", None)
        if a: R.setdefault("parked", {})[f"{k}-graded-size-Dec13"] = {"parkedAt": now, "why": "owner's rule Dec 13: no sizing in the Arbiter; restarted at the flat size", "start": a.get("start"), "equity": a.get("equity", a.get("cash")), "closed": a.get("closed", [])[-60:], "open": a.get("open", [])}; n += 1
    R["flatRestart"] = now; log(f"lanes: {n} Arbiter-lane accounts restarted at the flat size (records parked)")
    return n
