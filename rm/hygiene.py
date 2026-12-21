"""HYGIENE (owner, Dec 22: "any stuck residual data unneeded clean it"): once per run, saved keys that no code reads any more leave the state, and retired accounts keep only
their summary (their full trade lists are in the permanent archive 'parked' first). Nothing that is read anywhere is touched (rm/test_approved.py checks that)."""
DEAD_R = ("excess", "attrib", "headsNote", "tideNow", "contestantReview", "tradePatterns", "trendAcc", "trendAccFor")
DEAD_MEM = ("portfolio", "regimeVotes")

def clean(mem, now_iso, log=print):
    R = mem.get("referee") or {}; gone = [k for k in DEAD_R if R.pop(k, None) is not None] + [k for k in DEAD_MEM if mem.pop(k, None) is not None]
    full = {k: v for k, v in (R.get("parked") or {}).items() if isinstance(v, dict) and v.get("closed") and "-auto-" not in k and str(v.get("parkedAt") or "9")[:10] < _days_ago(now_iso, 7)}
    if full:
        from . import archive
        archive.keep("parked", [{"name": k, **v} for k, v in full.items()])
        for k, v in full.items(): R["parked"][k] = {"parkedAt": v.get("parkedAt"), "why": v.get("why"), "start": v.get("start"), "equity": v.get("equity"), "closedN": len(v["closed"]), "archived": now_iso}
    if gone or full: log(f"hygiene: removed unused {gone}; {len(full)} retired accounts moved to the archive")
    return gone, list(full)

def _days_ago(now_iso, n):
    import datetime as dt
    try: return (dt.datetime.strptime(str(now_iso)[:10], "%Y-%m-%d") - dt.timedelta(days=n)).strftime("%Y-%m-%d")
    except Exception: return "0"
