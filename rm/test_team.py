"""The team: whose trades it takes, what they pay, who may play. Synthetic data only"""
import json, os, re
import pytest
from rm import team as T
D = 86400; B = 1_798_416_000
def imp(closed=(), open_=()): return {"closed": [{"arm": a, "sid": i, "coin": c, "side": s, "t": B + t, "exitT": B + x, "r": r} for a, i, c, s, t, x, r in closed], "open": [{"arm": a, "sid": i, "coin": c, "sd": s, "t": B + t, "entry": 100., "mark": m} for a, i, c, s, t, m in open_]}
def she(closed=(), open_=()): return {"closed": [{"c": c, "s": s, "at": B + t, "exit": B + x, "r": r} for c, s, t, x, r in closed], "open": [{"c": c, "s": s, "at": B + t, "now": n} for c, s, t, n in open_]}
SN, FL = "SNAP_SHORT|W15|RUNNER", "FLUSH_SHORT|X6|MICRO"
def go(i=None, s=None, S=None, now=B + 9e5, d=None): return T.run(S or T.fresh(B), now, lambda: i or imp(), lambda: s or she(), lambda: d or she())
def live(C):
    """as if we had looked at every moment: a result is known when the trade closes"""
    S, _ = go(imp(C)); [x.update(k=x["x"]) for x in S["trades"].values()]; return {"ALL": T.replay(S["trades"], False), "PROVEN": T.replay(S["trades"], True)}
def test_members_exist_in_the_squeeze_lab():
    from rm import impulse as Q
    A = Q.arms(); assert set(T.ARMS) <= set(A) and set(T.ARMS.values()) | {"SUREST", "DRAFT"} == set(T.MEMBERS) and all((A[a]["side"] == "LONG") == (m in ("COOL", "BOUNCE", "SQUEEZE")) for a, m in T.ARMS.items())
def test_only_members_and_only_from_the_birth_on():
    S, A = go(imp([(SN, 1, "OP", "SHORT", -50, 900, .5), (SN, 2, "OP", "SHORT", 50, 900, .01), ("FUEL_LONG|BASE|MICRO", 3, "XX", "LONG", 60, 900, .5)])); assert A["ALL"]["n"] == 1 and A["ALL"]["eq"] == pytest.approx(500 + 75 * 20 * .01)
def test_what_a_trade_earns_and_can_lose():
    _, A = go(imp([(FL, 1, "OP", "SHORT", 0, 100, -.08)])); assert A["ALL"]["eq"] == pytest.approx(425)                      # never more than its margin
    _, A = go(s=she([("JTO", -1, 0, 100, .04)])); assert A["ALL"]["eq"] == pytest.approx(500 + 75 * 10 * .04)
def test_six_places_one_a_coin_and_a_close_frees_its_place_first():
    C = [([FL, SN, "COOL_LONG|BASE|RUNNER"][i % 3], i, f"C{i}", "LONG" if i % 3 == 2 else "SHORT", i, 1000, .01) for i in range(8)]; _, A = go(imp(C)); assert A["ALL"]["n"] == 6 and A["ALL"]["full"] == 2; _, A = go(imp([(FL, 1, "OP", "SHORT", 0, 100, .01), (SN, 2, "OP", "SHORT", 50, 200, .01), (SN, 3, "OP", "SHORT", 100, 200, .01)])); assert A["ALL"]["n"] == 2
def test_one_member_holds_three_places_at_most():
    _, A = go(d=she([(f"C{i}", -1, i, 1000, .01) for i in range(8)])); assert A["ALL"]["n"] == 3 and A["ALL"]["full"] == 5 and A["ALL"]["by"]["DRAFT"][0] == 3
def test_the_draft_is_booked_like_surest_first_and_the_two_never_mix():
    S, A = go(s=she([("OP", -1, 0, 100, .04)]), d=she([("OP", -1, 200, 300, .04)])); assert A["ALL"]["n"] == 2 and A["ALL"]["eq"] == pytest.approx(500 * 1.06 ** 2) and {x["m"] for x in S["trades"].values()} == {"SUREST", "DRAFT"}
def test_open_trades_count_at_the_last_price_and_become_closed():
    S, A = go(imp(open_=[(SN, 5, "OP", -1, 10, 98.)])); assert A["ALL"]["now"] == pytest.approx(500 + 75 * 20 * (.02 - T.COST)) and A["ALL"]["eq"] == 500 and A["ALL"]["open"]
    S, A = go(imp([(SN, 5, "OP", "SHORT", 10, 500, .03)]), S=S); assert A["ALL"]["n"] == 1 and not A["ALL"]["open"] and len(S["trades"]) == 1; S, A = go(imp(), S=S); assert A["ALL"]["n"] == 1                     # its lane forgets old trades, the team does not
