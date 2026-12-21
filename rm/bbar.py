"""Owner decision card 'bbar:raise' (handover: the v2 'B bar' does not really rise when calls hit less than they predicted).
Blitz's entry bar (grade B) is the LOWER of two: the ladder's B (break-even + half the margin) and the relaxed bar (break-even + the +-8 pt two-way
adjustment, referee._cands). When half the margin is below the adjustment, the adjustment never binds. This module SHOWS that problem with today's
numbers and applies the owner's STANDING approval (R['bbarChange'], receipt). His newest Approve (not followed by a Decline) goes live at the next
hourly run and stays on, with no expiry, until he Declines; it does not matter whether any side has the problem at that moment (the flag simply changes
nothing then), and R['approvalsUsed'] never blocks it. Trading changes ONLY while the approval is live (flag raise_on, read in referee._b_bar_add): OFF by
default. The fix applies only to a side where the adjustment is bigger than half the margin; it does not raise the bar of a side without that problem."""
import os, time
import numpy as np

KEY = "bbar:raise"
PENDING = "approved, going live at this run"
OLD_PENDING = "waiting for Monday's release"          # an older saved state (weekly release, replaced Dec 20): still accepted
PENDING_STATES = (PENDING, OLD_PENDING)
WITHDRAWN = "withdrawn by your Decline"
LIVE = "live since"
H = 3600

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

_CACHE = {"fn": None, "key": None, "val": ({}, {})}

def _decisions():
    """challengers._owner_decisions(), re-read only when approvals.json changes (raise_on is called many times per run). Not cached when the file cannot be
    stat'ed; _owner_decisions itself returns ({}, {}) on a read error, which then simply means 'no Decline seen' (the recorded decline still counts)."""
    from . import challengers as CH
    fn = CH._owner_decisions
    try:
        stt = os.stat(os.path.join(os.path.dirname(CH.__file__), "approvals.json")); key = (stt.st_mtime_ns, stt.st_size)
    except Exception: return fn()
    if _CACHE["fn"] is fn and _CACHE["key"] == key: return _CACHE["val"]
    val = fn(); _CACHE.update(fn=fn, key=key, val=val); return val

def _declined_now(R, ch):
    """True when the owner's newest Decline (approvals.json, or the one recorded in R['bbar']['declined']) is not older than this approval"""
    at = ch.get("approvedAt") or ""
    no = _decisions()[1].get(KEY); rec = ((R.get("bbar") or {}).get("declined") or {}).get(KEY)
    return bool((no and no >= at) or (rec and rec >= at))

def raise_on(R):
    """THE FLAG. True only while the owner's approval is live (R['bbarChange']['state'] starts with 'live since') AND no Decline for it is newer than (or as new
    as) the approval, in approvals.json or in R['bbar']['declined']: a Decline switches the fix off in the same run, before update() has rewritten the state.
    Missing, withdrawn, old, odd or any error = OFF. Read in exactly one place: referee._b_bar_add (the grade-B bar of the Active Arbiter v2 / Blitz)."""
    try:
        ch = R.get("bbarChange") if isinstance(R, dict) else None
        return isinstance(ch, dict) and _live_state(ch.get("state")) and not _declined_now(R, ch)
    except Exception: return False

def on_card(R):
    """True while the approval is live or pending and not declined: the dashboard then shows a small card with only a Decline button (same key)"""
    try:
        ch = R.get("bbarChange")
        return _active(ch) and not _declined_now(R, ch)
    except Exception: return False

def on_card_text(R):
    ch = R.get("bbarChange") or {}; S = sides(R); pr = [s + "s" for s, v in S.items() if v["problem"]]
    st = ch.get("state") if _live_state(ch.get("state")) else "approved, goes live at the next hourly run"
    return (f"B-bar fix is ON ({st}). It raises Blitz's B bar only on a side where the live adjustment is bigger than half the margin; today: "
            + (", ".join(pr) if pr else "no side, so it changes nothing") + ". Press Decline to switch it off.")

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
    try: go_live(R, log)
    except Exception as e: log(f"bbar: go live failed: {str(e)[:100]}")
    B = R.setdefault("bbar", {})
    if problem(R):
        try: B["effect"] = effect(R); B.pop("error", None)
        except Exception as e: B["effect"] = None; B["error"] = str(e)[:100]
        B["sides"] = sides(R); B["at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    else: B.pop("effect", None)

def _live_state(st): return isinstance(st, str) and st.startswith(LIVE)

def go_live(R, log=print):
    """the owner's standing Approve IS the gate: a recorded approval (state PENDING, or the older 'waiting for Monday's release') becomes 'live since <time>'
    with a BEFORE record of today's sides and effect, and its receipt says applied. It stays on, with no expiry, until a Decline (state 'withdrawn', flag OFF).
    The flag changes nothing on a side where the adjustment is not bigger than half the margin."""
    from . import challengers as CH
    ch = R.get("bbarChange")
    if not isinstance(ch, dict) or ch.get("state") not in PENDING_STATES: return False
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); S = sides(R)
    try: eff = effect(R)
    except Exception as e: eff = {"error": str(e)[:100]}
    now_sides = ", ".join(k + "s" for k, v in S.items() if v["problem"]) or "no side today, so nothing changes until the problem returns"
    CH._receipt(R, KEY, ch.get("approvedAt") or "", f"applied {now} (Blitz uses it from the next hourly run): standing approval, stays on until you Decline. It raises the B bar only on a side where the live adjustment is bigger than half the margin ("
                + now_sides + "); other sides, grades above B and the size (30% margin at 20x) are unchanged")
    ch.update(state=f"{LIVE} {now}", liveSince=now, before={"sides": S, "effect": eff})        # receipt first: if it fails the flag stays off
    log(f"bbar: live since {now}"); return True

