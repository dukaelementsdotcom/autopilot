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
    for n in ("runner", "pairs", "online-slow", "without-trend", "lowbar", "blitz-smart", "shape", "statebar", "tide", "trend2", "kelly", "guard", "alloc", "weekpace"): assert n not in reg
    for n in ("recal", "online-fast", "blitz", "active", "climate-side"): assert n in reg or n in ("blitz",)

def test_recal_no_cliff_beyond_data(monkeypatch):
    import numpy as np
    from rm import integrity as IG
    H = 3600; rng = np.random.default_rng(1); L = []
    for i in range(3000):
        p = float(rng.uniform(0.45, 0.70)); L.append({"side": "long", "t": i * 6 * H, "prob": p, "y": int(rng.random() < p - 0.05)})
    L += [{"side": "long", "t": (3000 + i) * 6 * H, "prob": 0.74, "y": 1} for i in range(3)]          # a few lucky high-odds wins
    R = {}; monkeypatch.setattr(IG, "_scored", lambda R_: L)      # (was a permanent replacement that leaked into later tests)
    IG.fit_recal(R, lambda *a: None)
    assert abs(IG.recal_prob(R, "long", 0.80) - 0.80) < 1e-9 and IG.recal_prob(R, "long", 0.75) <= 0.76

def test_previous_is_old_arbiter_with_upgrades():
    R = _R(); CH.promote(R, lambda *a: None)
    assert CH.cfg_of(R, "previous") == {**CH.CHAMP, **CH.UPGRADES}
    assert R["chal"]["blitz"]["acct"]["switches"][-1]["what"].startswith("the Arbiter's setting changed: recal")
