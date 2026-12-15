"""tests for rm/squeeze_study.py helpers: no look-ahead in the wave measure, labelling of the exit rule, stream and judge"""
import numpy as np, pandas as pd
from rm import squeeze_study as S


def _liq(n=7 * 288 + 200, spike_at=None):
    rng = np.random.default_rng(1); t = 1_790_000_000 // 300 * 300 + np.arange(n) * 300
    d = pd.DataFrame({"coin": "X", "t": t, "liqL": rng.integers(50, 150, n).astype(float), "liqS": rng.integers(50, 150, n).astype(float)})
    if spike_at is not None: d.loc[spike_at:spike_at + 40, "liqS"] = 20000.0
    return d


def test_wave_has_no_lookahead():
    a = _liq(spike_at=None); b = _liq(spike_at=7 * 288 + 150)
    Wa, Wb = S.wave5(a), S.wave5(b); cut = 7 * 288 + 149
    assert np.allclose(Wa.x.values[:cut], Wb.x.values[:cut], equal_nan=True)     # a later spike never changes an earlier reading
    w = S.Wave(Wb, *S.MAIN)
    assert not w.at_bar(int(Wb.index[cut - 1])) and w.at_bar(int(Wb.index[cut + 30]))


def test_minute_uses_finished_bars_only():
    W = S.wave5(_liq(spike_at=7 * 288 + 150)); w = S.Wave(W, *S.MAIN)
    i = next(k for k, f in enumerate(w.f) if f); T = int(W.index[i])
    assert w.at_minute(T + 300) and not w.at_minute(T)         # bar T is only known from T+5min


def test_exit_rule_labels():
    o = np.array([100.0, 100, 100, 100]); h = np.array([100.2, 100.3, 100.2, 100.2]); l = np.array([99.9, 99.5, 99.9, 99.9]); c = np.array([100.1, 100.0, 100.0, 100.0])
    assert S.path_exit(o, h, l, c, 0.03)[0] == "time"
    assert S.path_exit(o, h, l, c, 0.03, np.array([0, 1, 0, 0], bool))[0:3:2] == ("wave", 1)
    r = S.path_exit(o, h, l, c, 0.03, np.array([0, 1, 0, 0], bool))[1]; assert abs(r - (0.0 - S.FEE)) < 1e-12
    l2 = l.copy(); l2[1] = 98.0                                 # target touched in the same bar as the wave: target wins
    assert S.path_exit(o, h, l2, c, 0.03, np.array([0, 1, 0, 0], bool))[0] == "target"
    h2 = h.copy(); h2[1] = 104; assert S.path_exit(o, h2, l2, c, 0.03)[0] == "stop"      # both touched: loss


def test_stream_one_at_a_time_and_judge():
    D = pd.DataFrame({"t": [0, 3600, 7200], "coin": list("abc"), "prob": [.9, .9, .9], "ret": [.01, -.02, .01], "exit_t": [5000, 9000, 20000]})
    Z = S.stream(D, "ret", "exit_t"); assert len(Z) >= 1
    assert list(Z.coin)[0] == "a" and Z.t.is_monotonic_increasing
    days = [0, 1, 2, 3]; v = S.judge(np.zeros(4), np.ones(4) * .01, days, [-.01] * 12)
    assert v["verdict"] == "PASS" and S.judge(np.zeros(4), np.ones(4), days, [-.01] * 3)["verdict"] == "NOT ENOUGH CASES"
    assert S.judge(np.zeros(4), np.array([0, 0, .01, .01]), days, [-.01] * 12)["verdict"] == "FAIL"   # no gain in the first half
