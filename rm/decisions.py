"""DECISION WATCHDOG (owner, Dec 13: "make sure the Approve buttons and every decision I make really go through and don't miss like last time").

A decision travels: dashboard button -> GitHub issue -> 'owner decision' workflow -> rm/approvals.json -> a reader in the code -> a receipt
(R['approvalLog']) or the reader's own marker. This module checks the whole chain every hourly run, independent of the readers:
  * every Approve / Decline in approvals.json gets a plain state: applied / queued for Monday's release / waiting + why / withdrawn /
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
PATH = lambda: os.path.join(os.path.dirname(__file__), "approvals.json")
READERS = {"lab": "labPending", "arbiter": "arbiterPending", "aftershock": "aftershockPending"}

def _epoch(at):
    try: return calendar.timegm(time.strptime(str(at)[:16], "%Y-%m-%d %H:%M"))
    except Exception: return None

def entries():
    """every recorded decision, oldest first: {kind, name, at, issue}"""
    try: d = json.load(open(PATH()))
    except Exception: return []
    out = [{"kind": k, "name": x.get("name"), "at": x.get("at", ""), "issue": x.get("issue")} for k in ("approve", "decline") for x in d.get(k, []) if isinstance(x, dict) and x.get("name")]
    return sorted(out, key=lambda e: (e["at"], e["kind"]))

def _receipt(R, name, at):
    for x in R.get("approvalLog") or []:
        if isinstance(x, dict) and x.get("name") == name and x.get("at") == at: return x
    return None

def _classify(outcome):
    o = str(outcome or "").lower()
    if o.startswith("applied") or o.startswith("nothing to change") or o.startswith("redirected"): return "applied"
    if o.startswith("approved: queued"): return "queued"
    if o.startswith("withdrawn"): return "withdrawn"
    if o.startswith("expired"): return "expired"
    if o.startswith("waiting"): return "waiting"
    return "held"

def _state(R, e, now, later_decline):
    """(state, detail, problem or None) for one decision"""
    name, at, kind = e["name"], e["at"], e["kind"]; age_h = (now - (_epoch(at) or now)) / 3600
    if kind == "decline":
        return "declined", "recorded; the card is hidden (14 days) and the test keeps running", None
    if later_decline: return "withdrawn", f"you declined it later ({later_decline})", None
    rc = _receipt(R, name, at)
    if rc:
        st = _classify(rc.get("outcome")); return st, str(rc.get("outcome") or ""), None
    pre = name.split(":", 1)[0] if ":" in name else ""
    if pre in READERS:
        k = name.split(":", 1)[1]; pend = (R.get(READERS[pre]) or {}).get(k) or {}
        if pend.get("approved") == at: return "waiting", "approved and recorded; it is built in the next reviewed work session (live changes are never automatic)", None
        if pend.get("approved") and pend["approved"] > at: return "waiting", "a newer approval of the same card is recorded", None
        if age_h < ACK_HOURS: return "waiting", "recorded; the next hourly run picks it up", None
        return "not picked up", "the card was no longer open when your decision arrived, so the code ignored it", f"your Approve of {name} ({at} UTC) was recorded but the code ignored it: the card was no longer open (its test stopped passing). Press Approve again when the card is back, or ask Claude."
    if name == "real:resume":
        X = R.get("real") or {}
        if not X.get("paused"): return "applied", "the real account is not paused", None
        if (at[:16]) <= (X.get("pausedAt") or "9"): return "not picked up", "it is older than the pause: press Resume again", f"your Resume ({at} UTC) is older than the current pause, so it does not count: press Resume again."
        if age_h < 0.5: return "waiting", "the real copy reads it on its next 5-minute run", None
        return "not picked up", "the real copy has not picked it up", f"your Resume ({at} UTC) was recorded but the real copy has not resumed. Check the server copy; ask Claude."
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
        known = {(e["kind"], e["name"]) for e in (entries() if ents is None else ents)}
        for it in fetch("issues?state=open&per_page=50"):
            t = str(it.get("title") or "").strip()
            if t.split(":", 1)[0].lower() in ("approve", "decline") and "pull_request" not in it:
                age = (now - (_epoch((it.get("created_at") or "").replace("T", " ")) or now)) / 60
                if age > ISSUE_MIN: probs.append({"key": f"issue:{it.get('number')}", "text": f"your decision '{t}' (issue #{it.get('number')}) is still open {age:.0f} minutes later: the workflow did not record it. Press the button again or ask Claude."})
        runs = (fetch("actions/workflows/owner_decision.yml/runs?per_page=15&status=failure") or {}).get("workflow_runs") or []
        for r in runs:
            if now - (_epoch((r.get("created_at") or "").replace("T", " ")) or 0) > 3 * 86400: continue
            title = str(r.get("display_title") or "").strip(); kind, _, name = title.partition(":")
            if (kind.strip().lower(), name.strip()) not in known: probs.append({"key": f"run:{r.get('id')}", "text": f"the 'owner decision' workflow failed for '{title}' and nothing was recorded. Press the button again or ask Claude."})
        return probs, "checked"
    except Exception as ex: return [], f"could not check GitHub: {str(ex)[:80]}"

def update(R, now=None, log=print, fetch=None, ents=None):
    now = now or time.time(); ents = entries() if ents is None else ents
    last_decline = {}
    for e in ents:
        if e["kind"] == "decline": last_decline[e["name"]] = max(last_decline.get(e["name"], ""), e["at"])
    lst, probs = [], []
    for e in ents:
        later = last_decline.get(e["name"]) if e["kind"] == "approve" and last_decline.get(e["name"], "") >= e["at"] else None
        st, det, pr = _state(R, e, now, later)
        if pr and now - (_epoch(e["at"]) or now) > 7 * 86400: st, det, pr = "old", "no receipt kept (receipts keep the last 40); not judged", None
        lst.append({"name": e["name"], "kind": e["kind"], "at": e["at"], "state": st, "detail": det})
        if pr: probs.append({"key": f"decision:{e['name']}|{e['at']}", "text": pr})
    gp, note = _github(now, fetch, ents)
    probs += gp
    R["decisions"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)), "list": lst[-30:], "problems": probs, "github": note}
    if probs: log(f"decisions: {len(probs)} decision(s) did not go through: " + "; ".join(p["text"][:80] for p in probs))
    return R["decisions"]
