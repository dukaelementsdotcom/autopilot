"""DECISION WATCHDOG (owner, Dec 13: "make sure the Approve buttons and every decision I make really go through and don't miss like last time").

A decision travels: dashboard button -> GitHub issue -> 'owner decision' workflow -> rm/approvals.json -> a reader in the code -> a receipt
(R['approvalLog']) or the reader's own marker. This module checks the whole chain every hourly run, independent of the readers:
  * every Approve / Decline in approvals.json gets a plain state: applied / queued for the next hourly run / reversed / waiting + why / withdrawn /
    expired / declined / not picked up
  * an Approve with no receipt and no reader marker after ACK_HOURS is a PROBLEM (red health check + a Needs-you line)
  * an Approve the reader ignores (a lab / arbiter / after-shock card that was no longer open when the decision arrived) is a PROBLEM
  * the GitHub side (best effort, needs a token): an approve:/decline: issue still open after 30 minutes, or a failed 'owner decision' run
    that recorded nothing, is a PROBLEM
Results: R['decisions'] = {at, list, problems, github}. Nothing here changes trading."""
import json, os, time, calendar
from . import challengers as CH

ACK_HOURS = 2
ISSUE_MIN = 30
CLOSED_MIN = 60                 # a run reads the decision file it started with: a button pressed while it ran is recorded, only not in ITS copy (Dec 23: "it was lost" was shown for a Reverse that was safe)
PATH = lambda: os.path.join(os.path.dirname(__file__), "approvals.json")
READERS = {"lab": "labPending", "arbiter": "arbiterPending", "aftershock": "aftershockPending", "calm": "calmPending", "fluid": "fluidPending", "impulse": "impulsePending"}

def _epoch(at):
    try: return calendar.timegm(time.strptime(str(at)[:16], "%Y-%m-%d %H:%M"))
    except Exception: return None

def entries():
    """every recorded decision, oldest first: {kind, name, at, issue}"""
    try:
        d = json.load(open(PATH()))
        out = [{"kind": k, "name": str(x.get("name")), "at": str(x.get("at") or ""), "issue": x.get("issue")} for k in ("approve", "decline") for x in (d.get(k) or []) if isinstance(x, dict) and x.get("name")]
    except Exception: return []
    return sorted(out, key=lambda e: (e["at"], e["kind"]))

def _receipt(R, name, at):
    for x in R.get("approvalLog") or []:
        if isinstance(x, dict) and x.get("name") == name and x.get("at") == at: return x
    return None

def _classify(outcome):
    o = str(outcome or "").lower()
    if o.startswith("applied") or o.startswith("nothing to change") or o.startswith("redirected"): return "applied"
    if o.startswith("approved: queued"): return "queued"
    if o.startswith("reversed"): return "reversed"
    if o.startswith("not reversed"): return "not reversed"
    if o.startswith("withdrawn"): return "withdrawn"
    if o.startswith("expired"): return "expired"
    if o.startswith(("waiting", "approved, waiting")): return "waiting"
    return "held"

