"""tests for rm/flash.py (offline flash-checker study)"""
import numpy as np, pandas as pd
from rm import flash as fl

T0 = 1_797_000_000 - (1_797_000_000 % 86400)          # a UTC midnight


def bars(path, t0):
    """path = list of (open, high, low, close); returns kline df with 5m bars from t0"""
    return pd.DataFrame({"t": [t0 + 300 * i for i in range(len(path))], "o": [p[0] for p in path], "h": [p[1] for p in path], "l": [p[2] for p in path], "c": [p[3] for p in path]})


def run(path, stop=0.03):
    o, h, l, c = (np.array([p[i] for p in path], float) for i in range(4))
    return fl.label_path(o, h, l, c, stop)


def test_label_target_first():
    # entry 100: target 98.875, stop 103
    r = run([(100, 100.5, 99.5, 100), (100, 100.2, 98.8, 99), (99, 104, 98, 100)])
    assert r[0] == "target" and abs(r[1] - (fl.TGT - fl.FEE)) < 1e-12 and r[2] == 1


def test_label_stop_first():
    r = run([(100, 100.5, 99.5, 100), (100, 103.5, 99.9, 101), (101, 101, 98, 99)])
    assert r[0] == "stop" and abs(r[1] + 0.03 + fl.FEE) < 1e-12 and r[2] == 1


def test_label_same_bar_is_loss():
    r = run([(100, 100.5, 99.5, 100), (100, 103.5, 98.0, 100)])
    assert r[0] == "stop"


def test_label_time_limit_uses_last_close():
    r = run([(100, 100.5, 99.5, 100)] * 3 + [(100, 100.9, 99.4, 99.5)])
    assert r[0] == "time" and abs(r[1] - (0.005 - fl.FEE)) < 1e-9 and r[2] == 3
    r2 = run([(100, 100.5, 99.5, 100.4)])
    assert r2[0] == "time" and r2[1] < 0


def test_label_uses_entry_delay_and_cap():
    t = T0 + 2 * 3600                                  # signal hour 02:00 -> cap 5h (to 07:00), entry 03:30
    assert fl.session_cap(t) == 5
    n = int(6 * 3600 / 300)
    path = [(100, 100.1, 99.9, 100)] * n
    k = bars(path, t)                                   # bars from the signal hour on
    k.loc[int(1.5 * 12) - 1, ["h"]] = 110              # a spike BEFORE the entry bar must not matter
    k.loc[int(5 * 12) + 2, ["l"]] = 90                 # a dip AFTER the hold limit must not matter
    L = fl.label(k, t, 0.03)
    assert L["outcome"] == "time" and L["exit_t"] == t + 5 * 3600
    k.loc[int(3 * 12), ["l"]] = 98                      # target inside the window
    assert fl.label(k, t, 0.03)["outcome"] == "target"


def test_session_cap_matches_blitz():
    from rm import shorts
    for t in range(T0, T0 + 3 * 86400, 3600): assert fl.session_cap(t) == shorts._session_cap(t)


def test_mfe_windows():
    t = T0
    path = [(100, 100.1, 99.9, 100)] * 90
    path[int(1.5 * 12) + 1] = (100, 100.1, 99.5, 100)       # second bar after entry, inside 15 min
    path[int(1.5 * 12) + 4] = (100, 100.1, 99.0, 100)       # 25 min after entry: counts for 30 only
    L = fl.label(bars(path, t), t, 0.5)
    assert abs(L["mfe15"] - 0.005) < 1e-9 and abs(L["mfe30"] - 0.01) < 1e-9


def test_coin_memory_uses_only_resolved_labels():
    t = np.array([0, 3600, 7200, 10800]) + T0
    d = pd.DataFrame({"t": t, "exit_t": [t[0] + 5 * 3600, t[1] + 1800, t[2] + 1800, t[3] + 1800], "pays": [0, 1, 1, 0], "ret": [-0.03, 0.01, 0.01, -0.03]})
    m, l24 = fl.coin_memory(d)
    # call 0 exits only at 5h, so it is invisible to calls 1-3; a call's own label is never visible to itself unless it is already resolved at t+1h
    assert np.isnan(m[0]).all()
    # strict check: a label is visible only when exit_t <= decision time, for every call
    td = d.t.values + 3600
    for i in range(4):
        vis = [j for j in range(4) if d.exit_t[j] <= td[i]]
        got = [x for x in m[i] if not np.isnan(x)]
        assert len(got) == min(3, len(vis))
    assert l24[0] == 0


def test_coin_memory_future_label_change_does_not_move_features():
    t = np.arange(8) * 3600 + T0
    ex = t + 4 * 3600
    d = pd.DataFrame({"t": t, "exit_t": ex, "pays": [0, 1, 0, 1, 0, 1, 0, 1], "ret": [-.03, .01] * 4})
    m1, l1 = fl.coin_memory(d)
    d2 = d.copy(); d2.loc[6:, "pays"] = 1 - d2.loc[6:, "pays"]; d2.loc[6:, "ret"] = -d2.loc[6:, "ret"]
    m2, l2 = fl.coin_memory(d2)
    # call 3 decides at t3+1h = 4h; labels of calls 6, 7 (exit at 10h, 11h) cannot matter for calls before them
    assert np.array_equal(m1[:6], m2[:6], equal_nan=True) and np.array_equal(l1[:6], l2[:6])


def _synth_klines(n_hours=60 * 24, seed=0):
    rng = np.random.default_rng(seed); n = n_hours * 12; t = T0 + 300 * np.arange(n)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.001, n)))
    return pd.DataFrame({"t": t, "o": c, "h": c * 1.001, "l": c * 0.999, "c": c})


