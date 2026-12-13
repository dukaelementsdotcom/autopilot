"""Owner decision card 'bbar:raise' (handover: the v2 'B bar' does not really rise when calls hit less than they predicted).
Blitz's entry bar (grade B) is the LOWER of two: the ladder's B (break-even + half the margin) and the relaxed bar (break-even + the +-8 pt two-way
adjustment, referee._cands). When half the margin is below the adjustment, the adjustment never binds. This module only SHOWS that problem with today's
numbers and RECORDS the owner's Approve (R['bbarChange'], receipt, same rules as rm/voters.py apply_approvals). It changes no trading behaviour: the fix is
built afterwards in a separately reviewed change and goes live at a Monday release. The fix would apply only to a side where the adjustment is bigger than half
the margin; it does not raise the bar of a side that has no such problem."""
import time
import numpy as np

KEY = "bbar:raise"
WAIT_MONDAY = "waiting for Monday's release"
WITHDRAWN = "withdrawn by your Decline"
APPROVAL_DAYS_ = 14
H = 3600

def _age_days_(at):
    from .layers import _age_days
    return _age_days(at)

def sides(R):
    """per side: margin, live adjustment, proven now, ladder add-on (half the margin the ladder really uses), relaxed add-on (the adjustment), the add-on the bar has
    today, and the add-on the fix would give (only where the adjustment is bigger than half the margin). 'problem' = that is the case."""
    from .referee import V2_MIN_MARGIN, V2_PROVEN_FACTOR
    reg = R.get("regimeNow"); out = {}
    for s in ("long", "short"):
        sd = (R.get("model") or {}).get(s) or {}
        if sd.get("margin") is None: continue
        adj = float((((R.get("adapt2") or {}).get(s)) or {}).get("marginAdj", 0.0))
        proven = bool(((((R.get("regimeOverride") or {}).get(s) or {}).get(reg) or {}).get("live")) or (((R.get("override") or {}).get(s) or {}).get("live") is True))
        mg = max(V2_MIN_MARGIN, max(0.0, float(sd["margin"]) + adj) * (V2_PROVEN_FACTOR if proven else 1.0))
        prob = adj > mg / 2 + 1e-9
        out[s] = {"margin": float(sd["margin"]), "adj": adj, "proven": proven, "ladder": mg / 2, "relaxed": max(0.0, adj),
                  "now": min(mg / 2, max(0.0, adj)), "fix": adj if prob else min(mg / 2, max(0.0, adj)), "problem": prob}
    return out

def problem(R):
    return any(v["problem"] for v in sides(R).values())