def _state(R, e, now, later_decline, newer=None):
    """(state, detail, problem or None) for one decision"""
    name, at, kind = e["name"], e["at"], e["kind"]; age_h = (now - (_epoch(at) or now)) / 3600
    if kind == "decline":
        return "declined", "recorded; the card is hidden (14 days) and the test keeps running", None
    if later_decline:
        rc = _receipt(R, name, at)
        if rc and _classify(rc.get("outcome")) in ("reversed", "not reversed"): return _classify(rc.get("outcome")), str(rc.get("outcome") or ""), None
        ch = (R.get("voterChanges") or {}).get(name.split(":")[2]) if name.startswith("voter:") and name.count(":") >= 2 else None
        if isinstance(ch, dict) and str(ch.get("state") or "").startswith("reversed"): return "reversed", ch["state"], None
        return "withdrawn", f"you declined it later ({later_decline})", None
    if newer: return "replaced", f"you pressed it again at {newer}; the code reads only the newest press", None   # review: the readers see one decision per name
    if name.startswith("voter:"):                                    # owner, Dec 13: voter re-home / remove approvals wait for their reviewed change (R['voterChanges'])
        fid = name.split(":")[2] if name.count(":") >= 2 else ""; ch = (R.get("voterChanges") or {}).get(fid) or {}; st_ = str(ch.get("state") or "")
        if ch.get("approvedAt", "") >= at and st_.startswith("live since"): return "applied", st_, None                     # Dec 22: answered by the trial at the weekly retrain (rm/approved.py)
        if ch.get("approvedAt", "") >= at and st_.startswith("tested"): return "tested, not used", st_, None
        if ch.get("approvedAt") == at or ch.get("approvedAt", "") > at: return "waiting", "approved: tried at the next weekly retrain (the brain with and without it); it stays only if the odds are as good, the number of calls holds and a call earns no less", None
    rc = _receipt(R, name, at)
    if rc:
        st = _classify(rc.get("outcome")); return st, str(rc.get("outcome") or ""), None
    if name == "bbar:raise":                                         # owner, Dec 13: live from his Approve (R['bbarChange'] 'live since ...')
        ch = R.get("bbarChange") or {}
        if ch.get("approvedAt") == at or ch.get("approvedAt", "") > at:
            if str(ch.get("state") or "").startswith("live since"): return "applied", f"applied: {ch.get('state')}", None
            if str(ch.get("state") or "").startswith("withdrawn"): return "withdrawn", "withdrawn by your Decline; the flag is off", None
            return "waiting", "recorded; goes live at the next hourly run", None
        if age_h < ACK_HOURS: return "waiting", "recorded; the next hourly run picks it up", None
    if f"{name}|{at}" in (R.get("approvalsUsed") or []): return "done", "carried out (its receipt has rotated out of the last 40)", None
    pre = name.split(":", 1)[0] if ":" in name else ""
    if pre in READERS:
        k = name.split(":", 1)[1]; pend = (R.get(READERS[pre]) or {}).get(k) or {}
        if pend.get("approved") == at: return "waiting", "approved and recorded; it is built in the next reviewed work session (live changes are never automatic)", None
        if pend.get("approved") and pend["approved"] > at: return "waiting", "a newer approval of the same card is recorded", None
        if k in (R.get(READERS[pre]) or {}):                        # card still open: this reader writes its marker later
            return "waiting", ("recorded; the weekly test re-run marks it" if pre == "arbiter" else "recorded; the next hourly run marks it"), None
        if age_h < ACK_HOURS: return "waiting", "recorded; the next hourly run picks it up", None
        return "not picked up", "the card was no longer open when your decision arrived, so the code ignored it", f"your Approve of {name} ({at} UTC) was recorded but the code ignored it: the card was no longer open (its test stopped passing, or you declined it just before). Press Approve again when the card is back, or ask Claude."
    if name in ("real:resume", "kill:resume"):
        from . import killswitch as KS
        S = KS.stops(R)
        if not S: return "applied", "nothing is stopped now", None
        if all((at[:16]) <= (x["since"] or "9") for x in S): return "done", "it belonged to an earlier stop (the open 'Resume' card is for the current one)", None
        if age_h < 1.5: return "waiting", "the real copy reads it within 5 minutes, the paper record at the next hourly run", None
        return "not picked up", "a stop is still in force after your Resume", f"your Resume ({at} UTC) was recorded but something is still stopped ({'; '.join(x['text'][:80] for x in S)}). Ask Claude."
    if age_h < ACK_HOURS: return "waiting", "recorded; the next hourly run picks it up", None
    return "not picked up", f"no receipt {age_h:.0f} hours after you pressed it", f"your Approve of {name} ({at} UTC) has no receipt {age_h:.0f} hours later: the code has not read it. Ask Claude."

