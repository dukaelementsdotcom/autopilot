"""Dec 9: the risk search (sizing and exits) - exit mechanics, one-at-a-time compounding, honest split, graduation."""
import numpy as np
from rm import risklab as RL, config as C

H = 3600

def path(n, entry=100.0, highs=None, lows=None, closes=None):
    Hh = np.full((n, 72), entry); Ll = Hh.copy(); Cl = Hh.copy()
    return Hh, Ll, Cl

def test_stop_checked_first_and_time_exit():
    Hh, Ll, Cl = path(3)
    Hh[0, 2] = 103; Ll[0, 2] = 97          # long: both touched in bar 2 -> stop first
    Hh[1, 4] = 103                          # long: target in bar 4
    Cl[2, 5] = 101                          # long: nothing touched -> time exit at the close of bar 5 (hold 6)
    raw, used = RL.first_exit(Hh, Ll, Cl, np.full(3, 100.0), np.ones(3), np.full(3, .02), np.full(3, .02), 6)
    assert np.allclose(raw, [-.02, .02, .01]) and list(used) == [3, 5, 6]

def test_short_side_and_missing_bars():
    Hh, Ll, Cl = path(1); Hh[0, 3:] = np.nan; Ll[0, 3:] = np.nan; Cl[0, 3:] = np.nan; Cl[0, 2] = 98
    raw, used = RL.first_exit(Hh, Ll, Cl, np.array([100.0]), -np.ones(1), np.array([.05]), np.array([.05]), 48)
    assert abs(raw[0] - .02) < 1e-9 and used[0] == 3                    # the last real close, not a made-up price

def test_one_trade_at_a_time_and_compounding():
    E = {"t": np.array([0, H, 10 * H])}
    raw = np.array([.02, .02, .02]); used = np.array([5, 5, 5]); lev = np.array([10, 10, 10])
    s = RL.simulate(E, raw, used, lev, 0.5)
    assert s["trades"] == 2                                               # the second call came while the first was open
    g = 0.5 * 10 * (0.02 - C.FEE); assert abs(s["growthPct"] - ((1 + g) ** 2 - 1) * 100) < 0.2

def test_full_loss_capped_at_margin():
    E = {"t": np.array([0])}; s = RL.simulate(E, np.array([-.5]), np.array([1]), np.array([20]), 0.3)
    assert abs(s["growthPct"] + 30) < 0.01

def synth(n=400, edge=0.0, seed=0):
    rng = np.random.default_rng(seed); t = np.arange(n) * 6 * H; e = np.full(n, 100.0); sd = np.where(rng.random(n) < .5, 1.0, -1.0)
    steps = rng.normal(edge, 0.006, (n, 72)) * sd[:, None]; Cl = 100 * np.exp(np.cumsum(steps, 1)); Hh = Cl * 1.002; Ll = Cl * 0.998
    return {"t": t, "sd": sd, "stop": np.full(n, .02), "entry": e, "H": Hh, "L": Ll, "C": Cl, "from": 0, "to": int(t.max())}

def test_noise_is_not_sold_as_a_sweet_spot():
    out = RL.search(synth(edge=0.0), log=lambda *a: None)
    assert out["n"] == len(RL.grid()) and out["blitz"]["cfg"] == RL.BLITZ
    assert not out["beatsBlitz"] or out["pick"]["second"]["monthlyPct"] > out["blitz"]["second"]["monthlyPct"]

def test_graduation_queue():
    arm = {"label": "x", "maxDD": 10, "closed": [{"t_in": 200 + k, "ret_pct": 20.0, "pnl": 2.0} for k in range(20)]}
    ctl = {"label": "control", "maxDD": 15, "closed": [{"t_in": 200, "ret_pct": 10.0, "pnl": 1.0} for _ in range(6)]}     # Dec 12 review: judged against the control arm (Blitz's exits, same simulation)
    mem = {"blitz": {"arms": {"a": arm, "b": {**arm, "closed": arm["closed"][:5]}, "blitz_control": ctl}}}
    R = {"chal": {"blitz": {"acct": {"maxDD": 15, "closed": []}}}}
    RL.graduation(mem, R, log=lambda *a: None)
    assert list(R["labPending"]) == ["a"] and R["labPending"]["a"]["perTrade"] == 20.0
    ctl["closed"] = [{"t_in": 200, "ret_pct": 50.0, "pnl": 5.0} for _ in range(6)]
    RL.graduation(mem, R, log=lambda *a: None); assert R["labPending"] == {}
    ctl["closed"] = [{"t_in": 200, "ret_pct": 10.0, "pnl": 1.0} for _ in range(60)]     # better per trade but less a DAY than control: no card
    RL.graduation(mem, R, log=lambda *a: None); assert R["labPending"] == {}
