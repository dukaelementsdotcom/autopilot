"""Breakout-long contestants (owner, Dec 10): orb-long and donchian-long. No look-ahead: only bars before the decision hour."""
import numpy as np, pandas as pd
from rm import longs as LG, referee as RF

H, DAY = 3600, 86400
D0 = 1_796_000_000 // DAY * DAY

def bars(n_days=70, drift=0.0005):
    T = np.arange(D0 - n_days * DAY, D0 + DAY, H, dtype=np.int64)
    C = 100 * np.exp(np.cumsum(np.full(len(T), drift)))
    return T, C.copy(), C * 1.002, C * 0.998, C.copy()

def test_orb_first_close_above_the_london_range():
    T, O, Hh, Ll, Cc = bars(5, 0.0)
    r = int(np.searchsorted(T, D0 + 7 * H)); Hh[r], Ll[r] = 101.0, 99.0
    Cc[r + 1] = 100.5; Cc[r + 2] = 101.5                       # the 2nd hour after the range closes above it
    assert LG.orb_signal(T, Hh, Ll, Cc, r + 3) == ("London", 101.0, 99.0)
    assert LG.orb_signal(T, Hh, Ll, Cc, r + 4) is None         # not the first close above any more
    Cc[r + 1] = 101.2; assert LG.orb_signal(T, Hh, Ll, Cc, r + 3) is None   # it had already broken an hour earlier

def test_orb_ignores_late_breaks():
    T, O, Hh, Ll, Cc = bars(5, 0.0)
    r = int(np.searchsorted(T, D0 + 13 * H)); Hh[r] = 101.0; Cc[r + 1:r + 4] = 100.0; Cc[r + 4] = 102.0
    assert LG.orb_signal(T, Hh, Ll, Cc, r + 5) is None          # 4 hours after the range: too late

def test_donchian_first_break_only():
    T, O, Hh, Ll, Cc = bars(5, 0.0); j = 100
    Cc[j - 1] = 101.0
    top, low = LG.donchian_signal(Hh, Ll, Cc, j); assert top == float(Hh[j - 21:j - 1].max()) and low == float(Ll[j - 10:j].min())
    Cc[j] = 101.5; Hh[j - 1] = 101.2
    assert LG.donchian_signal(Hh, Ll, Cc, j + 1) is None        # the hour before had already broken out

class FakeJ:
    def __init__(self, data):
        self.data = data; coins = list(data)
        self.coin = np.array(coins); self.t = np.full(len(coins), D0 + 10 * H); self.O = np.array([data[c][1][int(np.searchsorted(data[c][0], D0 + 10 * H))] for c in coins])
        self.dvol = np.full(len(coins), 0.02); self.P = pd.DataFrame({"coin": coins, "t": self.t})
    def _bars(self, coin): return self.data[coin]

def test_orb_long_opens_a_trade_with_its_own_stop_target_and_hold(monkeypatch):
    btc = bars(); eth = bars()
    T, O, Hh, Ll, Cc = eth; r = int(np.searchsorted(T, D0 + 7 * H)); base = Cc[r]
    Hh[r], Ll[r] = base * 1.004, base * 0.994; Cc[r + 1] = base * 1.001; Cc[r + 2] = base * 1.006; O[r + 3] = base * 1.007
    J = FakeJ({"BTC": btc, "ETH": eth}); calls = []
    def fake_open(J_, B, A, i, sig, stp, be, S, pos, fams, now, R, cfg, T=None, Hz=None, ctx=None):
        calls.append({"coin": J_.coin[i], "stp": stp, "T": T}); A["open"].append({"coin": str(J_.coin[i]), "t": D0 + 10 * H})
    monkeypatch.setattr(RF, "_open", fake_open)
    A = {"open": [], "closed": []}; R = {}
    LG.trade("orb-long", J, {"sides": {"long": {}}}, R, A, np.array([0, 1]), {"long": {"prob": np.array([0.6, 0.6])}}, [1], "now", D0 + 10 * H, {})
    assert calls and calls[0]["coin"] == "ETH" and abs(calls[0]["T"] - 2 * calls[0]["stp"]) < 1e-12
    assert A["open"][-1]["maxHold"] == 12 and A["open"][-1]["fullExit"] and "London" in A["open"][-1]["why"]

def test_no_breakout_long_against_the_trend(monkeypatch):
    btc = bars(drift=-0.0005); eth = bars()                     # Bitcoin falling: no breakout longs
    T, O, Hh, Ll, Cc = eth; r = int(np.searchsorted(T, D0 + 7 * H)); base = Cc[r]
    Hh[r], Ll[r] = base * 1.004, base * 0.994; Cc[r + 1] = base; Cc[r + 2] = base * 1.006; O[r + 3] = base * 1.007
    J = FakeJ({"BTC": btc, "ETH": eth}); calls = []
    monkeypatch.setattr(RF, "_open", lambda *a, **k: calls.append(1))
    LG.trade("orb-long", J, {"sides": {"long": {}}}, {}, {"open": [], "closed": []}, np.array([0, 1]), {"long": {"prob": np.array([0.6, 0.6])}}, [1], "now", D0 + 10 * H, {})
    assert not calls