def test_a_silent_lane_is_an_error_not_a_lost_trade():
    S, _ = go(imp(open_=[(SN, 5, "OP", -1, 10, 98.)]))
    def boom(): raise RuntimeError
    for _ in range(9): S, A = T.run(S, B + 9e5, boom, lambda: she(), lambda: she())
    assert S["errors"] == {"squeeze lab": "RuntimeError"} and A["ALL"]["open"]; 
    for _ in range(6): S, A = go(imp(), S=S)
    assert not S["trades"] and S["vanished"] == 1
def series(days, per, r, arm=FL, first=0): return [(arm, first + d * 100 + k, f"C{k}", "SHORT", (first + d) * D + k * 4000 + 1, (first + d) * D + k * 4000 + 900, r(d, k)) for d in range(days) for k in range(per)]
def test_proven_needs_thirty_trades_on_eight_days():
    good = lambda d, k: .004 + .001 * ((d + k) % 3); A = live(series(7, 6, good)); assert not A["PROVEN"]["bench"].on["FLUSH"] and A["PROVEN"]["n"] == 0
    A = live(series(12, 5, good)); b = A["PROVEN"]["bench"]; assert b.on["FLUSH"] and 0 < A["PROVEN"]["n"] < A["ALL"]["n"] and A["PROVEN"]["n"] <= 60 - 40 + 1
def test_nobody_is_let_in_by_a_trade_that_has_not_closed_yet():
    g = lambda d, k: .004 + .001 * ((d + k) % 3); C = series(10, 4, g); late = (FL, 9999, "LATE", "SHORT", 7 * D + 2, 9 * D + 5, .05); a = live(C + [late])["PROVEN"]; assert a["n"] > 0; assert all(x[2] != "LATE" for x in a["log"])
def test_a_proven_one_that_turns_goes_to_the_bench_and_is_still_watched():
    r = lambda d, k: (.005 if d < 12 else -.006) + .001 * ((d + k) % 3 - 1); A = live(series(40, 5, r)); b = A["PROVEN"]["bench"]; assert not b.on["FLUSH"] and len(b.R["FLUSH"]) == 200 and A["PROVEN"]["n"] < 150
def test_a_result_booked_late_changes_no_earlier_decision():
    g = lambda d, k: .004 + .001 * ((d + k) % 3); S, _ = go(imp(series(12, 5, g) + [(FL, 777, "SLOW", "SHORT", 3 * D, 3 * D + 50, -.5)])); [x.update(k=x["x"]) for x in S["trades"].values()]; k = next(x for x in S["trades"].values() if x["c"] == "SLOW"); without = T.replay({a: x for a, x in S["trades"].items() if x is not k}, True)["log"]; k["k"] = B + 11 * D + 9000
    known = [x for x in T.replay(S["trades"], True)["log"] if x[0] < k["k"]]; assert known and known == [x for x in without if x[0] < k["k"]]
def test_together_never_above_ninety_percent():
    C = [(FL if i < 3 else "BOUNCE_LONG|W15|MID", i, f"A{i}", "SHORT" if i < 3 else "LONG", i, 5000 if i < 3 else 100, -.0318) for i in range(6)] + [(SN, 50 + i, f"B{i}", "SHORT", 200 + i, 300, .01) for i in range(3)]; S, _ = go(imp(C)); T_ = {k: x for k, x in S["trades"].items()}; [x.update(x=None) for x in T_.values() if x["c"][0] == "B" or x["x"] == B + 5000]; import inspect; a = T.replay(T_, False); eq = 500 - 3 * 75 * 20 * .0318; assert len(a["open"]) == 5 and a["full"] == 1 and a["eq"] == pytest.approx(eq)
    loss = sum(1 for _ in a["open"]); assert a["now"] - a["eq"] == pytest.approx(3 * 75 * 20 * -.0318 + (.9 * eq - 225) * 20 * .01, rel=1e-6)
def test_the_same_trades_give_the_same_account_and_the_page_can_draw_it():
    S, A = go(imp(series(20, 5, lambda d, k: .002)), she([("JTO", -1, 5, 100, .04)], [("AT", -1, 9e5 - 100, .01)])); assert T.replay(S["trades"], False)["eq"] == A["ALL"]["eq"]; V = T.view(S, A); json.dumps(V); assert len(V["members"]) == 7 and V["acc"]["ALL"]["perDay"] and T.health({"team": V}, V["at"] + 60)[0] and not T.health({"team": V}, V["at"] + 9000)[0] and not T.health({}, 0)[0]
def test_its_job_and_who_reads_it():
    d = os.path.dirname(T.__file__); y = open(os.path.join(os.path.dirname(d), ".github/workflows/fast.yml")).read(); job = re.split(r"\n  [a-z]+:\n", y[y.index("\n  team:") + 1:])[0]; assert "secrets" not in job and "needs:" not in job and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {"team"} and "continue-on-error: true" in job
    src = open(T.__file__).read(); assert not any(w in src for w in ("BINANCE", "RM_RELAY", "realcopy", "referee"))
    for f in ("realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast"): assert not re.search(r"import team|rm\.team|\[.team.\]", open(os.path.join(d, f + ".py")).read())
