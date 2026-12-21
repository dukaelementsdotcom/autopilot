"""ONE KILL SWITCH (owner, Dec 21: "there should only be one kill switch ... the Needs-you buttons must work").
Several things can STOP trading (they guard different accounts), but they are ONE switch to the owner:
  * Arbiter paper record: its live hit rate fell far below the odds (A['paused'], clears when the brain is retrained), or its account fell too far (A['killed'])
  * the REAL account fell to half of the money put in (X['paused'])
ONE Needs-you card (key 'kill:resume', button Resume) lists everything that is stopped. One press restarts all of it:
  * the real copy reads the press on its next 5-minute run (rm/realcopy.py via resume_at)
  * the Arbiter's paper record reads it at the next hourly run (apply_resume, called from referee.step before the kill test); after a resume only
    trades entered since then count for the hit-rate test (A['killFrom']), so the old brain's trades cannot re-trip it at once
The old name 'real:resume' still counts (older buttons / receipts). Nothing here opens a trade; it only lifts a stop the owner asked to lift."""
import time
KEY = "kill:resume"; NAMES = (KEY, "real:resume")

def resume_at(names=NAMES):
    """the owner's newest Resume press ('YYYY-MM-DD HH:MM', '' if none). The REAL copy also honours the old 'real:resume'; the PAPER record only the new
    'kill:resume' button (Dec 21: an old real-account press made before the paper stop had a card must not lift it retroactively)"""
    try:
        from .challengers import _owner_decisions
        yes, _ = _owner_decisions(); return max([(yes.get(n) or "")[:16] for n in names] or [""])
    except Exception: return ""

def paper(R):
    """(text, since) for the Arbiter's paper record when it is stopped, else None"""
    from . import lanes as LN
    A = LN.arbiter_acct(R) or {}
    if A.get("killed"): return (f"Arbiter paper account: {A.get('paused') or 'kill switch tripped'}", str((A["killed"] or {}).get("at") or "")[:16])
    if A.get("paused"): return (f"Arbiter paper account: {A['paused']}", str(A.get("pausedAt") or str(A["paused"])[:16])[:16])
    return None

def stops(R):
    """every stop in force: [{who, text, since}]"""
    out = []; p = paper(R)
    if p: out.append({"who": "paper", "text": p[0], "since": p[1]})
    X = R.get("real") or {}
    if X.get("paused"): out.append({"who": "real", "text": f"REAL account: {X['paused']}", "since": str(X.get("pausedAt") or "")[:16]})
    return out

def card_text(R):
    s = stops(R)
    at = resume_at(); pressed = bool(at and any(at > (x["since"] or "9") for x in s))
    return ("Kill switch: trading is stopped. " + " | ".join(x["text"] for x in s) + (f" RESUME PRESSED {at} UTC: the real account restarts within 5 minutes, the paper record at the next hourly run." if pressed else
            " Resume = everything that is stopped restarts (the real account within 5 minutes, the paper record at the next hourly run)."))

def apply_resume(R, A, now_iso, log=print):
    """called once per hourly run before the paper kill test: lift the paper stop if the owner pressed Resume after it began"""
    if not (A.get("killed") or A.get("paused")): return False
    p = paper(R); at = resume_at((KEY,))
    if not p or not at or at <= (p[1] or "9"): return False
    was = A.get("paused"); A["paused"] = None; A["pausedAt"] = None; A["killFrom"] = time.time()
    if A.get("killed"): A.pop("killed", None); A["peakReset"] = A.get("equity", A.get("cash")); A["peakResetT"] = int(time.time())     # the drawdown is measured from now, or the old peak would re-trip it at once
    R.setdefault("approvalLog", []).append({"name": KEY, "at": at, "outcome": f"applied {now_iso}: paper record restarted (was: {str(was)[:120]})", "checked": now_iso})
    R["approvalLog"] = R["approvalLog"][-40:]
    log(f"kill switch: Resume pressed {at}; paper record restarted"); return True
