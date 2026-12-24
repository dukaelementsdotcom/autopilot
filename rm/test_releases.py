"""Dec 16 / Dec 20: approved changes go live at the next hourly run, each with its own before/after record; a Decline reverses at the next run."""
import datetime as dt, time
from rm import releases as RL, layers as LY, challengers as CH, report as RP, truth as TR, decisions as DC

def ts(s): return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
quiet = lambda *a, **k: None
AT = "2026-12-12 09:50"

def _R():
    return {"champ": {"cfg": {**CH.CHAMP, "odds": "recal"}, "history": [{"promoted": "recal", "owner": True, "at": "2026-12-08 21:37"}]},
            "chal": {"events-aware": {"what": "ev", "change": {"active": True, "events": True}, "acct": {"start": 500, "equity": 501, "closed": []}},
                     "active": {"what": "a", "change": {"active": True}, "acct": {"start": 500, "equity": 505, "closed": [1]}},
                     "blitz": {"what": "b", "acct": {"start": 500, "equity": 2389, "closed": [1]}}},
            "chalScores": {}, "promotionPending": {"events-aware": {"since": "2026-12-12 19:34", "what": "ev"}}}

def _decide(monkeypatch, ok, no=None): monkeypatch.setattr(CH, "_owner_decisions", lambda: (ok, no or {}))

def test_window_is_always_open_and_queue_rebuilt_each_run():
    R = {}; RL.tick(R, ts("2026-12-15 10:17")); assert RL.window_open(R, ts("2026-12-15 10:20"))      # a Tuesday: no Monday wait
    RL.queue(R, "layer:x", "stack x"); since = R["releases"]["queued"]["layer:x"]["since"]
    RL.tick(R, ts("2026-12-15 11:17")); assert RL.was_queued(R, "layer:x") and not R["releases"]["queued"]       # an old queued change is still applied at the next run
    RL.queue(R, "layer:x", "stack x"); assert R["releases"]["queued"]["layer:x"]["since"] == since
    RL.tick(R, ts("2026-12-15 12:17")); RL.tick(R, ts("2026-12-15 13:17")); assert not RL.was_queued(R, "layer:x")

def test_approval_applies_at_the_next_run_with_its_own_record(monkeypatch):
    monkeypatch.setattr(CH, "APPROVAL_DAYS", 10 ** 6); monkeypatch.setattr(CH, "OWNER_PROMOTIONS", []); monkeypatch.setattr(RL, "metrics", lambda R, a, b: {"from": a})
    R = _R(); _decide(monkeypatch, {"events-aware": AT}); monkeypatch.setattr(RL, "_now", lambda: ts("2026-12-16 10:17"))        # a Wednesday morning
    RL.tick(R); assert CH.promote(R, quiet) == "events-aware"; RL.finish(R)
    assert R["champ"]["cfg"]["events"] is True and R["approvalLog"][-1]["outcome"].startswith("applied") and "weekly" not in R["approvalLog"][-1]["outcome"]
    b = R["releases"]["batches"]; assert len(b) == 1 and b[0]["changes"][0]["key"] == "events-aware" and b[0]["at"] == "2026-12-16 10:00" and "before" in b[0]

def test_layer_approval_applies_at_the_next_run(monkeypatch):
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); R = {"layers": {**LY.state({}), "pending": {"witness-x": {"since": now}}}}
    _decide(monkeypatch, {"layer:witness-x": now}); monkeypatch.setattr(LY, "refit", lambda *a, **k: {}); monkeypatch.setattr(RL, "metrics", lambda R_, a, b: {})
    LY.apply_approvals(R, rows=[], log=quiet)
    assert R["layers"]["stack"] == ["witness-x"] and R["releases"]["batches"][0]["changes"][0]["key"] == "layer:witness-x" and "weekly" not in R["approvalLog"][-1]["outcome"]

def test_decline_after_an_applied_promotion_reverses_it_next_run(monkeypatch):
    monkeypatch.setattr(CH, "APPROVAL_DAYS", 10 ** 6); monkeypatch.setattr(CH, "OWNER_PROMOTIONS", []); monkeypatch.setattr(RL, "metrics", lambda R, a, b: {})
    R = _R(); before = dict(R["champ"]["cfg"]); _decide(monkeypatch, {"events-aware": AT}); RL.tick(R); assert CH.promote(R, quiet) == "events-aware"
    assert R["champ"]["cfg"] != before
    _decide(monkeypatch, {"events-aware": AT}, {"events-aware": "2026-12-17 08:00"}); RL.tick(R); CH.promote(R, quiet)             # the next hourly run
    assert R["champ"]["cfg"] == before and "prev" not in R["champ"] and R["champ"]["history"][-1]["undone"] == "events-aware"
    rc = R["approvalLog"][-1]; assert rc["name"] == "events-aware" and rc["outcome"].startswith("reversed") and DC._classify(rc["outcome"]) == "reversed"
    RL.tick(R); CH.promote(R, quiet); assert R["champ"]["cfg"] == before and len([h for h in R["champ"]["history"] if h.get("undone")]) == 1      # once
    assert R["releases"]["batches"][-1]["changes"][0]["what"] == "reversed events-aware"

