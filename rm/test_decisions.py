"""Decision watchdog (owner, Dec 13): every Approve / Decline kind has a visible state; one that did not go through becomes a problem"""
import time, calendar
from rm import decisions as DC

NOW = calendar.timegm(time.strptime("2026-12-13 12:00", "%Y-%m-%d %H:%M"))
def ago(h): return time.strftime("%Y-%m-%d %H:%M", time.gmtime(NOW - h * 3600))
def run(R, ents, fetch=lambda p: [] if p.startswith("issues") else {"workflow_runs": []}):
    return DC.update(R, now=NOW, log=lambda *_: None, fetch=fetch, ents=ents)
def one(R, kind, name, h): return run(R, [{"kind": kind, "name": name, "at": ago(h), "issue": 1}])

def test_receipts_map_to_states():
    for out, st in (("applied 2026-12-13 05:00", "applied"), ("approved: queued for the weekly release (Mon)", "queued"), ("waiting: not racing", "waiting"),
                    ("withdrawn: you declined it", "withdrawn"), ("expired: 14 days", "expired"), ("nothing to change", "applied")):
        for name in ("sig-orb", "layer:witness-book", "unlayer:witness-book", "promo:x"):
            R = {"approvalLog": [{"name": name, "at": ago(5), "outcome": out}]}
            d = one(R, "approve", name, 5); assert d["list"][0]["state"] == st and not d["problems"], (name, out, d)

def test_no_receipt_is_a_problem_after_two_hours():
    for name in ("sig-orb", "layer:witness-book", "unlayer:witness-book"):
        assert not one({}, "approve", name, 0.5)["problems"]                  # just pressed: the next run will pick it up
        d = one({}, "approve", name, 3); assert d["list"][0]["state"] == "not picked up" and d["problems"][0]["key"].startswith("decision:"), name

def test_reader_cards():
    for pre, q in (("lab", "labPending"), ("arbiter", "arbiterPending"), ("aftershock", "aftershockPending")):
        at = ago(3); R = {q: {"k": {"approved": at}}}
        d = run(R, [{"kind": "approve", "name": f"{pre}:k", "at": at}]); assert d["list"][0]["state"] == "waiting" and not d["problems"], pre
        d = run({q: {}}, [{"kind": "approve", "name": f"{pre}:k", "at": at}])               # card no longer open: the reader ignored it
        assert d["list"][0]["state"] == "not picked up" and d["problems"], pre

def test_real_resume():
    at = ago(3)
    assert one({"real": {}}, "approve", "real:resume", 3)["list"][0]["state"] == "applied"
    d = one({"real": {"paused": "x", "pausedAt": ago(1)}}, "approve", "real:resume", 3); assert d["problems"]            # older than the pause
    d = one({"real": {"paused": "x", "pausedAt": ago(5)}}, "approve", "real:resume", 0.1); assert not d["problems"] and d["list"][0]["state"] == "waiting"

def test_decline_and_withdrawn_and_old():
    d = one({}, "decline", "layer:x", 3); assert d["list"][0]["state"] == "declined" and not d["problems"]
    d = run({}, [{"kind": "approve", "name": "sig-orb", "at": ago(5)}, {"kind": "decline", "name": "sig-orb", "at": ago(4)}])
    assert d["list"][0]["state"] == "withdrawn" and not d["problems"]
    d = one({}, "approve", "sig-orb", 24 * 8); assert d["list"][0]["state"] == "old" and not d["problems"]

def test_github_side():
    t = lambda h: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - h * 3600))
    def f(open_issue_h, failed_title):
        def fetch(p):
            if p.startswith("issues"): return [{"number": 7, "title": "approve: sig-orb", "created_at": t(open_issue_h)}] if open_issue_h is not None else []
            return {"workflow_runs": [{"id": 9, "display_title": failed_title, "created_at": t(2)}] if failed_title else []}
        return fetch
    assert not run({}, [], f(0.1, None))["problems"]                                    # open 6 minutes: fine
    assert run({}, [], f(1, None))["problems"][0]["key"] == "issue:7"
    assert run({}, [], f(None, "approve: sig-xyz"))["problems"][0]["key"] == "run:9"
    ents = [{"kind": "approve", "name": "sig-xyz", "at": ago(1)}]
    assert not run({"approvalLog": [{"name": "sig-xyz", "at": ago(1), "outcome": "applied"}]}, ents, f(None, "approve: sig-xyz"))["problems"]   # failed once, redone: recorded
    def boom(p): raise RuntimeError("503")
    d = run({}, [], boom); assert not d["problems"] and "could not check" in d["github"]

def test_needs_health_and_truth_see_the_problem():
    from rm import report as RP, truth as TR
    R = {}; one(R, "approve", "layer:witness-book", 5)
    N = RP.needs(R, {}); keys = [n["key"] for n in N]
    assert any(k.startswith("decision:layer:witness-book") for k in keys)
    assert any(k.startswith("decision:") for k in TR.expected({"referee": R})["needs"])
    rc = RP.receipts(R); assert rc["decisions"] and rc["decisions"][0]["state"] == "not picked up"