def effect(R):
    """today's Blitz entries vs the fixed bar on the recent scored calls (those adapt2 judges: recalibrated odds, one per coin, side and 6 hours), for the sides
    with the problem. 'dropped' are the calls the fixed bar would not take."""
    from .referee import IG_recal, _lprob
    S = sides(R); led = (R.get("ledger") or [])[-3000:]; seen = set(); rows = []
    for x in led:
        if x.get("y") is None or x.get("ret") is None or x.get("unf") or x.get("side") not in S: continue
        p = IG_recal(R, x["side"], _lprob(R, x), fast=True); k = (x["coin"], x["side"], x["t"] // (6 * H))
        if k in seen: continue
        seen.add(k); rows.append((x, p))
    days = max(1.0, ((led[-1]["t"] - led[0]["t"]) / 86400.0) if len(led) > 1 else 1.0)
    acct = (((R.get("chal") or {}).get("blitz") or {}).get("acct")) or {}; cl = [c for c in (acct.get("closed") or []) if isinstance(c.get("t"), (int, float))]
    tpd = (len(cl) / max(1.0, (max(c["t"] for c in cl) - min(c["t"] for c in cl)) / 86400.0 + 1.0)) if len(cl) > 1 else None
    out = {"days": round(days, 1), "blitzTradesPerDay": None if tpd is None else round(tpd, 1), "sides": {}}
    st = lambda sel: {"n": len(sel), "win": round(float(np.mean([x["y"] for x, p in sel])), 3) if sel else None,
                      "ret": round(float(np.mean([x["ret"] for x, p in sel])) * 100, 2) if sel else None}
    cand = 0; drop_n = 0
    for s, v in S.items():
        cur, keep = [], []
        for x, p in rows:
            if x["side"] != s or int(x.get("nfor") or 0) < 2: continue
            ag = int(x.get("nag") or 0); be = x["be"]
            if (p >= be + v["ladder"] and ag <= 2) or (p >= be + v["relaxed"] and ag <= 1): cur.append((x, p))
            if p >= be + (max(v["ladder"], v["fix"]) if v["problem"] else v["ladder"]) and ag <= 2 or (not v["problem"] and p >= be + v["relaxed"] and ag <= 1): keep.append((x, p))
        kid = {id(x) for x, p in keep}; drop = [r for r in cur if id(r[0]) not in kid]
        cand += len(cur); drop_n += len(drop)
        out["sides"][s] = {"problem": v["problem"], "now": st(cur), "kept": st([r for r in cur if id(r[0]) in kid]), "dropped": st(drop), "droppedPerDay": round(len(drop) / days, 2)}
    out["callsPerDay"] = round(cand / days, 1)
    out["tradesFewerPerDay"] = round(drop_n / days * (tpd / (cand / days)), 2) if tpd and cand else None     # Blitz takes only a share of the graded calls
    return out

def update(R, log=print):
    """hourly (called from voters.build): record decisions, then refresh today's numbers into R['bbar'] (plain types only)"""
    apply_approvals(R, log)
    B = R.setdefault("bbar", {})
    if problem(R):
        try: B["effect"] = effect(R); B.pop("error", None)
        except Exception as e: B["effect"] = None; B["error"] = str(e)[:100]
        B["sides"] = sides(R); B["at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    else: B.pop("effect", None)

def open_card(R):
    """True while the card is proposed: the problem exists, not declined in the last 14 days, not already approved (recorded)"""
    from .truth import _recent
    ch = R.get("bbarChange")
    if isinstance(ch, dict) and ch.get("state") == WAIT_MONDAY: return False
    return problem(R) and not _recent(((R.get("bbar") or {}).get("declined") or {}).get(KEY))

def card_text(R):
    S = sides(R); E = (R.get("bbar") or {}).get("effect") or {}
    pt = lambda v: f"{v * 100:.1f} points"
    parts = ["Blitz's entry bar (the 'B bar') does not rise as much as it should when calls hit less often than predicted. It is the lower of two bars: break-even plus half the safety margin, "
             "or break-even plus the live adjustment. When half the margin is smaller than the adjustment, the adjustment never takes effect."]
    for s, v in S.items():
        if v["problem"]:
            parts.append(f"Today, {s}s: the live adjustment is +{pt(v['adj'])} but half the margin is only {pt(v['ladder'])}{' (this side has a proven record, so its margin is halved)' if v['proven'] else ''}, "
                         f"so the bar sits at break-even +{pt(v['now'])} instead of +{pt(v['fix'])}.")
    ok = [s for s, v in S.items() if not v["problem"]]
    if ok: parts.append(f"The fix would apply only where the adjustment is bigger than half the margin ({', '.join(s + 's' for s, v in S.items() if v['problem'])} today); it does not raise the {' / '.join(ok)} bar.")
    bits = []
    for s, v in (E.get("sides") or {}).items():
        if not v.get("problem"): continue
        d, k = v["dropped"], v["kept"]
        bits.append(f"{s}s: of {v['now']['n']} recent graded calls (last {E.get('days')} days) it would skip {d['n']}"
                    + (f" (they won {d['win']:.0%}, average {d['ret']:+.2f}%)" if d["n"] else "")
                    + (f" and keep {k['n']} (won {k['win']:.0%}, average {k['ret']:+.2f}%)" if k["n"] else ""))
    if bits:
        parts.append("What the fix would do to Blitz's entries: " + "; ".join(bits) + ".")
        if E.get("tradesFewerPerDay") is not None:
            parts.append(f"That is about {E['tradesFewerPerDay']} fewer Blitz trades a day (Blitz takes about {E['blitzTradesPerDay']} a day now); it only skips calls, it never adds trades.")
    else: parts.append("The effect on Blitz's entries is worked out at the next hourly run.")
    parts.append("Approve only records your decision (nothing changes now). The fix is built afterwards in a separately reviewed change and goes live at a Monday release. The size (30% margin at 20x) is untouched.")
    return " ".join(parts)

def apply_approvals(R, log=print):
    """Approve on 'bbar:raise' = recorded with a receipt in R['bbarChange'] = {approvedAt, state: waiting for Monday's release}. Same rules as
    voters.apply_approvals: used once, 14-day life, a Decline withdraws it, newest decision wins, only while the card is proposed. Nothing reads R['bbarChange']."""
    from . import challengers as CH
    ok, no = CH._owner_decisions(); used = R.setdefault("approvalsUsed", []); B = R.setdefault("bbar", {})
    at_ok, at_no = ok.get(KEY), no.get(KEY)
    if at_ok and f"{KEY}|{at_ok}" not in used:
        def final(outcome): CH._receipt(R, KEY, at_ok, outcome); used.append(f"{KEY}|{at_ok}"); del used[:-200]
        if (at_no or "") >= at_ok: final(f"withdrawn: you declined it at {at_no}")
        elif _age_days_(at_ok) > APPROVAL_DAYS_: final(f"expired: not applied within {APPROVAL_DAYS_} days (approve it again if you still want it)")
        elif not problem(R) or ((R.get("bbarChange") or {}).get("state") == WAIT_MONDAY and (R["bbarChange"].get("approvedAt") or "") >= at_ok):
            final("not applied: that card is no longer proposed (no side has the problem now, or it was already decided); approve it again if it comes back")
        else:
            R["bbarChange"] = {"approvedAt": at_ok, "state": WAIT_MONDAY}
            final(f"{WAIT_MONDAY}: raise the B bar where the adjustment is bigger than half the margin; built in a separately reviewed change, nothing in the brain changes before that")
            log(f"bbar: {KEY} approved at {at_ok}: {WAIT_MONDAY}")
    ch = R.get("bbarChange")
    if isinstance(ch, dict) and ch.get("state") == WAIT_MONDAY and (at_no or "") >= ch.get("approvedAt", ""): ch["state"] = WITHDRAWN
    if at_no and at_no > (B.setdefault("declined", {}).get(KEY) or ""): B["declined"][KEY] = at_no
