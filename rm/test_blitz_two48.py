"""the +2% / 48 h exit in the paper exit race (owner yes, Dec 24 2026): same entry and size as the control, only the exit differs"""
import json, pandas as pd
from rm import blitz as BL
H = 3600; T0 = 1_700_000_000 // H * H; CFG = BL.ARMS["two48"]; SIG = {"coin": "X", "sd": -1, "prob": 0.7, "stop": 0.03}

def bars(first, prices):
    """hourly bars; every bar is flat at its price"""
    return {"X": pd.DataFrame([{"t": first + i * H, "O": p, "H": p, "L": p, "Cl": p} for i, p in enumerate(prices)])}

def opened():
    st = BL._step_arm("two48", CFG, None, bars(T0, [100.0]), [SIG], T0); assert len(st["open"]) == 1; return st

def test_same_entry_stop_and_size_as_the_control():
    a, b = opened()["open"][0], BL._step_arm("blitz_control", BL.ARMS["blitz_control"], None, bars(T0, [100.0]), [SIG], T0)["open"][0]
    assert all(a[k] == b[k] for k in ("coin", "sd", "t", "entry", "margin", "lev", "sl")) and a["margin"] == 150.0 and a["lev"] == 20
    assert (a["tgt"], a["hold"]) == (0.02, 48)

def test_blitz_target_does_not_close_it_but_two_percent_does():
    st = BL._step_arm("two48", CFG, opened(), bars(T0, [100.0, 98.8]), [], T0 + H); assert st["open"] and not st["closed"]
    st = BL._step_arm("two48", CFG, st, bars(T0, [100.0, 98.8, 97.9]), [], T0 + 2 * H); c = st["closed"][0]
    assert not st["open"] and c["why"] == "TP" and c["ret_pct"] == round(20 * (0.02 - BL.C.FEE) * 100, 2); json.dumps(st)

def test_stop_and_the_48_hour_limit():
    st = BL._step_arm("two48", CFG, opened(), bars(T0, [100.0, 103.1]), [], T0 + H); assert st["closed"][0]["why"] == "SL"
    st = BL._step_arm("two48", CFG, opened(), bars(T0, [100.0] * 48), [], T0 + 47 * H); assert st["open"]
    st = BL._step_arm("two48", CFG, st, bars(T0, [100.0] * 49), [], T0 + 48 * H); assert st["closed"][0]["why"] == "TIME"

def _t(i, r, pnl): return {"coin": "X", "side": "SHORT", "t_in": i * 3600, "t_out": i * 3600 + 600, "ret_pct": r, "pnl": pnl, "why": "TP"}

def _lab(arm, ctl):
    from rm import risklab as RL
    R = {}; RL.graduation({"referee": R, "blitz": {"arms": {"two48": arm, "blitz_control": ctl}}}, R, log=lambda *a: None); return R.get("labPending") or {}

def test_a_fuller_account_alone_never_wins_the_race():
    """same stretch: the control earns more per day in % of its margin, but stakes fewer dollars because its account is small"""
    ctl = {"closed": [_t(i, 2.0, 1.0) for i in range(40)], "maxDD": 56}; arm = {"closed": [_t(2 * i, 2.5, 3.75) for i in range(20)], "maxDD": 1}
    assert not _lab(arm, ctl)
    assert "two48" in _lab({"closed": [_t(2 * i, 5.0, 7.5) for i in range(20)], "maxDD": 1}, ctl)

def test_the_fall_is_compared_over_the_same_stretch():
    """the control's old 56% fall gives no licence: the arm's own fall since its first trade counts against the control's in that stretch"""
    ctl = {"closed": [_t(i, 1.0, 1.0) for i in range(40)], "maxDD": 56}
    arm = {"closed": [_t(2 * i, -60.0 if i in (3, 4) else 12.0, 3.0) for i in range(20)], "maxDD": 33}
    assert not _lab(arm, ctl)
