"""Phase E (d): the retired strategies' signals (orb, donchian, plumbing) as data families with one door each."""
import numpy as np, pandas as pd
from rm import signals as SG, challengers as CH, layers as LY, lanes as LN
from rm.test_breakout_longs import bars, FakeJ, D0, H

def _J_with_london_break(down=False):
    T, O, Hh, Ll, Cc = bars(5, 0.0); r = int(np.searchsorted(T, D0 + 7 * H)); Hh[r], Ll[r] = 101.0, 99.0
    Cc[r + 1] = 100.0; Cc[r + 2] = 98.5 if down else 101.5
    J = FakeJ({"ETH": (T, O, Hh, Ll, Cc)}); J.t = np.array([int(T[r + 3])]); return J

def test_orb_door_both_directions_and_no_lookahead():
    up, dn = _J_with_london_break(), _J_with_london_break(down=True)
    assert SG.value("orb", up, 0) == 1.0 and SG.value("orb", dn, 0) == -1.0
    raw = np.array([0.6])
    pl, ps = SG.prob_rows("orb", "long", up, [0], raw)[0], SG.prob_rows("orb", "short", up, [0], raw)[0]
    assert pl > 0.6 > ps                                                # an upside break raises long odds, lowers short odds
    J = _J_with_london_break(); J.t = np.array([int(J.t[0]) - H])       # one hour earlier the break had not closed yet
    assert SG.value("orb", J, 0) == 0.0

def test_plumbing_votes_from_panel_columns():
    J = FakeJ({"ETH": bars(5, 0.0)}); J.P = pd.DataFrame({"coin": ["ETH"], "t": J.t, "w_btcnet": [-3.0], "w_c_div24": [0.1], "tk1": [-0.2]})
    assert abs(SG.value("plumbing", J, 0) - (1 + 1 - 1) / 3) < 1e-9

def test_signal_families_race_in_the_arbiter_lane():
    reg = CH.registry(None)
    for n in ("orb", "donchian", "plumbing"):
        assert reg[f"sig-{n}"][0] == {"odds": f"sig:{n}"} and reg[f"sig-{n}"][2] == "odds"
        assert LY.is_family(f"sig-{n}") and LN.lane_of(f"sig-{n}", {"kind": "odds"}) == "arbiter"

def test_door_used_by_referee(monkeypatch):
    from rm import referee as RF
    J = _J_with_london_break(); p = RF.odds_door("sig:orb", "long", J, np.array([0]), {}, None, np.array([0.6]))
    assert p is not None and p[0] > 0.6 and RF.odds_door("sig:nope", "long", J, np.array([0]), {}, None, np.array([0.6])) is None

def test_backfill_once_and_merged_when_reading(tmp_path, monkeypatch):
    from rm import config as C, integrity as IG
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); LY.SIG_CACHE.clear()
    J = _J_with_london_break(); t = int(J.t[0])
    R = {"chal": {"sig-orb": {"kind": "odds"}}, "ledger": [{"t": t, "coin": "ETH", "side": "long", "prob": 0.6, "y": 1, "cp": {}},
                                                          {"t": t, "coin": "ETH", "side": "short", "prob": 0.6, "y": 0, "cp": {"sig-orb": {"p": 0.5}}}]}
    assert SG.backfill(R, J, log=lambda *_: None) == 1 and SG.backfill(R, J, log=lambda *_: None) == 0
    rows = IG._scored(R); lo = [x for x in rows if x["side"] == "long"][0]; sh = [x for x in rows if x["side"] == "short"][0]
    assert lo["cp"]["sig-orb"]["p"] > 0.6 and sh["cp"]["sig-orb"]["p"] == 0.5          # recorded opinions are never overwritten
    assert R["ledger"][0]["cp"] == {}                                                  # the working ledger itself is untouched

def test_missing_bars_are_reported_not_silent():
    from rm import referee as RF
    RF.DOOR_ERRORS.clear(); J = _J_with_london_break(); J.coin = np.array(["NOPE"])
    assert SG.prob_rows("orb", "long", J, [0], np.array([0.6])) is None and "sig:orb" in RF.DOOR_ERRORS
    RF.DOOR_ERRORS.clear()

def test_research_rule_families_fire_only_inside_all_ranges_and_report_missing():
    J = FakeJ({"ETH": bars(5, 0.0)})
    J.P = pd.DataFrame({"coin": ["ETH"] * 3, "t": [0, 1, 2], "p_stab7": [0.9, 0.9, 0.5], "p_r24": [0.1, 0.1, 0.1],
                        "p_u_crowd_vs_smart_div_f3f0": [0.8, 0.5, 0.8], "p_oiz": [0.2, 0.2, 0.2]})
    assert SG.value("rule232", J, 0) == 1.0 and SG.value("rule232", J, 1) == 0.0 and SG.value("rule232", J, 2) == 0.0
    assert SG.value("rule439", J, 0) == 1.0 and SG.value("rule439", J, 2) == 0.0
    raw = np.array([0.6, 0.6]); pl = SG.prob_rows("rule439", "long", J, [0, 2], raw); ps = SG.prob_rows("rule439", "short", J, [0, 2], raw)
    assert pl[0] > 0.6 and abs(pl[1] - 0.6) < 1e-9 and ps[0] < 0.6                     # fires: long odds up, short odds down; silent: unchanged
    from rm import referee as RF
    RF.DOOR_ERRORS.clear(); J.P.loc[1, "p_oiz"] = np.nan
    assert SG.value("rule439", J, 1) == 0.0 and SG.prob_rows("rule439", "long", J, [0, 1], raw) is not None and not RF.DOOR_ERRORS   # a gap in one row = no vote, no door error
    assert "u_crowd_vs_smart_div_f3f0" in SG.PINNED_BLOCKS
    J.P = J.P.drop(columns=["p_oiz"])
    assert SG.prob_rows("rule439", "long", J, [0], np.array([0.6])) is None and "sig:rule439" in RF.DOOR_ERRORS
    RF.DOOR_ERRORS.clear()

def test_research_rule_families_race_in_the_arbiter_lane():
    reg = CH.registry(None)
    for n in ("rule232", "rule439"):
        assert reg[f"sig-{n}"][0] == {"odds": f"sig:{n}"} and LY.is_family(f"sig-{n}") and LN.lane_of(f"sig-{n}", {"kind": "odds"}) == "arbiter"
