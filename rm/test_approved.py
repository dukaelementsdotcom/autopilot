"""Dec 22: every Approve has a builder (payoff shape, invented formulas), nothing is forgotten, and hygiene removes only what no code reads."""
import glob, os, re, numpy as np, pytest
from rm import approved as AP, hygiene as HY
V = "PROVEN: target 3.00%, stop x1.0, 48 h beats today's shape by +0.21% a trade on unseen calls"

def _dec(monkeypatch, box):
    from rm import challengers as CH
    monkeypatch.setattr(CH, "_owner_decisions", lambda: box[0])

def test_shape_approve_goes_live_leaves_the_list_and_reverses(monkeypatch):
    from rm import report as RP, truth as TR, decisions as D
    box = [({}, {})]; _dec(monkeypatch, box); R = {"arbiterPending": {"shape": {"since": "2026-12-21 14:06", "verdict": V}}}; log = lambda *_: None
    AP.hourly(R, "2026-12-21 20:00", log); assert not R.get("arbiterShape") and [n["key"] for n in RP.needs(R)] == ["arbiter:shape"]
    box[0] = ({"arbiter:shape": "2026-12-21 21:47"}, {}); AP.hourly(R, "2026-12-21 22:11", log); s = R["arbiterShape"]; assert (s["target"], s["stopx"], s["hold"]) == (.03, 1.0, 48) and not RP.needs(R) and not AP.waiting(R)
    assert [x["key"] for x in RP.in_force(R)] == ["arbiter:shape"] == TR.expected({"referee": R})["inForce"]; e = {"kind": "approve", "name": "arbiter:shape", "at": "2026-12-21 21:47", "issue": 1}; assert D._state(R, e, 1.9e9, None)[0] == "applied"
    R["arbiterPending"]["shape"] = {"since": "2026-12-28 14:00", "verdict": V}; AP.hourly(R, "2026-12-28 15:00", log); assert s["since"] == R["arbiterShape"]["since"] and not R["arbiterPending"]["shape"].get("approved")          # next week's card is a new question
    box[0] = ({"arbiter:shape": "2026-12-21 21:47"}, {"arbiter:shape": "2026-12-29 10:00"}); AP.hourly(R, "2026-12-29 11:00", log); assert R["arbiterShape"] == {} and not RP.in_force(R)
    AP.hourly(R, "2026-12-29 12:00", log); assert R["arbiterShape"] == {}

def test_shape_touches_only_the_arbiters_record():
    R = {"arbiterShape": {"target": .03, "stopx": 1.0, "hold": 48}}; A = {"cash": 1}; R["chal"] = {"active": {"acct": A}}; on = {"active": True}
    assert AP.shape_of(R, on, A)["hold"] == 48 and AP.shape_of(R, {}, A) == {} and AP.shape_of(R, {"active": True, "volTarget": 1}, A) == {} and AP.shape_of({}, on, A) == {} and AP.shape_of(R, on, {"cash": 1}) == {} and AP.shape_of(R, on) == {}      # the wider-universe account has the same settings but is not the Arbiter's record
    import inspect
    from rm import shorts, realcopy, blitz
    assert not any("arbiterShape" in inspect.getsource(m) for m in (shorts, realcopy, blitz))

def test_formula_changes_move_and_remove():
    f = {"flow": ["a", "b"], "trend": ["c", "d"], "invented": ["p_u_x", "p_u_y", "p_u_z"]}
    assert AP.fams_with(f, {"u_x": ("rehome", "flow"), "u_y": ("remove", None)}) == {"flow": ["a", "b", "p_u_x"], "trend": ["c", "d"]}                                   # one left: the group goes
    assert AP.fams_with(f, {"u_x": ("rehome", "nowhere"), "u_q": ("remove", None)}) == f and f["invented"] == ["p_u_x", "p_u_y", "p_u_z"]

def _brain(tag, **side): return {"tag": tag, "fams": {"invented": ["p_u_x", "p_u_o"]}, "sides": {s: {"live": True, "off": False, **side} for s in ("long", "short")}}