def test_approved_and_standing_decisions_are_not_needs_you_but_resume_is(monkeypatch):
    R = {"promotionPending": {"x": {"since": "2026-12-16 08:00", "what": "w"}}}
    _decide(monkeypatch, {})
    assert [n["key"] for n in RP.needs(R)] == ["promo:x"] and not RP.queued(R) and RP.needs(R)[0]["btn"][0][0] == "Approve"
    _decide(monkeypatch, {"x": "2026-12-16 09:00"})                                                                   # approved, not applied yet
    assert RP.needs(R) == [] and "Approved - goes live at the next hourly run" in RP.queued(R)[0]["text"]
    E = TR.expected({"referee": R}); assert E["needs"] == [] and E["queued"] == ["promo:x"]
    R["real"] = {"paused": "fell below the floor"}                                                    # real:resume stays a real Needs-you item while paused
    _decide(monkeypatch, {"real:resume": "2026-12-16 09:00", "x": "2026-12-16 09:00"}); assert [n["key"] for n in RP.needs(R)] == ["kill:resume"] and TR.expected({"referee": R})["needs"] == ["kill:resume"]
    R["real"] = {}; assert RP.needs(R) == []
    R2 = _R(); R2["champ"]["prev"] = dict(CH.CHAMP); R2["champ"]["history"].append({"promoted": "events-aware", "owner": True, "at": AT, "what": "ev", "evidence": {"approvedAt": AT}})
    f = RP.in_force(R2); assert [x["key"] for x in f] == ["events-aware"] and f[0]["btn"] == [["Reverse", "decline", "events-aware"]] and TR.expected({"referee": R2})["inForce"] == ["events-aware"]

def _seven_days(monkeypatch, after, together=False):
    t0 = int(ts("2026-12-14 10:00")); day = 86400
    ms = lambda tpd, usd: {"aCallsPerDay": {"short": 2.0, "long": 1.0}, "arbiter": {"tradesPerDay": tpd, "usdPerDay": usd}}
    monkeypatch.setattr(RL, "metrics", lambda R, a, b: ms(*after) if a >= t0 else ms(4.0, 1.0))
    R = {}; RL.tick(R, t0); RL.note(R, "layer:x", "stacked x", t0)
    if together: RL.note(R, "layer:y", "stacked y", t0 + 2 * day)
    return R, t0, day

def test_seven_day_check_notices_only_when_trades_fell_without_more_profit(monkeypatch):
    for after, broke in (((3.0, 0.5), True), ((3.0, 2.0), False), ((5.0, 0.5), False)):          # fewer trades and no more profit / fewer trades but more profit / more trades
        R, t0, day = _seven_days(monkeypatch, after); RL.finish(R, t0 + 6 * day); assert "countRule" not in R["releases"]["batches"][0]     # not yet
        RL.finish(R, t0 + 7 * day + 3600); n = [x for x in RP.needs({"releases": R["releases"]}) if x["key"].startswith("release:")]
        assert R["releases"]["batches"][0]["countRule"]["ok"] is (not broke) and bool(n) is broke
        assert not n or (n[0]["btn"] == [] and "weekly" not in n[0]["text"].lower() and "Monday" not in n[0]["text"])

def test_two_changes_within_seven_days_are_judged_together(monkeypatch):
    R, t0, day = _seven_days(monkeypatch, (3.0, 0.5), together=True); a, b = R["releases"]["batches"]
    assert a["together"] == [b["at"]] and b["together"] == [a["at"]]
    RL.finish(R, t0 + 7 * day + 3600); assert "after" not in a                                  # waits for 7 days after the LATER change
    RL.finish(R, t0 + 9 * day + 3600); assert a["countRule"]["ok"] is False and b["judgedWith"] == a["at"] and "countRule" not in b

def test_parked_trim(tmp_path, monkeypatch):
    from rm import lanes as LN, config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path))
    R = {"parked": {f"p{k}": {"parkedAt": f"2026-12-{k % 28 + 1:02d} 00:00"} for k in range(70)}}
    assert LN.trim_parked(R) == 10 and len(R["parked"]) == 60
    from rm import archive; assert len(archive.read("parked")) == 10

