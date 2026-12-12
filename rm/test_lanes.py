"""owner's two lanes (Dec 11 plan, built Dec 12): what may race, what may promote, the fixed Blitz size, and the one Arbiter"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rm import challengers as CH, lanes as LN, blitz as BL, risklab as RL

def test_lane_membership():
    for n in ("witness-flows", "full-data", "online-fast", "without-trend", "recal", "climate-side", "flow-confirm"): assert LN.lane_of(n) == "arbiter", n
    for n in ("active", "blitz"): assert LN.lane_of(n) == "record"
    for n in ("orb-long", "donchian-long", "plumbing-long", "vol-target", "kelly", "events-aware", "previous"): assert LN.lane_of(n, {"kind": "policy"}) == "retired", n

def test_registry_races_only_the_lanes():
    reg = CH.registry(None)
    for n in ("orb-long", "donchian-long", "plumbing-long", "vol-target"): assert n not in reg
    for n, (ch, what, kind) in reg.items():
        assert LN.lane_of(n, {"kind": kind}) in ("arbiter", "record") or n in LN.GRANDFATHERED, n

def test_only_arbiter_lane_promotes():
    assert LN.promotable("witness-flows") and LN.promotable("climate-side")
    assert not LN.promotable("blitz") and not LN.promotable("active") and not LN.promotable("orb-long", {"kind": "policy"})
    assert LN.promotable("events-aware", {"kind": "policy"}, "2026-12-12 09:50") and not LN.promotable("events-aware", {"kind": "policy"}, "2026-12-20 09:50")
    R = {"champ": {"cfg": dict(CH.CHAMP), "history": []}, "chal": {"blitz": {"kind": "record", "acct": {}}}, "chalScores": {"blitz": {"ready": True, "better": True, "bets": 99}}}
    od = CH._owner_decisions; op = CH.OWNER_PROMOTIONS; CH._owner_decisions = lambda: ({}, {}); CH.OWNER_PROMOTIONS = []
    try: assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = od; CH.OWNER_PROMOTIONS = op
    assert not R.get("promotionPending") and R["champ"]["cfg"] == CH.CHAMP

def test_records_survive_sync_and_retired_accounts_are_archived():
    R = {"champ": {"cfg": {**CH.CHAMP, "active": True, "events": True}}, "chal": {
        "active": {"kind": "policy", "change": {"active": True}, "acct": {"start": 500, "equity": 505, "closed": [1]}},
        "orb-long": {"kind": "policy", "change": {"spec": "orb-long"}, "acct": {"start": 500, "equity": 500, "closed": []}}}}
    CH.sync(R, None)
    assert R["chal"]["active"]["acct"]["equity"] == 505 and R["chal"]["active"]["kind"] == "record"
    assert "orb-long" not in R["chal"] and any(k.startswith("orb-long-retired") for k in R["parked"])
    assert "blitz" in R["chal"] and R["chal"]["blitz"]["kind"] == "record"

def test_blitz_lab_size_is_fixed():
    assert (BL.FIXED_MARGIN, BL.FIXED_LEV) == (LN.BLITZ_MARGIN, LN.BLITZ_LEV) == (0.30, 20)
    from rm import shorts as SH; assert (SH.BLITZ_MARGIN, SH.BLITZ_LEV) == (0.30, 20)
    for k, a in BL.ARMS.items(): assert "margin" not in a and "lev" not in a, k
    import pandas as pd
    c = {"X": pd.DataFrame({"t": [0], "O": [1.0], "H": [1.0], "L": [1.0], "Cl": [1.0]})}
    for k, a in BL.ARMS.items():
        st = BL._step_arm(k, a, None, c, [{"coin": "X", "sd": -1, "prob": 0.7, "stop": 0.02}], 0)
        p = st["open"][0]; assert p["lev"] == 20 and abs(p["margin"] - 150.0) < 1e-9, k
    assert "blitz_control" in BL.ARMS and BL.ARMS["blitz_control"]["tgt"] == 0.01125
    st = BL._step_arm("vol_target", BL.ARMS["vol_target"], None, c, [{"coin": "X", "sd": -1, "stop": 0.02}], 0); assert abs(st["open"][0]["tgt"] - 0.016) < 1e-9

def test_risk_search_never_varies_size():
    assert all(g["margin"] == 0.3 and g["lev"] == 20 for g in RL.grid())
    assert all(s * 0.04 * 20 <= 0.9 for s in RL.STOPX)                 # leverage is never cut below 20x by the loss cap
    assert RL.arm_cfg({"riskLab": {"beatsBlitz": True, "pick": {"cfg": {"margin": 0.5, "lev": 10, "roe": 0.4, "stopx": 1.0, "hold": 24}}}}) is None

def test_one_arbiter_account_is_the_active_record():
    R = {"chal": {"active": {"acct": {"equity": 505}}}}; assert LN.arbiter_acct(R)["equity"] == 505 and LN.arbiter_acct({}) is None
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "referee.py")).read()
    assert 'n == "champion": continue' in src and 'archive.keep("retired_account"' in src and 'R.pop("acct", None)' in src
    assert "R[\"acct\"] = new_acct" not in src                          # the one-a-day account is never re-created

def test_fast_lane_never_skips_without_the_old_account():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fast.py")).read()
    assert 'if not R.get("acct"): print' not in src and 'R["acct"].get(' not in src

def test_records_never_popped_even_if_rejected():
    R = {"champ": {"cfg": dict(CH.CHAMP)}, "chal": {"blitz": {"kind": "record", "change": {"spec": "blitz"}, "acct": {"start": 500, "equity": 2389, "closed": []}}},
         "chalFutile": {"blitz": {"until": 9e18, "why": "x"}}}
    CH.sync(R, None); assert R["chal"]["blitz"]["acct"]["equity"] == 2389

def test_rebase_since_birth_from_arbiter_record():
    R = {"chal": {"active": {"acct": {"start": 500, "curve": [[100, 500.0], [200, 510.0]]}}, "climate-side": {"acct": {"bornT": 150, "champAtBirth": 608.83}}}}
    LN.rebase_once(R, lambda *a: None); assert R["chal"]["climate-side"]["acct"]["champAtBirth"] == 500.0
    R["chal"]["climate-side"]["acct"]["champAtBirth"] = 1; LN.rebase_once(R, lambda *a: None); assert R["chal"]["climate-side"]["acct"]["champAtBirth"] == 1   # once only
