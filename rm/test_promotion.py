"""owner, Dec 8: graduating recal, archiving accounts on promotion, retiring contestants"""
import sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rm import challengers as CH

def _R():
    return {"champ": {"cfg": dict(CH.CHAMP), "history": []},
            "chal": {"recal": {"what": "recal", "change": {"odds": "recal"}},
                     "blitz": {"what": "b", "acct": {"start": 500, "equity": 2400, "closed": [1, 2]}},
                     "kelly": {"what": "k", "acct": {"start": 500, "equity": 527, "closed": [1]}}}, "chalScores": {}}

def test_owner_promotion_changes_only_odds_and_archives():
    R = _R(); assert CH.promote(R, lambda *a: None) == "recal"
    cfg = R["champ"]["cfg"]; assert cfg["odds"] == "recal" and {k: v for k, v in cfg.items() if k != "odds"} == {k: v for k, v in CH.CHAMP.items() if k != "odds"}
    assert R["champ"]["prev"] == CH.CHAMP
    assert R["chal"]["blitz"]["acct"]["equity"] == 2400                       # the owner's experiment keeps running
    assert "acct" not in R["chal"]["kelly"] and any(k.startswith("kelly-before-recal") and v["equity"] == 527 for k, v in R["parked"].items())

def test_owner_promotion_applies_once():
    R = _R(); CH.promote(R, lambda *a: None); assert CH.promote(R, lambda *a: None) is None

def test_retired_not_in_registry():
    reg = CH.registry(None)
    for n in ("runner", "pairs", "online-slow", "without-trend", "lowbar"): assert n not in reg
    for n in ("recal", "online-fast", "kelly", "guard", "alloc", "blitz", "trend2"): assert n in reg or n in ("blitz",)
