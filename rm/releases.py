"""WEEKLY TIMED RELEASES (phase E f; owner, Dec 13 00:48: "timed releases instead of a freeze").

Every change to the Arbiter that the owner approves (a data-family layer, removing a layer, a contestant promotion) waits for ONE batch a
week: the first hourly run at or after Monday 06:00 UTC (a missed Monday catches up on the next run). Not batched: automatic hourly
learning (stack weights, recal, the live margin adjustments, side records) and reviewed code changes (they go live when merged). Approvals pressed during the week are shown as "queued for the release"; nothing
changes the Arbiter between releases. Each batch gets a BEFORE / AFTER record over the 7 days on either side: Grade-A calls per day by side,
the Arbiter record's and Blitz's trades per day and result per trade, and how often graded calls hit vs what the odds predicted.
TRADE-COUNT RULE (owner): no change may lower Grade-A calls per day unless it earns more per day. Each change is tested for it before it
can be approved (add-on test, promotion rule); the batch's AFTER record checks it again on live data, and a batch that broke it is shown
under "Needs you" (a notice: undoing it is the owner's call, in a reviewed change)."""
import time, datetime as dt, numpy as np

H = 3600; DAY = 86400
WEEKDAY, HOUR = 0, 6            # Monday 06:00 UTC
WINDOW = 7 * DAY

def _now(): return time.time()

def state(R):
    return R.setdefault("releases", {"batches": [], "queued": {}, "lastWeek": _week(_now())})      # audit: the first release is the NEXT Monday

def _week(t): y, w, _ = dt.datetime.fromtimestamp(t, dt.timezone.utc).isocalendar(); return f"{y}-W{w:02d}"

def next_release(t=None):
    t = _now() if t is None else t; d = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    cand = (d - dt.timedelta(days=d.weekday())).replace(hour=HOUR, minute=0, second=0, microsecond=0)
    if cand.timestamp() <= t: cand += dt.timedelta(days=7)
    return cand.strftime("%Y-%m-%d %H:%M UTC")

def _hour(t): return int(t // H)

def _due(t, last):
    """the release is due from Monday 06:00 UTC until it has run that ISO week (a missed Monday catches up on the next run)"""
    d = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    return (d.weekday() > WEEKDAY or d.hour >= HOUR) and last != _week(t)

def tick(R, t=None):
    """START of every hourly run: open the window when the release is due (it then closes at the end of this run, changes or not),
    close a window left open by a run that failed, and carry the queue over (re-built by the approval paths during the run, so a
    declined, expired or no-longer-valid change drops off)"""
    t = _now() if t is None else t; S = state(R)
    if S.get("openNow") is not None and S["openNow"] != _hour(t): finish(R, t, stale=True)
    S["prevQueued"] = S.get("queued") or {}; S["queued"] = {}
    if _due(t, S.get("lastWeek")): S["openNow"] = _hour(t); S["openWeek"] = _week(t)
    return S

def window_open(R, t=None):
    """True only during the weekly release run (opened by tick at the start of that run)"""
    S = state(R)
    return S.get("openNow") is not None                               # review: open for the WHOLE run, even when it crosses an hour boundary

def was_queued(R, key):
    """approved and waiting for the release: an approval does not expire while it waits"""
    S = state(R); return key in (S.get("prevQueued") or {}) or key in (S.get("queued") or {})

def queue(R, key, what):
    """an approved change waiting for the release"""
    S = state(R); since = ((S.get("prevQueued") or {}).get(key) or {}).get("since") or time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    S["queued"][key] = {"since": since, "what": what}

def note(R, key, what):
    """an approved change applied in this release"""
    S = state(R); S.setdefault("current", []).append({"key": key, "what": what}); S["queued"].pop(key, None); (S.get("prevQueued") or {}).pop(key, None)

def finish(R, t=None, stale=False):
    """END of the hourly run (always, even after an error): close the window and record the batch (with its BEFORE record);
    fill the AFTER records that are due"""
    t = _now() if t is None else t; S = state(R)
    if S.get("openNow") is not None:
        t_open = S.pop("openNow") * H; S["lastWeek"] = S.pop("openWeek", None) or _week(t_open); ch = S.pop("current", [])
        for k, v in (S.get("prevQueued") or {}).items():               # approvals not reached in this release run (one promotion per run) stay queued
            if k not in S["queued"] and k not in {c["key"] for c in ch}: S["queued"][k] = v
        if ch: S["batches"].append({"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(t_open)), "t": int(t_open), "changes": ch, "before": metrics(R, t_open - WINDOW, t_open)})
        S["batches"] = S["batches"][-26:]
    for b in S["batches"]:
        if "after" not in b and t >= b["t"] + WINDOW:
            b["after"] = metrics(R, b["t"], b["t"] + WINDOW); b["countRule"] = count_rule(b)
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
