"""TWO LANES (owner, Dec 11 plan, built Dec 12). "Oil and water": the Arbiter decides WHAT to trade; Blitz decides how a trade is
handled (entries, exits, take-profit, stops). A better Arbiter replaces the Arbiter; only a better Blitz replaces Blitz.

ARBITER LANE  data and how evidence is weighed: every odds contestant (data witnesses, full-data, online learning, subtraction tests) and the
              weighing contestants in ARBITER_POLICY. Judged on the Arbiter's own calls (the ledger). Promotes ONLY into the Arbiter, and only
              with the owner's Approve.
BLITZ LANE    entries, exits, take-profit and stops, ALWAYS at Blitz's fixed size (30% margin at 20x, owner rule Dec 11: never tested,
              raced, proposed or changed). These are the Blitz Lab arms (rm/blitz.py). They NEVER promote themselves: a winner is shown to
              the owner under "Needs you" as a notice; the owner decides, and the switch is a reviewed change.
RECORDS       not contestants: 'active' is the one Arbiter's own paper record (its calls traded on paper), 'blitz' is Blitz's paper account
              (the real account copies it). They never promote, never retire, never restart.
Anything else (strategies, sizing rules) is retired with its records kept (R['parked'] / the archive)."""

RECORDS = ("active", "blitz")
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

def arbiter_acct(R):
    """the one Arbiter's paper record (its calls traded on paper; the Active Arbiter v2's account). None until it exists."""
    return (((R or {}).get("chal") or {}).get("active") or {}).get("acct")
