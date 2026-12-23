"""Dec 23: a side is judged on its last 30 separate market moves, and the page says what really switched it"""
import numpy as np, pytest
from rm import referee as RF, report as RP

H = 3600; T0 = 1_797_000_000 // 21600 * 21600
class J: coin = np.array([]); t = np.array([])
def row(move, k, y, side="short", ret=None): return {"t": T0 + move * 21600 + k, "coin": f"C{k}", "side": side, "y": y, "ret": (.0175 if y else -.03) if ret is None else ret, "be": .68, "prob": .73, "grade": "B", "stop": .03}
def judge(rows, ov=None):
    R = {"shadow": rows, "override": dict(ov or {}), "ledger": []}; RF._shadow_resolve(J, R, T0 + 400 * 21600); return R
def moves(n, per, win, start=0): return [row(start + m, k, int(((m * per + k) % 100) < win * 100)) for m in range(n) for k in range(per)]

def test_window_counts_moves_not_calls():
    R = judge(moves(50, 13, .8)); s = R["shadowStats"]["short"]; assert s["moves"] == 30 and s["recentN"] == 390 and s["from"] == T0 + 20 * 21600
def test_a_busy_side_always_reaches_a_verdict():
    """50 calls a day used to leave 8 or 9 moves in the window and wipe the verdict out"""
    R = judge(moves(40, 13, .4), {"short": {"live": True}}); assert R["override"]["short"]["live"] is False and R["shadowStats"]["short"]["moves"] == 30
def test_two_good_days_cannot_switch_a_losing_side_on():
    good = [row(30 + m, k, 1) for m in range(8) for k in range(13)]; R = judge(moves(30, 13, .5) + good); assert (R["override"].get("short") or {}).get("live") is not True
def test_a_lasting_good_record_switches_it_on(): assert judge(moves(40, 10, .9))["override"]["short"]["live"] is True
def test_under_ten_moves_no_verdict(): assert "short" not in judge(moves(9, 13, .9), {"short": {"live": True}})["override"]
def test_quiet_side_keeps_its_whole_record(): s = judge([row(m * 3, 0, m % 2, "long") for m in range(12)])["shadowStats"]["long"]; assert s["moves"] == s["recentN"] == 12
def test_window_edge(): d = moves(31, 2, .5); assert len(RF._last_moves(d)) == 60 and RF._last_moves([]) == [] and RF._last_moves(d[:3]) == d[:3]

def state(**k): return {"regimeNow": "down-wild", "model": {"short": {"off": False, "live": False, "why": "too few exam trades (3)", "exam": {"trades": 3, "win": 66.7, "monthly": 3.21}}}, "override": {}, "regimeOverride": {}, "callRateBySide": {"short": {"A": 0, "B": 50}}, "shadowStats": {"short": {"hit": .85, "be": .7, "avg": .95, "moves": 9, "hitMoves": .79}}, **k}
def test_page_names_the_real_reason_and_the_real_way_back():
    s = RP.side_switch(state())["short"]; assert s["source"] == "exam" and "too few exam trades" in s["reason"] and "85%" not in s["reason"] and "counts from 10 moves" in s["back"] and "15 separate market moves" in s["back"]
    s = RP.side_switch(state(override={"short": {"live": False, "why": "live shadow record below break-even: 180 calls"}}))["short"]; assert s["source"] == "overall" and s["reason"].startswith("live shadow record below") and "not growing" not in s["back"]
    s = RP.side_switch(state(regimeOverride={"short": {"down-wild": {"live": True, "n": 16, "hit": .8, "be": .68, "avg": .5}}}))["short"]; assert s["on"] and s["back"] == ""
    s = RP.side_switch(state(regimeOverride={"short": {"down-wild": {"live": False, "n": 31, "hit": .5, "be": .68, "avg": -.5}}}))["short"]; assert "31 separate market moves" in s["reason"] and "both beats break-even and earns on average" in s["back"]
    s = RP.side_switch(state(regimeNow=None, shadowStats={}))["short"]; assert s["back"].startswith("It comes back when the overall record") and "79%" in RP.side_switch(state())["short"]["back"]

# ── found by the independent review ──
def led(move, k, y): x = row(move, k, y); return {**x, "cp": {"champion": {"g": "B", "p": .73}}, "coin": f"L{k}"}
def test_a_quiet_side_never_falls_back_on_old_wins():
    """wins in the old scorecard, losses in the ledger; then the ledger drops its rows: the losses must stay in the record"""
    old = moves(30, 6, .95); R = {"shadow": old, "override": {}, "ledger": [led(40 + m * 4, k, int(k < 5)) for m in range(28) for k in range(12)]}
    RF._shadow_resolve(J, R, T0 + 400 * 21600); a = dict(R["shadowStats"]["short"]); assert R["override"]["short"]["live"] is False and a["from"] >= T0 + 28 * 21600
    R["ledger"] = []; RF._shadow_resolve(J, R, T0 + 400 * 21600); assert R["shadowStats"]["short"] == a and R["override"]["short"]["live"] is False
def test_kept_calls_are_not_counted_twice_and_stay_small():
    R = {"shadow": [], "override": {}, "sideRecordFrom": {"long": 0, "short": 0}, "ledger": [led(m * 4, k, 1) for m in range(100) for k in range(5)]}
    for _ in range(3): RF._shadow_resolve(J, R, T0 + 900 * 21600)
    assert len(R["sideCalls"]["short"]) == 60 * 5 and R["shadowStats"]["short"]["recentN"] == 150
def test_the_brake_switches_a_good_side_off_after_ten_bad_moves_but_never_on():
    R = judge(moves(30, 13, .95) + moves(10, 13, .5, 30)); s = R["shadowStats"]["short"]; assert s["hit"] > s["be"] and s["fast"]["bad"] and R["override"]["short"]["live"] is False and "last 10 separate" in R["override"]["short"]["why"]
    assert not RF.side_live(R, "short", {"off": False, "live": True}, "up-calm"); R = judge(moves(30, 13, .5) + moves(10, 13, 1.0, 30)); assert (R["override"].get("short") or {}).get("live") is not True
def test_five_bad_moves_are_not_enough(): assert judge(moves(30, 13, .95) + moves(5, 13, .5, 30))["override"]["short"]["live"] is True
