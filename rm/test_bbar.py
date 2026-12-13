"""Owner decision card 'bbar:raise': shows only while the B bar sits below break-even + adj; Approve only records (R['bbarChange'])"""
import json, time, calendar
from rm import bbar as BB, challengers as CH, decisions as DC, report as RP, truth as TR

AT = "2026-12-13 10:00"
NOW = calendar.timegm(time.strptime("2026-12-13 20:00", "%Y-%m-%d %H:%M"))

def mk(adj_short=0.041, proven=True):
    return {"regimeNow": "down-calm", "model": {"short": {"margin": 0.1}, "long": {"margin": 0.04}},
            "adapt2": {"short": {"marginAdj": adj_short}, "long": {"marginAdj": 0.0}},
            "regimeOverride": {"short": {"down-calm": {"live": proven}}}, "ledger": []}

def decide(monkeypatch, ok=None, no=None):
    monkeypatch.setattr(CH, "_owner_decisions", lambda: (ok or {}, no or {}))
    monkeypatch.setattr(BB, "_age_days_", lambda at: 1.0)

def keys(R): return [n["key"] for n in RP.needs(R, {})]

def test_problem_numbers_and_card_appears_and_disappears():
    R = mk(); S = BB.sides(R)
    assert S["short"]["problem"] and abs(S["short"]["ladder"] - 0.03525) < 1e-6 and not S["long"]["problem"]
    assert "bbar:raise" in keys(R) and "bbar:raise" in TR.expected({"referee": R})["needs"]
    R = mk(adj_short=0.02); assert "bbar:raise" not in keys(R) and "bbar:raise" not in TR.expected({"referee": R})["needs"]   # half the margin covers it
    R = mk(adj_short=0.041, proven=False); assert "bbar:raise" not in keys(R)            # not proven: mg 0.141, half = 0.0705 > 0.041

def test_card_text_plain_and_numbers_from_state():
    R = mk(); t = BB.card_text(R)
    assert "4.1 points" in t and "3.5 points" in t and "shorts" in t and "does not raise the long bar" in t
    assert "only records" in t and "Monday" in t and "30% margin at 20x" in t
    n = [n for n in RP.needs(R, {}) if n["key"] == "bbar:raise"][0]; assert [b[0] for b in n["btn"]] == ["Approve", "Decline"]

def test_approve_recorded_with_receipt_used_once_and_card_goes(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R, log=lambda *_: None); BB.apply_approvals(R, log=lambda *_: None)
    assert R["bbarChange"] == {"approvedAt": AT, "state": "waiting for Monday's release"} and len(R["approvalLog"]) == 1
    assert R["approvalLog"][0]["outcome"].startswith("waiting for Monday's release")
    assert "bbar:raise" not in keys(R) and "bbar:raise" not in TR.expected({"referee": R})["needs"]
    json.dumps(R)

def test_not_proposed_expired_and_newest_wins(monkeypatch):
    R = mk(adj_short=0.0); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R)
    assert "bbarChange" not in R and "no longer proposed" in R["approvalLog"][-1]["outcome"]
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); monkeypatch.setattr(BB, "_age_days_", lambda at: 15.0); BB.apply_approvals(R)
    assert "bbarChange" not in R and R["approvalLog"][-1]["outcome"].startswith("expired")

def test_decline_withdraws_and_hides_card_for_14_days(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-13 11:00"}); BB.apply_approvals(R)
    assert R["bbarChange"]["state"] == BB.WITHDRAWN                                           # nothing downstream may act on it
    R2 = mk(); R2["bbar"] = {"declined": {"bbar:raise": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}}; assert "bbar:raise" not in keys(R2)
    R3 = mk(); R3["bbar"] = {"declined": {"bbar:raise": "2020-01-01 00:00"}}; assert "bbar:raise" in keys(R3)    # old decline: back
    R4 = mk(); decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": AT}); BB.apply_approvals(R4)
    assert "bbarChange" not in R4 and R4["approvalLog"][-1]["outcome"].startswith("withdrawn")

def test_watchdog_treats_it_as_waiting(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R)
    ents = [{"kind": "approve", "name": "bbar:raise", "at": AT, "issue": 1}]; f = lambda p: [] if p.startswith("issues") else {"workflow_runs": []}
    d = DC.update(R, now=NOW, log=lambda *_: None, fetch=f, ents=ents); assert d["list"][0]["state"] == "waiting" and not d["problems"]
    R["approvalLog"] = []                                                                      # receipt rotated out: still waiting
    d = DC.update(R, now=NOW + 86400, log=lambda *_: None, fetch=f, ents=ents); assert d["list"][0]["state"] == "waiting" and not d["problems"]

def test_effect_only_for_problem_side_and_update_is_plain_types():
    R = mk(); T = 1797000000
    R["ledger"] = [{"t": T + i * 7 * 3600, "coin": f"C{i}", "side": "short", "prob": 0.7, "be": 0.65, "y": 1 if i % 2 else 0, "ret": 0.01 if i % 2 else -0.01, "nfor": 2, "nag": 1, "unf": False} for i in range(30)]
    R["recal"] = {}
    BB.update(R, log=lambda *_: None); json.dumps(R["bbar"])
    assert R["bbar"]["sides"]["short"]["problem"] and (R["bbar"].get("effect") is None or set(R["bbar"]["effect"]["sides"]) <= {"short", "long"})