def open_card(R):
    """True while the card is proposed: the problem exists, not declined in the last 14 days, and no approval is live or pending"""
    from .truth import _recent
    ch = R.get("bbarChange")
    if isinstance(ch, dict) and (ch.get("state") in PENDING_STATES or _live_state(ch.get("state"))): return False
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
    parts.append("Your Approve switches the fix on at the next hourly run and it STAYS on until you Decline. On days when no side has the problem it changes nothing. It only ever skips calls; the size (30% margin at 20x) is untouched.")
    return " ".join(parts)

def _active(ch): return isinstance(ch, dict) and (ch.get("state") in PENDING_STATES or _live_state(ch.get("state")))

def _retire(R, keep_at, text):
    """every earlier 'bbar:raise' receipt that still says applied / waiting (other than the current approval's) is rewritten, so none claims a fix that is not the live one"""
    for x in R.get("approvalLog") or []:
        if isinstance(x, dict) and x.get("name") == KEY and x.get("at") != keep_at and str(x.get("outcome") or "").startswith(("applied", "waiting")):
            x["outcome"] = text.format(at=x.get("at"))

def apply_approvals(R, log=print):
    """The owner's Approve on 'bbar:raise' is STANDING. at_ok / at_no = his newest Approve / Decline. If at_ok is newer than at_no it stands: R['bbarChange'] =
    {approvedAt, state: PENDING} and go_live() turns it into 'live since <time>' (even when no side has the problem now; no expiry; R['approvalsUsed'] is
    ignored, the key is only appended once for the other readers). Already live or pending for the same approval = nothing changes (idempotent). A Decline
    (at_no >= at_ok) withdraws it (state WITHDRAWN, receipt rewritten) and hides the card for 14 days; a later Approve goes live again."""
    from . import challengers as CH
    ok, no = CH._owner_decisions(); used = R.setdefault("approvalsUsed", []); B = R.setdefault("bbar", {})
    at_ok, at_no = ok.get(KEY), no.get(KEY)
    rec = B.setdefault("declined", {}).get(KEY)
    if rec and rec > (at_no or ""): at_no = rec                       # a recorded Decline counts even if its line later disappears from approvals.json
    ch = R.get("bbarChange")
    if at_ok and at_ok > (at_no or ""):
        if not (_active(ch) and (ch.get("approvedAt") or "") == at_ok):
            R["bbarChange"] = {"approvedAt": at_ok, "state": PENDING}
            CH._receipt(R, KEY, at_ok, "waiting, going live at this run: standing approval, raises the B bar where the adjustment is bigger than half the margin")
            _retire(R, at_ok, "replaced by your newer Approve at " + at_ok)
            log(f"bbar: {KEY} approved at {at_ok}: {PENDING}")
        if f"{KEY}|{at_ok}" not in used: used.append(f"{KEY}|{at_ok}"); del used[:-200]
    elif at_no and at_no >= (at_ok or ""):
        if _active(ch):
            was = ch.get("state"); ch["state"] = WITHDRAWN; ch["withdrawnAt"] = at_no
            CH._receipt(R, KEY, ch.get("approvedAt") or "", f"withdrawn: you declined it at {at_no}; the fix is off (it was {was})")
            _retire(R, ch.get("approvedAt") or "", f"withdrawn: you declined it at {at_no}; the fix is off")
        elif at_ok:
            old = next((x for x in R.get("approvalLog") or [] if x.get("name") == KEY and x.get("at") == at_ok), None)
            if not old or not str(old.get("outcome") or "").startswith("withdrawn"):
                CH._receipt(R, KEY, at_ok, f"withdrawn: you declined it at {at_no}")
            _retire(R, at_ok, f"withdrawn: you declined it at {at_no}; the fix is off")
    if at_no and at_no > (B["declined"].get(KEY) or ""): B["declined"][KEY] = at_no