def test_features_use_nothing_after_decision_time():
    k = _synth_klines(80); kls = {"BTC": k, "AAA": k.copy()}
    ts = np.array([T0 + 30 * 3600, T0 + 40 * 3600])
    df = pd.DataFrame({"t": ts, "coin": "AAA", "side": "short", "prob": .7, "be": .6, "need": .65, "stop": .03, "px": 100., "nfor": 2, "nag": 1, "reg": "down-calm", "grade": None,
                       "unf": False, "base": .5, **{"f_" + g: .6 for g in fl.FAMS}})
    df["exit_t"] = df.t + 6 * 3600; df["pays"] = 1.0; df["ret"] = .01; df["win"] = 1.0
    F1 = fl.features(df, kls)
    # scramble every price AFTER the first decision time (t0 + 1h) and recompute: the first call's features must not change
    k2 = k.copy(); cut = ts[0] + 3600; k2.loc[k2.t >= cut, ["o", "h", "l", "c"]] *= 1.37
    F2 = fl.features(df, {"BTC": k2, "AAA": k2.copy()})
    a, b = F1.iloc[0], F2.iloc[0]
    assert np.allclose(a.values.astype(float), b.values.astype(float), equal_nan=True)
    assert not np.allclose(F1.iloc[1].values.astype(float), F2.iloc[1].values.astype(float), equal_nan=True)   # sanity: later call does see the change


def test_liquidation_features_stop_at_signal_hour():
    k = _synth_klines(80); kls = {"BTC": k, "AAA": k.copy()}; t = T0 + 40 * 3600
    df = pd.DataFrame({"t": [t], "coin": "AAA", "side": "short", "prob": .7, "be": .6, "need": .65, "stop": .03, "px": 100., "nfor": 2, "nag": 1, "reg": "down-calm", "grade": None,
                       "unf": False, "base": .5, **{"f_" + g: .6 for g in fl.FAMS}, "exit_t": t + 6 * 3600, "pays": 1.0, "ret": .01, "win": 1.0})
    hrs = T0 + 3600 * np.arange(0, 80)
    liq = pd.DataFrame({"coin": "AAA", "t": hrs, "liqL": 0, "liqS": 100.0, "liqN": 1}); fund = pd.DataFrame({"coin": "AAA", "t": hrs, "fr": 0.0001, "prem": 1.0})
    a = fl.features(df, kls, liq, fund)
    liq2 = liq.copy(); liq2.loc[liq2.t > t, "liqS"] = 1e9; fund2 = fund.copy(); fund2.loc[fund2.t > t, "fr"] = 9.0
    b = fl.features(df, kls, liq2, fund2)
    assert np.allclose(a.values.astype(float), b.values.astype(float), equal_nan=True)


def test_threshold_uses_only_training_scores():
    rng = np.random.default_rng(1); n = 400
    s = rng.random(n); ret = np.where(s > 0.5, 0.01, -0.03)
    th = fl.choose_threshold(s, ret, 20)
    assert 0.4 < th < 0.65                                    # picks the useful cut
    # changing anything outside the training arrays cannot change it (pure function of its inputs)
    assert fl.choose_threshold(s.copy(), ret.copy(), 20) == th
    # no improvement possible -> keep everything
    assert fl.choose_threshold(rng.random(n), np.full(n, 0.01), 20) == -np.inf


def test_walk_forward_threshold_ignores_judged_days():
    rng = np.random.default_rng(2); n = 6000; t = T0 + (rng.random(n) * 30 * 86400).astype(int); t.sort()
    x = rng.normal(size=n); pays = (rng.random(n) < 1 / (1 + np.exp(-x))).astype(int)
    D = pd.DataFrame({"t": t, "pays": pays, "ret": np.where(pays == 1, .01, -.03), "win": pays})
    F = pd.DataFrame({"x": x, "dset": 1.0})
    f1, day = fl.walk_forward(D, F)
    D2 = D.copy(); last = f1[-1]["j0"]; m = day >= last
    D2.loc[m, "pays"] = 1 - D2.loc[m, "pays"]; D2.loc[m, "ret"] = -D2.loc[m, "ret"]       # corrupt the judged days of the last fold
    f2, _ = fl.walk_forward(D2, F)
    assert len(f1) >= 4 and len(f1) == len(f2)
    assert f1[-1]["thr"] == f2[-1]["thr"] and f1[-1]["chosen"] == f2[-1]["chosen"]


def test_purge_gap():
    rng = np.random.default_rng(3); n = 3000; t = T0 + (rng.random(n) * 30 * 86400).astype(int); t.sort()
    D = pd.DataFrame({"t": t, "pays": rng.integers(0, 2, n), "ret": rng.normal(0, .01, n), "win": 0.0}); F = pd.DataFrame({"x": rng.normal(size=n), "dset": 1.0})
    folds, day = fl.walk_forward(D, F)
    for f in folds: assert f["j0"] - 1 > 0 and (day[f["te"]] >= f["j0"]).all() and f["train_days"] <= f["j0"] - 1


def test_stream_one_trade_at_a_time():
    t = T0
    D = pd.DataFrame({"t": [t, t + 3600, t + 7200, t + 4 * 3600], "prob": [.7, .9, .8, .6], "ret": [.01, -.03, .01, .01], "win": [1, 0, 1, 1],
                      "exit_t": [t + 3 * 3600, t + 2 * 3600, t + 3 * 3600, t + 6 * 3600]})
    s = fl.simulate_stream(D)            # takes call 0 (entry t+1.5h, exits t+3h); call 1 (entry t+2.5h) skipped; call 2 (entry t+3.5h) taken; call 3 (entry t+5.5h) after exit t+3h... taken
    assert s["trades"] == 3 and abs(s["total"] - 0.03) < 1e-9
    s2 = fl.simulate_stream(D, [True, False, True, True])
    assert s2["trades"] == 3