def _github(now, fetch=None, ents=None):
    """best effort: issues still open / failed workflow runs. Returns (problems, note)"""
    if fetch is None:
        tok, repo = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not tok or not repo: return [], "not checked (no GitHub token in this run)"
        import urllib.request
        def fetch(path):
            rq = urllib.request.Request(f"https://api.github.com/repos/{repo}/{path}", headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
            return json.load(urllib.request.urlopen(rq, timeout=20))
    probs = []
    try:
        E_ = entries() if ents is None else ents; recorded_issue = {int(e["issue"]) for e in E_ if str(e.get("issue") or "").isdigit()}
        iso = lambda v: _epoch((v or "").replace("T", " "))
        flagged = set()
        for it in fetch("issues?state=open&per_page=100"):           # still open = the workflow did not finish (it closes every issue it handled)
            t = str(it.get("title") or "").strip()
            if t.split(":", 1)[0].lower() in ("approve", "decline") and "pull_request" not in it and it.get("author_association") == "OWNER" and it.get("number") not in recorded_issue:
                age = (now - (iso(it.get("created_at")) or now)) / 60
                if age > ISSUE_MIN: flagged.add(t); probs.append({"key": f"issue:{it.get('number')}", "text": f"your decision '{t}' (issue #{it.get('number')}) is still open {age:.0f} minutes later: the workflow did not record it. Press the button again (and close #{it.get('number')}) or ask Claude."})
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 3 * 86400))
        for it in fetch(f"issues?state=closed&since={since}&per_page=100"):   # closed as 'Recorded' but missing from approvals.json (a push that never landed)
            t = str(it.get("title") or "").strip()
            if t.split(":", 1)[0].lower() in ("approve", "decline") and "pull_request" not in it and it.get("author_association") == "OWNER" and it.get("number") not in recorded_issue \
               and now - (iso(it.get("closed_at")) or iso(it.get("created_at")) or now) > CLOSED_MIN * 60 \
               and (iso(it.get("created_at")) or 0) > now - 3 * 86400 and not any(x in str(it.get("body") or "").lower() for x in ("ignored: only the repository owner",)):
                probs.append({"key": f"issue:{it.get('number')}", "text": f"your decision '{t}' (issue #{it.get('number')}) was closed but is not in the decision file: it was lost. Press the button again or ask Claude."})
        runs = (fetch("actions/workflows/owner_decision.yml/runs?per_page=15&status=failure") or {}).get("workflow_runs") or []
        for r in runs:
            t0 = iso(r.get("created_at")) or 0
            if now - t0 > 3 * 86400: continue
            title = str(r.get("display_title") or "").strip(); kind, _, name = title.partition(":"); kind, name = kind.strip().lower(), name.strip()
            if title in flagged: continue                            # the open issue already says so
            if kind not in ("approve", "decline"): continue          # Dec 21: a failed scheduled / manual sweep has no decision title: nothing of his was lost
            if not any(e["kind"] == kind and e["name"] == name and (_epoch(e["at"]) or 0) >= t0 - 3600 for e in E_):     # 'at' is the press time (a sweep may record it later)
                probs.append({"key": f"run:{r.get('id')}", "text": f"the 'owner decision' workflow failed for '{title}' and nothing was recorded. Press the button again or ask Claude."})
        return probs, "checked"
    except Exception as ex: return [], f"could not check GitHub: {str(ex)[:80]}"

def update(R, now=None, log=print, fetch=None, ents=None):
    now = now or time.time(); ents = entries() if ents is None else ents
    last_decline = {}
    for e in ents:
        if e["kind"] == "decline": last_decline[e["name"]] = max(last_decline.get(e["name"], ""), e["at"])
    newest = {}
    for e in ents:
        if e["kind"] == "approve": newest[e["name"]] = max(newest.get(e["name"], ""), e["at"])
    lst, probs = [], []
    for e in ents:
        later = last_decline.get(e["name"]) if e["kind"] == "approve" and last_decline.get(e["name"], "") >= e["at"] else None
        nw = newest.get(e["name"]) if e["kind"] == "approve" and newest.get(e["name"], "") > e["at"] else None
        st, det, pr = _state(R, e, now, later, nw)
        if pr and now - (_epoch(e["at"]) or now) > 7 * 86400: st, det, pr = "old", "no receipt kept (receipts keep the last 40); not judged", None
        lst.append({"name": e["name"], "kind": e["kind"], "at": e["at"], "state": st, "detail": det})
        if pr: probs.append({"key": f"decision:{e['name']}|{e['at']}", "text": pr})
    gp, note = _github(now, fetch, ents)
    probs += gp
    R["decisions"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)), "list": lst[-30:], "problems": probs, "github": note}
    if probs: log(f"decisions: {len(probs)} decision(s) did not go through: " + "; ".join(p["text"][:80] for p in probs))
    return R["decisions"]