@pytest.mark.parametrize("loss,calls,side,used", [(.60, (100, .2), {}, True), (.6004, (95, .2), {}, True), (.61, (100, .2), {}, False), (.60, (80, .3), {}, False), (.60, (140, .3), {}, False), (.60, (100, .1), {}, False), (.60, (100, .2), {"live": False}, False)])
def test_formula_trial_answers_every_approval(monkeypatch, loss, calls, side, used):
    from rm import decisions as D
    R = {"voterChanges": {"u_x": {"action": "remove", "approvedAt": "2026-12-21 21:49", "state": "approved, waiting for its reviewed change"}, "u_gone": {"action": "remove", "approvedAt": "2026-12-21 21:49", "state": "approved, waiting for its reviewed change"},
                          "u_o": {"action": "remove", "approvedAt": "2026-12-01 00:00", "state": "live since x"}, "u_w": {"action": "remove", "state": "withdrawn by your Decline"}}}
    P, N = _brain("plain"), _brain("new", **side); monkeypatch.setattr(AP, "exam_loss", lambda J, B: {s: .60 if B is P else loss for s in ("long", "short")}); monkeypatch.setattr(AP, "exam_calls", lambda R, J, B: dict(zip(("n", "net", "sides"), (100, .2, {"long": 10, "short": 90}) if B is P else (*calls, {"long": 0, "short": calls[0]})))); seen = []
    assert AP.waiting(R)[0]["key"].startswith("2 invented"); B = AP.trial(R, None, P, lambda ch: seen.append(ch) or N, "2026-12-28 01:30", lambda *_: None)
    assert B is (N if used else P) and seen == [{"u_x": ("remove", None), "u_o": ("remove", None)}] and not AP.waiting(R); s = D._state(R, {"kind": "approve", "name": "voter:remove:u_x", "at": "2026-12-21 21:49", "issue": 1}, 1.9e9, None); assert s[0] == ("applied" if used else "tested, not used") and s[2] is None
    assert "nothing to change" in R["voterChanges"]["u_gone"]["state"] and AP.trial(R, None, P, None, "x") is P

def test_a_live_formula_can_be_reversed(monkeypatch):
    from rm import challengers as CH, voters as VO, report as RP, truth as TR, decisions as D
    R = {"voterChanges": {"u_x": {"action": "remove", "group": None, "approvedAt": "2026-12-21 21:49", "state": "live since 2026-12-28 01:30: ok"}}}; monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {}))
    assert [x["key"] for x in RP.in_force(R)] == ["voter:remove:u_x"] == TR.expected({"referee": R})["inForce"]
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({"voter:remove:u_x": "2026-12-21 21:49"}, {"voter:remove:u_x": "2026-12-29 09:00"})); VO.apply_approvals(R, lambda *_: None)
    assert R["voterChanges"]["u_x"]["state"].startswith("reversed") and not AP.voter_changes(R) and not RP.in_force(R)
    assert D._state(R, {"kind": "approve", "name": "voter:remove:u_x", "at": "2026-12-21 21:49", "issue": 1}, 1.9e9, "2026-12-29 09:00")[0] == "reversed"

def test_next_weeks_shape_is_a_new_question_and_its_decline_leaves_the_live_one(monkeypatch):
    from rm import arbiter_tests as AT, report as RP
    now = "2026-12-28 14:00"; box = [({"arbiter:shape": "2026-12-21 21:47"}, {})]; _dec(monkeypatch, box); log = lambda *_: None
    R = {"arbiterShape": {"target": .03, "stopx": 1.0, "hold": 48, "since": "2026-12-21 23:20", "approvedAt": "2026-12-21 21:47"}}; assert AT.live_shape(R) == (.03, 1.0, 48) and AT.live_shape({}) == AT.NOW_SHAPE
    out = {"shape": {"proven": True, "pick": {"target": .025, "stopx": .75, "hold": 24}, "verdict": "PROVEN: target 2.50%, stop x0.75, 24 h beats"}, "gates": {"proven": False}}; AT.cards(R, out, *box[0], now); AP.hourly(R, now, log)
    assert [n["key"] for n in RP.needs(R)] == ["arbiter:shape-2.5-0.75-24"] and R["arbiterShape"]["target"] == .03
    box[0][1]["arbiter:shape-2.5-0.75-24"] = "2026-12-28 16:00"; AP.hourly(R, now, log); assert R["arbiterShape"]["target"] == .03 and not RP.needs(R); AT.cards(R, out, *box[0], now)          # declined: gone at once, the live one untouched
    box[0][1].clear(); AT.cards(R, out, *box[0], now); box[0][0]["arbiter:shape-2.5-0.75-24"] = "2026-12-28 17:00"; AP.hourly(R, now, log); s = R["arbiterShape"]; assert (s["target"], s["stopx"], s["hold"]) == (.025, .75, 24) and not R["arbiterPending"] and [x["key"] for x in RP.in_force(R)] == ["arbiter:shape-2.5-0.75-24"]
    AP.hourly(R, now, log); assert R["arbiterShape"]["target"] == .025; box[0][1]["arbiter:shape-2.5-0.75-24"] = "2026-12-29 10:00"; AP.hourly(R, now, log); assert R["arbiterShape"] == {}
    AT.cards(R, {"shape": {"proven": False}, "gates": {}}, {}, {}, now); assert R["arbiterPending"] == {}

