"""Phase E (owner decisions Dec 13): no sizing in the Arbiter, exit arms in the Arbiter lane, AI agent team retired."""
import os, types, numpy as np
from rm import referee as RF, challengers as CH, lanes as LN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _fake(prob=0.8, grade="A"):
    J = types.SimpleNamespace(O=np.array([100.0]), t=np.array([1_797_000_000]), coin=np.array(["ETH"]), dvol=np.array([0.02]))
    B = {"sides": {"short": {"base": 0.6}}}
    S = {"short": {"fams": {"trend": np.array([0.7]), "flow": np.array([0.65]), "mood": np.array([0.6])}}}
    A = {"cash": 500.0, "start": 500.0, "equity": 500.0, "open": [], "closed": [], "decisions": []}
    return J, B, S, A, ("short", grade, prob, 0.0)

def _risk_pct(cfg, R=None, grade="A"):
    J, B, S, A, best = _fake(grade=grade)
    RF._open(J, B, A, 0, best, 0.03, 0.7, S, 0, [], "2026-12-13 03:00", R, {**cfg, "_budget": 0.10})
    return A["open"][-1]["riskPct"]

def test_flat_size_ignores_grade_adapt_and_events(monkeypatch):
    R = {"adapt": {"short": {"riskMult": 1.5}}}
    from rm import events as EV
    monkeypatch.setattr(EV, "size_mult", lambda *a, **k: 0.5)
    a = _risk_pct({"flat": True, "events": True}, R, "A"); b = _risk_pct({"flat": True}, None, "B")
    assert a == b == round(RF.FLAT_RISK * 100, 2)
    assert _risk_pct({}, R, "A") != a                                         # without the flag the old grade sizing applies (riskMult is now 1.0 everywhere)

def test_active_record_cfg_is_flat_and_events_off():
    R = {"champ": {"cfg": {**CH.CHAMP, "odds": "recal", "events": True, "active": True}}, "chal": {"active": {"kind": "record", "change": {"active": True}}}}
    c = CH.cfg_of(R, "active")
    assert c["flat"] is True and c["events"] is False and c["size"] == "fixed"
    assert CH.CHAMP["flat"] is False and RF.CHAMP_DEFAULT["flat"] is False

def test_no_sizing_rule_switches_events_off_once_with_receipt():
    R = {"champ": {"cfg": {**CH.CHAMP, "odds": "recal", "events": True, "active": True}, "history": []},
         "approvalLog": [{"name": "events-aware", "at": "2026-12-12 09:50", "outcome": "applied 2026-12-12 22:34", "checked": "x"}]}
    assert CH.apply_no_sizing_rule(R, log=lambda *_: None)
    assert R["champ"]["cfg"]["events"] is False and R["champ"]["cfg"]["odds"] == "recal"
    h = R["champ"]["history"][-1]; assert h["undone"] == "events-aware" and "owner's rule" in h["evidence"]
    r = R["approvalLog"][0]; assert r["outcome"].startswith("applied") and "SUPERSEDED" in r["outcome"] and len(R["approvalLog"]) == 1
    assert not CH.apply_no_sizing_rule(R, log=lambda *_: None) and len(R["champ"]["history"]) == 1      # once only

def test_adapt_has_no_size_multiplier():
    sh = [{"t": 1_797_000_000 + k * 7 * 3600 * 24, "coin": f"C{k}", "side": "short", "y": 1, "ret": 0.02, "prob": 0.7, "be": 0.6, "reg": "down-calm"} for k in range(15)]
    R = {"shadow": sh, "ledger": []}
    RF.adapt(R)
    a = R["adapt"].get("short")
    assert a and a["riskMult"] == 1.0 and "size" not in a["why"]

def test_exit_arms_are_in_the_arbiter_lane():
    assert LN.EXIT_ARMS_LANE == "arbiter" and "EXIT ARMS" in LN.__doc__
    from rm import blitz
    assert blitz.FIXED_MARGIN == LN.BLITZ_MARGIN and blitz.FIXED_LEV == LN.BLITZ_LEV            # one size for every arm, never under test

def test_agent_team_and_evolution_retired():
    wf = os.path.join(ROOT, ".github", "workflows")
    assert "cron" not in open(os.path.join(wf, "agent_team.yml")).read()
    assert "evolve.yml" not in open(os.path.join(wf, "research.yml")).read()
    assert "evolve.yml" not in open(os.path.join(ROOT, "rm", "overseer.py")).read()

def test_flat_never_shrinks_takes_no_add_on_and_ignores_risk_override():
    J, B, S, A, best = _fake()
    RF._open(J, B, A, 0, best, 0.03, 0.7, S, 0, [], "x", None, {"flat": True, "_budget": 0.001})
    assert not A["open"]                                                         # no room for the full flat size -> skipped
    RF._open(J, B, A, 0, best, 0.03, 0.7, S, 0, [], "x", None, {"flat": True, "_budget": 0.10, "_risk": 0.06})
    p = A["open"][-1]; assert p["riskPct"] == round(RF.FLAT_RISK * 100, 2) and p["noadd"] is True

def test_events_aware_stays_retired_after_the_rule():
    R = {"champ": {"cfg": {**CH.CHAMP, "odds": "recal", "active": True, "events": False}}}
    assert "events-aware" not in CH.registry(None) and "events-aware" in CH.PARKED
