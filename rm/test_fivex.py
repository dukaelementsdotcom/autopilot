"""The 5x run: size, ends, whose trades. Synthetic data only"""
import json, os, re
import pytest
from rm import fivex as F
B = 1_798_416_000; D = 86400
def lane(closed=(), open_=(), kind="sheriff"): return {"closed": [{"c": c, "s": -1, "at": B + t, "exit": B + x, "r": r, "kind": kind} for c, t, x, r in closed], "open": [{"c": c, "s": -1, "at": B + t, "now": n, "kind": kind} for c, t, n in open_]}
BIG = [[1e9, 20, .005]]
def go(S, t, s=None, d=None, T=BIG): return F.run(S, B + t, lambda: s or lane(), lambda: d or lane(kind="usual"), lambda c: T)
def sz(v, used, left, T=BIG): return F.size(v, used, left, T)[0]
new = lambda: F.fresh(B)
def test_the_size_is_the_goal_rule_of_the_study():
    x = sz(500, 0, 1.0); assert x == pytest.approx(1.5 * 2500 * .27996 / 1.24, rel=1e-3) and sz(500, 0, .25) == pytest.approx(2 * x, rel=1e-6)   # less time, more on the table
    assert sz(1250, 0, 1.0) > x and sz(2400, 0, 1.0) < x                                                                                         # near the goal it lets go
def test_never_more_than_ninety_percent_margin():
    assert sz(100, 0, .01) == pytest.approx(.9 * 100 * 20 / 2) and sz(500, 450, 1.) == 0 and sz(500, 400, 1.) == pytest.approx(500) and sz(0, 0, 1) == 0
def test_what_bitget_allows_for_the_coin_is_respected():
    T = [[400, 20, .02], [5000, 10, .04]]; assert F.size(500, 0, 1., T)[1:] == (10, .04) and F.size(500, 0, 1., [[400, 20, .02]])[0] == 400 and F.size(500, 390, 1., [[5000, 10, .04]])[0] == pytest.approx(60 / .15) and F.size(500, 0, 1., []) == (0., 20, 0.)
    assert F.tiers("X", lambda p, **k: [{"endUnit": "5000", "leverage": "50", "keepMarginRate": "0.02"}, {"endUnit": "900", "leverage": "75", "keepMarginRate": "0.01"}]) == [[900., 20, .01], [5000., 20, .02]]
def test_the_pot_is_gone_at_the_real_maintenance_margin():
    T = [[1e6, 20, .05]]; S = go(new(), 400, lane(open_=[("JTO", 300, 0.)]), T=T); u = list(S["open"].values())[0]["usd"]; r = -(500 - .04 * u) / u; S = go(S, 700, lane(open_=[("JTO", 300, r + .0026)]), T=T); assert S["runs"][0]["how"] == "gone"
def test_a_trade_is_entered_when_it_is_seen_not_before():
    S = go(new(), 900, lane(open_=[("JTO", 300, .04)])); assert F.worth(S) == pytest.approx(500 - .0026 * coins(S)); S = go(S, 2000, lane([("JTO", 300, 1900, .10)])); assert F.worth(S) == pytest.approx(500 + .06 * S_usd(S), rel=1e-3)
def coins(S): return F.coins(S)
def S_usd(S): return F.size(500, 0, 1, BIG)[0]
def test_no_answer_about_the_limits_means_no_trade():
    def no(c): raise OSError
    S = F.run(new(), B + 400, lambda: lane(open_=[("JTO", 300, 0.)]), lambda: lane(kind="usual"), no); assert not S["open"] and S["missed"] == 1 and "limits" in S["errors"] and S["t0"] is None
def test_the_clock_starts_with_the_first_trade_and_a_result_is_booked():
    S = go(new(), 60); assert S["t0"] is None; S = go(S, 400, lane(open_=[("JTO", 300, 0.)])); u = S["open"]["sheriff|JTO|" + str(B + 300)]["usd"]; assert S["t0"] == B + 300 and u == pytest.approx(sz(500, 0, 1), abs=.01)
    S = go(S, 4000, lane([("JTO", 300, 3900, .05)])); assert not S["open"] and S["n"] == 1 and F.worth(S) == pytest.approx(500 + .05 * u, abs=.01); S = go(S, 4300, lane([("JTO", 300, 3900, .05)])); assert S["n"] == 1