def test_twenty_winning_shaped_trades_never_trip_the_kill_switch():
    from rm import referee as RF
    A = {"cash": 500., "open": [], "closed": [], "curve": []}
    for how, mfe, half, tgt, want in (("target +3.0% (full exit)", .01, False, .03, (True, True)), ("time (48h)", .025, False, .03, (False, True)), ("stop", .01, False, .03, (False, False)), ("break-even / trailing stop", .02, True, .02, (True, True)), ("target +1.1% (full exit)", .009, False, .01125, (True, False))):
        p = {"coin": "BTC", "side": "LONG", "sd": 1, "entry": 100., "units": [[100., 50.]], "half": half, "mfe": mfe, "realized": 0., "margin": 5., "t": 0, "tgtPct": tgt}; A["open"] = [p]; RF._close(A, p, 101., how, 3600); assert (A["closed"][-1]["hitTarget"], A["closed"][-1]["hit2"]) == want, how

def test_train_uses_the_changes_and_nothing_else_changes():
    import pandas as pd
    from rm import referee as RF
    P = pd.DataFrame({c: [0.] for cs in RF.FAMILIES.values() for c in cs} | {"p_u_a": [0.], "p_u_b": [0.], "p_u_c": [0.]}); a, b = RF.fam_cols(P), RF.fam_cols(P, {"u_a": ("rehome", "flow")}); assert a["invented"] == ["p_u_a", "p_u_b", "p_u_c"] and b["invented"] == ["p_u_b", "p_u_c"] and b["flow"] == a["flow"] + ["p_u_a"] and {k: v for k, v in a.items() if k not in ("flow", "invented")} == {k: v for k, v in b.items() if k not in ("flow", "invented")}

def test_hygiene_drops_only_unread_keys_and_archives_first(tmp_path, monkeypatch):
    from rm import config as C, archive
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); src = "".join(open(f).read() for f in glob.glob(os.path.join(os.path.dirname(HY.__file__), "*.py")) if not os.path.basename(f).startswith(("test_", "hygiene")))
    for k in HY.DEAD_R + HY.DEAD_MEM: assert not re.search(r"[\"']" + k + r"[\"']", src), k                                                            # still read or written somewhere: not dead
    m = {"portfolio": 1, "tests": {}, "referee": {"excess": 1, "ledger": [1], "parked": {"old": {"parkedAt": "2026-11-30 10:00", "why": "w", "start": 500, "equity": 480, "closed": [1, 2]}, "x-auto-2026-12-01": {"parkedAt": "2026-12-01", "closed": [1]}, "new": {"parkedAt": "2026-12-20 10:00", "closed": [1]}}}}
    HY.clean(m, "2026-12-22 00:00", lambda *_: None); P = m["referee"]["parked"]; assert "portfolio" not in m and "excess" not in m["referee"] and m["referee"]["ledger"] == [1] and P["old"]["closedN"] == 2 and "closed" not in P["old"] and P["new"]["closed"] == [1] and P["x-auto-2026-12-01"]["closed"] == [1] and archive.read("parked")[0]["closed"] == [1, 2]
    assert HY.clean(m, "2026-12-22 01:00", lambda *_: None) == ([], []) and len(archive.read("parked")) == 1