def test_reverse_survives_receipt_rotation_and_refusal_is_shown(monkeypatch):
    monkeypatch.setattr(CH, "APPROVAL_DAYS", 10 ** 6); monkeypatch.setattr(CH, "OWNER_PROMOTIONS", []); monkeypatch.setattr(RL, "metrics", lambda R, a, b: {})
    R = _R(); before = dict(R["champ"]["cfg"]); _decide(monkeypatch, {"events-aware": AT}); RL.tick(R); assert CH.promote(R, quiet) == "events-aware"
    for k in range(45): CH._receipt(R, f"other{k}", AT, "applied x")                                  # the promotion's receipt rotates out
    assert not any(x["name"] == "events-aware" for x in R["approvalLog"])
    _decide(monkeypatch, {"events-aware": AT}, {"events-aware": "2026-12-17 08:00"}); RL.tick(R); CH.promote(R, quiet)
    assert R["champ"]["cfg"] == before and R["champ"]["history"][-1]["undone"] == "events-aware"
    # a later promotion came after it: refused, shown as such, and a Needs-you notice
    R = _R(); _decide(monkeypatch, {"events-aware": AT}); RL.tick(R); CH.promote(R, quiet)
    R["champ"]["history"].append({"promoted": "other", "owner": True, "at": "2026-12-15 00:00"}); cfg = dict(R["champ"]["cfg"])
    _decide(monkeypatch, {"events-aware": AT}, {"events-aware": "2026-12-17 08:00"}); RL.tick(R); CH.promote(R, quiet)
    assert R["champ"]["cfg"] == cfg and R["approvalLog"][-1]["outcome"].startswith("not reversed")
    st = DC._state(R, {"kind": "approve", "name": "events-aware", "at": AT}, time.time(), "2026-12-17 08:00")
    assert st[0] == "not reversed" and "ask Claude" in st[1]
    assert "noreverse:events-aware" in [n["key"] for n in RP.needs(R)] and "noreverse:events-aware" in TR.expected({"referee": R})["needs"]

def test_chain_of_three_changes_is_judged_as_one_group(monkeypatch):
    """Dec 24 (Dec 21 review): A, B (5 days later) and C (5 days after B) are one chain: judged together 7 days after C, on A's record"""
    R, t0, day = _seven_days(monkeypatch, (3.0, 0.5), together=True)          # A at t0, B at t0 + 2 days
    RL.note(R, "layer:z", "stacked z", t0 + 8 * day); a, b, c = R["releases"]["batches"]   # C is within 7 days of B, not of A
    assert a["at"] not in (c.get("together") or []) and b["at"] in c["together"]
    RL.finish(R, t0 + 10 * day); assert "after" not in a and "after" not in b                 # B's pair alone would be due here: the chain waits for C
    RL.finish(R, t0 + 15 * day + 3600); assert "countRule" in a and b["judgedWith"] == a["at"] and c["judgedWith"] == a["at"]

def test_unreversed_notice_clears_after_a_newer_press(monkeypatch):
    """Dec 24 (Dec 21 review): only the newest press of a name decides; a later receipt for it clears the 'not reversed' notice"""
    R = {"approvalLog": [{"name": "x", "at": "2026-12-20 10:00", "outcome": "not reversed: your later Decline could not reverse it by itself"}]}
    assert TR.unreversed(R) == ["x"]
    R["approvalLog"].append({"name": "x", "at": "2026-12-22 10:00", "outcome": "applied 2026-12-22 11:00"}); assert TR.unreversed(R) == []
    R["approvalLog"][0]["outcome"] = "reversed by hand 2026-12-21"; R["approvalLog"].pop(); assert TR.unreversed(R) == []

def test_approval_older_than_fourteen_days_is_not_waiting(monkeypatch):
    """Dec 24 (Dec 21 review): an Approve the appliers would let expire is not shown as 'goes live at the next hourly run'"""
    old = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - 20 * 86400)); new = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - 86400))
    monkeypatch.setattr(CH, "APPROVAL_DAYS", 14)
    _decide(monkeypatch, {"x": old}); assert TR.approved_waiting({}, "x") is False
    R = {}; RL.state(R)["queued"]["x"] = {"since": old, "what": "w"}; assert TR.approved_waiting(R, "x") is True     # already queued: it does not expire
    _decide(monkeypatch, {"x": new}); assert TR.approved_waiting({}, "x") is True

def test_expired_approval_is_needs_you_on_the_page_and_in_the_truth_check(monkeypatch):
    """Dec 24 review: an expired Approve is a Needs-you card again, and the page and the truth check agree"""
    old = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - 20 * 86400))
    R = {"promotionPending": {"x": {"since": "2020-01-01 00:00", "what": "w"}}}
    monkeypatch.setattr(CH, "APPROVAL_DAYS", 14)                         # rm/test_sticky_approvals.py sets it to 10**6 for the whole run
    _decide(monkeypatch, {"x": old})
    assert sorted(k["key"] for k in RP.needs(R)) == TR.expected({"referee": R})["needs"] == ["promo:x"]
