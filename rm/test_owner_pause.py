"""Dec 30 2026: the owner paused the real copy. No new real order may leave, an open trade is still protected and closed, Resume does not lift it."""
import re, pytest
from rm import realcopy as RC
from rm.test_realcopy import FakeBinance, FakeTimer, blitz, env, H
Q = lambda *a: None; NOW = 1_800_000_000; TEXT = "paused by you on Dec 30 2026: no new real trades"
SENDS = lambda fb: [c for c in fb.calls if c[0] in ("POST", "DELETE", "PUT")]

@pytest.fixture
def paused(env, monkeypatch): monkeypatch.setattr(RC, "OWNER_PAUSE", TEXT); return env

def test_the_pause_is_on_in_the_shipped_code():
    assert re.search(r'^OWNER_PAUSE = "' + re.escape(TEXT) + '"', open(RC.__file__).read(), re.M)
def test_a_fresh_blitz_trade_sends_nothing_to_binance(paused):
    fb = paused(FakeBinance()); R = blitz(NOW - H - 600); out = RC.run(R, log=Q, now=NOW); X = R["real"]
    assert not SENDS(fb) and not X["pos"] and not X.get("copied") and X["ownerPaused"] == TEXT and out["changed"]
    assert [k["why"] for k in X["skipped"].values()] == [TEXT] and X["wallet"] == 3.0
    assert RC.run(R, log=Q, now=NOW + 300) == {"actions": [], "changed": False} and not SENDS(fb)                       # quiet afterwards
def test_the_forced_trade_and_the_resume_button_do_not_get_past_it(paused, monkeypatch):
    t = 1796803200; fb = paused(FakeBinance()); R = blitz(t); RC.run(R, log=Q, now=t + H + 60); assert not SENDS(fb)
    monkeypatch.setattr(RC, "_resume_at", lambda: "2099-01-01 00:00"); R = blitz(NOW - H); R["real"] = {"mode": RC.MODE, "pos": {}, "closed": [], "log": [], "skipped": {}, "start": 6.0, "startedAt": "2026-12-09 12:35", "paused": "x", "pausedAt": "2026-12-18 19:25"}
    RC.run(R, log=Q, now=NOW); assert "paused" not in R["real"] and not SENDS(fb) and not R["real"]["pos"]
def test_an_open_real_trade_keeps_its_orders_and_is_closed_at_its_time_limit(env, monkeypatch):
    fb = env(FakeBinance()); R = blitz(NOW - H); RC.run(R, log=Q, now=NOW); assert "HBARUSDT" in R["real"]["pos"]            # opened before the pause
    monkeypatch.setattr(RC, "OWNER_PAUSE", TEXT); n = len(fb.orders); RC.run(R, log=Q, now=NOW + 300); assert "HBARUSDT" in R["real"]["pos"] and len(fb.orders) == n and not R["real"]["skipped"]
    for o in fb.orders:
        if o[0] == "STOP_MARKET": o[1]["_gone"] = True                                                                     # its stop vanished: placed again although paused
    RC.run(R, log=Q, now=NOW + 600); assert sum(o[0] == "STOP_MARKET" for o in fb.orders) == 2
    RC.run(R, log=Q, now=NOW + 5 * H); assert not fb.held and not R["real"]["pos"] and len(R["real"]["closed"]) == 1         # its time limit
    assert sum(o[0] == "MARKET" and not o[1].get("reduceOnly") for o in fb.orders) == 1
def test_the_paper_account_does_not_notice(paused):
    fb = paused(FakeBinance()); R = blitz(NOW - H); a = str(R["chal"]); RC.run(R, log=Q, now=NOW); assert str(R["chal"]) == a
