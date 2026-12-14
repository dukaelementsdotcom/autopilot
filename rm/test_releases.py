"""Phase E (f): weekly timed releases with before/after records and the trade-count rule."""
import datetime as dt, time
from rm import releases as RL, layers as LY, challengers as CH

def ts(s): return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()

def test_window_once_a_week_monday_morning_with_catch_up_and_failed_runs(monkeypatch):
    monkeypatch.setattr(RL, "metrics", lambda R, a, b: {})
    R = {"releases": {"batches": [], "queued": {}, "lastWeek": "2026-W50"}}        # this week's release already ran
    RL.tick(R, ts("2026-12-13 10:17")); assert not RL.window_open(R, ts("2026-12-13 10:20")); RL.finish(R, ts("2026-12-13 10:40"))   # Sunday
    RL.tick(R, ts("2026-12-14 05:17")); assert not RL.window_open(R, ts("2026-12-14 05:20")); RL.finish(R, ts("2026-12-14 05:40"))   # before 06:00
    RL.tick(R, ts("2026-12-14 06:17")); assert RL.window_open(R, ts("2026-12-14 06:25"))                        # the release run
    RL.finish(R, ts("2026-12-14 06:40")); assert R["releases"]["lastWeek"] == "2026-W51"
    RL.tick(R, ts("2026-12-14 07:17")); assert not RL.window_open(R, ts("2026-12-14 07:20"))                    # once per week
    # a missed Monday catches up on Tuesday; a run that failed before finish() is closed by the next run's tick
    RL.tick(R, ts("2026-12-22 03:17")); assert RL.window_open(R, ts("2026-12-22 03:20"))
    RL.tick(R, ts("2026-12-22 04:17")); assert not RL.window_open(R, ts("2026-12-22 04:20")) and R["releases"]["lastWeek"] == "2026-W52"
    assert RL.next_release(ts("2026-12-13 10:00")) == "2026-12-14 06:00 UTC"

def test_queue_rebuilt_each_run_and_no_expiry_while_queued():
    R = {}; RL.tick(R, ts("2026-12-15 10:17")); RL.queue(R, "layer:x", "stack x"); since = R["releases"]["queued"]["layer:x"]["since"]
    RL.tick(R, ts("2026-12-15 11:17")); assert RL.was_queued(R, "layer:x") and not R["releases"]["queued"]
    RL.queue(R, "layer:x", "stack x"); assert R["releases"]["queued"]["layer:x"]["since"] == since          # keeps its first time
    RL.tick(R, ts("2026-12-15 12:17")); RL.tick(R, ts("2026-12-15 13:17")); assert not RL.was_queued(R, "layer:x")   # declined / dropped: gone

def test_layer_approval_waits_for_the_release(monkeypatch):
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    R = {"layers": {**LY.state({}), "pending": {"witness-x": {"since": now}}}}
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({"layer:witness-x": now}, {}))
    monkeypatch.setattr(RL, "window_open", lambda R_, t=None: False)
    LY.apply_approvals(R, rows=[], log=lambda *_: None)
    assert R["layers"]["stack"] == [] and "layer:witness-x" in R["releases"]["queued"] and "queued for the weekly release" in R["approvalLog"][-1]["outcome"]
    monkeypatch.setattr(RL, "window_open", lambda R_, t=None: True)
    monkeypatch.setattr(LY, "refit", lambda *a, **k: {})
    LY.apply_approvals(R, rows=[], log=lambda *_: None)
    assert R["layers"]["stack"] == ["witness-x"] and R["releases"]["current"][0]["key"] == "layer:witness-x" and not R["releases"]["queued"]

def test_batch_before_after_and_count_rule(monkeypatch):
    t0 = ts("2026-12-14 06:17"); day = 86400
    ledger = [{"t": int(t0 - k * 3 * 3600), "coin": "C", "side": "short", "grade": None, "prob": 0.6, "y": 1, "ret": 0.02, "cp": {"champion": {"g": "A", "p": 0.7}}} for k in range(1, 50)]
    ledger += [{"t": int(t0 + k * 6 * 3600), "coin": "C", "side": "short", "grade": None, "prob": 0.6, "y": 0, "ret": -0.02, "cp": {"champion": {"g": "A" if k % 2 else None, "p": 0.7}}} for k in range(1, 25)]
    R = {"ledger": ledger, "chal": {"active": {"acct": {"closed": [{"t": int(t0 - day), "usd": 5.0}, {"t": int(t0 + day), "usd": -1.0}]}}}}
    from rm import integrity as IG; monkeypatch.setattr(IG, "_scored", lambda R_: [x for x in ledger])
    monkeypatch.setattr(RL, "_now", lambda: t0 - day)                  # the state is first made the week before (the test broke once the real clock reached that Monday)
    RL.tick(R, t0); assert RL.window_open(R, t0 + 60); RL.note(R, "layer:x", "stacked x"); RL.finish(R, t0 + 600)
    b = R["releases"]["batches"][0]; assert b["before"]["aCallsPerDay"]["short"] > 0 and b["before"]["predicted"] == 0.7 and "after" not in b
    RL.finish(R, t0 + 8 * day); b = R["releases"]["batches"][0]
    assert b["after"]["aCallsPerDay"]["short"] < b["before"]["aCallsPerDay"]["short"] and b["countRule"]["ok"] is False

def test_release_run_crossing_an_hour_keeps_the_window(monkeypatch):
    monkeypatch.setattr(RL, "metrics", lambda R, a, b: {})
    R = {"releases": {"batches": [], "queued": {"promote x": {"since": "2026-12-01 00:00", "what": "promote x"}}, "lastWeek": "2026-W50"}}
    RL.tick(R, ts("2026-12-14 06:58")); assert RL.window_open(R, ts("2026-12-14 07:02"))       # promote() runs after the hour turned
    RL.finish(R, ts("2026-12-14 07:05")); assert not RL.window_open(R, ts("2026-12-14 07:06"))
    assert "promote x" in R["releases"]["queued"]                                             # not reached in this run: still queued (no expiry)

def test_first_release_is_next_monday_and_parked_trim(tmp_path, monkeypatch):
    R = {}; RL.state(R); assert R["releases"]["lastWeek"] == RL._week(time.time())
    from rm import lanes as LN, config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path))
    R = {"parked": {f"p{k}": {"parkedAt": f"2026-12-{k % 28 + 1:02d} 00:00"} for k in range(70)}}
    assert LN.trim_parked(R) == 10 and len(R["parked"]) == 60
    from rm import archive; assert len(archive.read("parked")) == 10