def test_open_trades_carry_their_costs():
    S = go(new(), 400, lane(open_=[("JTO", 300, 0.)])); S = go(S, 700, lane(open_=[("JTO", 300, .01)])); p = list(S["open"].values())[0]; assert F.worth(S) == pytest.approx(500 + p["usd"] * (.01 - .0026))
def test_five_times_ends_the_run_and_the_next_starts_fresh():
    S = go(new(), 400, lane(open_=[("JTO", 300, 0.)])); S = go(S, 700, lane(open_=[("JTO", 300, 2.6)])); r = S["runs"][0]; assert r["how"] == "goal" and r["x"] >= 5 and S["cash"] == 500 and S["t0"] is None and not S["open"]
    S = go(S, 1000, lane(open_=[("JTO", 300, 2.6)])); assert S["t0"] is None                                                                              # the trade of the old run is not taken again
    S = go(S, 1300, lane(open_=[("OP", 1200, 0.)])); assert S["t0"] == B + 1200 and len(S["runs"]) == 1
def test_a_pot_can_be_gone_but_never_owes():
    S = go(new(), 400, lane(open_=[("JTO", 300, 0.)])); S = go(S, 700, lane([("JTO", 300, 650, -.9)])); assert S["runs"][0]["how"] == "gone" and S["runs"][0]["end"] == 0 and S["cash"] == 500
def test_after_thirty_days_it_is_over():
    S = go(new(), 400, lane(open_=[("JTO", 300, 0.)])); S = go(S, 300 + 30 * D, lane([("JTO", 300, 900, .1)])); assert S["runs"][0]["how"] == "time" and S["runs"][0]["x"] == pytest.approx(1 + .1 * sz(500, 0, 1) / 500, abs=.01)
def test_a_trade_between_two_looks_counts_a_late_one_does_not():
    S = go(new(), 400, lane([("JTO", 100, 390, -.05)])); assert S["n"] == 1 and F.worth(S) < 500; S = go(new(), 9000, lane(open_=[("JTO", 100, .3)])); assert not S["open"] and S["missed"] == 1
def test_only_violent_moves_and_the_draft_one_a_coin():
    S = go(new(), 400, lane(open_=[("NEW", 300, 0.)], kind="birth"), lane(open_=[("OP", 300, 0.)], kind="usual")); assert [p["l"] for p in S["open"].values()] == ["draft"]
    S = go(new(), 400, lane(open_=[("OP", 300, 0.)]), lane(open_=[("OP", 310, 0.)], kind="usual")); assert len(S["open"]) == 1
def test_old_trades_and_silent_lanes():
    S = go(new(), 400, lane(open_=[("OLD", -50, .2)])); assert not S["open"]; S = go(new(), 400, lane(open_=[("JTO", 300, .01)]))
    def boom(): raise OSError
    for _ in range(9): S = F.run(S, B + 800, boom, lambda: lane(kind="usual"))
    assert S["open"] and "Surest First" in S["errors"]
    for i in range(6): S = go(S, 900 + i)
    assert not S["open"] and S["n"] == 1
def test_page_and_health():
    V = F.view(go(new(), 400, lane(open_=[("JTO", 300, .01)]))); json.dumps(V); assert V["margin"] <= 90 and V["until"] == B + 300 + 30 * D and F.health({"fivex": V}, V["at"] + 60)[0] and not F.health({"fivex": V}, V["at"] + 9000)[0] and not F.health({})[0]
def test_its_job_and_who_reads_it():
    d = os.path.dirname(os.path.abspath(F.__file__)); y = open(os.path.join(os.path.dirname(d), ".github/workflows/fast.yml")).read(); job = re.split(r"\n  [a-z]+:\n", y[y.index("\n  fivex:") + 1:])[0]; assert "secrets" not in job and "needs:" not in job and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {"fivex"} and "continue-on-error: true" in job
    for f in ("realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast"): assert not re.search(r"import fivex|rm\.fivex", open(os.path.join(d, f + ".py")).read())
