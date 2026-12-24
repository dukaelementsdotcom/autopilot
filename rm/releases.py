"""CHANGES GO LIVE AT THE NEXT HOURLY RUN (owner, Dec 16 and Dec 20: replaces the weekly Monday release).

Every change to the Arbiter that the owner approves (a data-family layer, removing a layer, a contestant promotion) is applied by the next hourly
run; an approval that was queued under the old weekly rule is applied at the next run too. A Decline / Reverse is applied the same way. Not
listed here: automatic hourly learning (stack weights, recal, the live margin adjustments, side records) and reviewed code changes (they go live
when merged). Each applied change gets its OWN BEFORE / AFTER record around its go-live hour, over 7 days on either side: Grade-A calls per day
by side, the Arbiter record's and Blitz's trades per day and result per trade, and how often graded calls hit vs what the odds predicted.
Two changes that go live within 7 days of each other say so and are judged together (one check, 7 days after the later one).
TRADE-COUNT RULE (owner): no change may lower Grade-A calls per day unless it earns more per day. Each change is tested for it before it
can be approved (add-on test, promotion rule); after 7 days it is checked again on live data, and a change that broke it is shown under
"Needs you" (a notice: undoing it is the owner's call, with the Reverse button)."""
import time, numpy as np

H = 3600; DAY = 86400
WINDOW = 7 * DAY

def _now(): return time.time()

def state(R):
    return R.setdefault("releases", {"batches": [], "queued": {}})

def next_release(t=None):
    return "the next hourly run"

def tick(R, t=None):
    """START of every hourly run: carry the queue over (re-built by the approval paths during the run, so a declined, expired or
    no-longer-valid change drops off); drop the old weekly-window markers"""
    S = state(R)
    for k in ("openNow", "openWeek", "lastWeek", "current"): S.pop(k, None)
    S["prevQueued"] = S.get("queued") or {}; S["queued"] = {}
    return S

def window_open(R, t=None):
    """always open: an approval goes live at the next hourly run (kept so the readers' calls still work)"""
    return True

def was_queued(R, key):
    """approved and waiting (an approval does not expire while it waits)"""
    S = state(R); return key in (S.get("prevQueued") or {}) or key in (S.get("queued") or {})

def queue(R, key, what):
    """an approved change waiting for the next run"""
    S = state(R); since = ((S.get("prevQueued") or {}).get(key) or {}).get("since") or time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    S["queued"][key] = {"since": since, "what": what}

def note(R, key, what, t=None):
    """an approved change that goes live now: its own record, with its BEFORE numbers. Another change within 7 days of it (before or after)
    is named on both records and they are judged together."""
    t = _now() if t is None else t; S = state(R); t0 = int(t // H * H)
    S["queued"].pop(key, None); (S.get("prevQueued") or {}).pop(key, None)
    try: bf = metrics(R, t0 - WINDOW, t0)
    except Exception: bf = {}                                          # a missing record never blocks the change itself
    b = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(t0)), "t": t0, "changes": [{"key": key, "what": what}], "before": bf}
    for o in S["batches"]:
        if "after" not in o and abs(o["t"] - t0) < WINDOW:
            o.setdefault("together", []).append(b["at"]); b.setdefault("together", []).append(o["at"])
    S["batches"].append(b); S["batches"] = S["batches"][-26:]

def finish(R, t=None, stale=False):
    """END of the hourly run (always, even after an error): fill the AFTER records that are due (a group of changes within 7 days of each
    other, 7 days after the LAST of them, judged together on one record: the earliest one)"""
    t = _now() if t is None else t; S = state(R); B = S["batches"]
    for b in B:
        if "after" in b: continue
        grp, more = [b], True                                              # Dec 24 (Dec 21 review): the whole chain A-B-C, not only direct pairs
        while more:
            ats = {o["at"] for o in grp} | {a for o in grp for a in (o.get("together") or [])}
            add = [o for o in B if "after" not in o and o not in grp and (o["at"] in ats or ats & set(o.get("together") or []))]
            grp += add; more = bool(add)
        last = max(o["t"] for o in grp)
        if t < last + WINDOW: continue
        first = min(grp, key=lambda o: o["t"])
        try: af = metrics(R, last, last + WINDOW)
        except Exception: af = {}
        for o in grp:
            o["after"] = af
            if o is first: o["countRule"] = count_rule({"before": first.get("before"), "after": af})
            else: o["judgedWith"] = first["at"]
    return S

def count_rule(b):
    """did the batch keep the trade-count rule? Neither the Arbiter's Grade-A calls a day nor its record's trades a day may fall,
    unless the record's result a day went up"""
    bf, af = b.get("before") or {}, b.get("after") or {}
    ca, cb = sum((bf.get("aCallsPerDay") or {}).values()), sum((af.get("aCallsPerDay") or {}).values())
    ta, tb = (bf.get("arbiter") or {}).get("tradesPerDay") or 0.0, (af.get("arbiter") or {}).get("tradesPerDay") or 0.0
    ea, eb = (bf.get("arbiter") or {}).get("usdPerDay") or 0.0, (af.get("arbiter") or {}).get("usdPerDay") or 0.0
    ok = (cb >= ca and tb >= ta) or eb > ea
    return {"ok": bool(ok), "callsBefore": round(ca, 2), "callsAfter": round(cb, 2), "tradesBefore": ta, "tradesAfter": tb, "usdPerDayBefore": ea, "usdPerDayAfter": eb}

def _acct(A, t0, t1):
    cl = [x for x in (A or {}).get("closed") or [] if t0 <= (x.get("t") or 0) < t1]
    n = len(cl); usd = sum(float(x.get("usd") or 0) for x in cl); days = (t1 - t0) / DAY
    return {"trades": n, "tradesPerDay": round(n / days, 2), "usdPerDay": round(usd / days, 2), "perTrade": round(usd / n, 2) if n else None,
            "won": round(100 * sum(1 for x in cl if (x.get("usd") or 0) > 0) / n) if n else None}

def metrics(R, t0, t1):
    """the before/after record of one week"""
    from . import integrity as IG, lanes as LN
    try: L = [x for x in IG._scored(R) if t0 <= x["t"] < t1]
    except Exception: L = []
    L += [x for x in R.get("ledger") or [] if x.get("y") is None and t0 <= x["t"] < t1]
    days = (t1 - t0) / DAY; out = {"from": time.strftime("%Y-%m-%d", time.gmtime(t0)), "to": time.strftime("%Y-%m-%d", time.gmtime(t1))}
    ch = lambda x: ((x.get("cp") or {}).get("champion") or {})          # the Arbiter's OWN grade and odds, as recorded at the time
    out["aCallsPerDay"] = {s: round(sum(1 for x in L if x["side"] == s and ch(x).get("g") in ("A", "S")) / days, 2) for s in ("long", "short")}
    g = [x for x in L if ch(x).get("g") and ch(x).get("p") is not None and x.get("y") is not None]
    if g:                                                              # graded calls scored so far (the newest 48 h are not scored yet)
        out["hit"] = round(float(np.mean([x["y"] for x in g])), 3); out["predicted"] = round(float(np.mean([ch(x)["p"] for x in g])), 3); out["graded"] = len(g)
    out["arbiter"] = _acct(LN.arbiter_acct(R), t0, t1)
    out["blitz"] = _acct((((R.get("chal") or {}).get("blitz") or {}).get("acct")), t0, t1)
    return out
