"""Liquidation impulse engine, synthetic data only."""
import numpy as np, pandas as pd, pytest
from rm import impulse as I, config as C

T0 = 1_800_000_000 // 86400 * 86400
B = 300
N = 4 * 288                      # four days of bars
E = 3 * 288                      # the event bar


def market(side=1, tb=0.60, imb=0.3, liq=60_000.0, other=0.0, move=0.006, exhaust=False, n=N):
    """one coin; a liquidation burst in the 6 bars ending at E. side +1 = shorts liquidated (price up), -1 = longs liquidated."""
    t = T0 + B * np.arange(n)
    ret = np.where(np.arange(n) % 2 == 0, 0.0002, -0.0002)
    ret[E - 5:E + 1] = side * move                                     # per bar
    c = 100 * np.cumprod(1 + ret); o = np.r_[100, c[:-1]]
    v = np.full(n, 100.0); tbv = np.full(n, 50.0); tbv[E - 5:E + 1] = 100 * (tb if side > 0 else 1 - tb)
    book = np.zeros(n); book[E - 2:E + 1] = side * imb
    big = np.zeros(n); big[E - 5:E + 1] = liq
    small = np.zeros(n); small[E - 5:E + 1] = other
    if exhaust:                                                      # after the burst: liquidations stop, aggression and book flip
        tbv[E + 1:E + 13] = 100 * (0.40 if side > 0 else 0.60); book[E + 1:E + 13] = -side * 0.3
    kl = pd.DataFrame({"coin": "AAA", "t": t, "o": o, "h": np.maximum(o, c), "l": np.minimum(o, c), "c": c, "v": v, "tb": tbv})
    lq = pd.DataFrame({"coin": "AAA", "t": t, "liqL": small if side > 0 else big, "liqS": big if side > 0 else small})
    lq = lq[(lq.liqL > 0) | (lq.liqS > 0)]
    lq = pd.concat([pd.DataFrame({"coin": "ZZZ", "t": t, "liqL": 0.0, "liqS": 0.0}), lq])      # another coin: the recorder was running all along
    bk = pd.DataFrame({"coin": "AAA", "t": t, "imb": book})
    return kl, lq, bk


def write(tmp_path, monkeypatch, kl, lq, bk):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); (tmp_path / "collect").mkdir(exist_ok=True)
    for name, d in (("buf", kl), ("liq", lq), ("book", bk)): d.to_parquet(tmp_path / "collect" / f"rec5m_{name}.parquet", index=False)


def run(tmp_path, monkeypatch, born=E - 100, upto=E + 60, **kw):
    kl, lq, bk = market(**kw)
    R = {"impulse": {"born": T0 + B * born}}
    write(tmp_path, monkeypatch, kl, lq, bk)
    I.step(R, None, T0 + B * upto, log=lambda *a: None)
    return R["impulse"]


def fired(S): return {k for k, v in S["counts"].items() if v}


@pytest.mark.parametrize("side,name", [(1, "SQZ_LONG"), (-1, "FLUSH_SHORT")])
def test_ride_fires_and_enters_next_bar(tmp_path, monkeypatch, side, name):
    S = run(tmp_path, monkeypatch, side=side)
    assert fired(S) == {name}
    trades = S["closed"] + S["open"]
    assert {p["shape"] for p in trades} == set(I.SHAPES) and len(trades) == 3
    first = min(p["t"] for p in trades)
    assert (first - T0) % B == 0 and first <= T0 + B * (E + 1)
    kl = market(side=side)[0].set_index("t")
    assert trades[0]["entry"] == pytest.approx(kl.o[first])


@pytest.mark.parametrize("kw", [dict(liq=10_000.0), dict(other=20_000.0), dict(tb=0.50), dict(imb=-0.3), dict(move=-0.002)])
def test_ride_does_not_fire(tmp_path, monkeypatch, kw):
    assert "SQZ_LONG" not in fired(run(tmp_path, monkeypatch, **kw))


@pytest.mark.parametrize("side,name", [(1, "SNAP_SHORT"), (-1, "BOUNCE_LONG")])
def test_exhaustion_once_per_episode(tmp_path, monkeypatch, side, name):
    S = run(tmp_path, monkeypatch, side=side, exhaust=True)
    assert S["counts"][name] == 1
    assert [p for p in S["closed"] + S["open"] if p["trigger"] == name]


def test_exhaustion_needs_the_two_percent_move(tmp_path, monkeypatch):
    assert "SNAP_SHORT" not in fired(run(tmp_path, monkeypatch, move=0.002, exhaust=True))          # under 1% from the episode's first close


def test_needs_48h_of_history(tmp_path, monkeypatch):
    kl, lq, bk = market()
    cut = T0 + B * (E - 400)
    write(tmp_path, monkeypatch, kl, lq[lq.t >= cut], bk)
    R = {"impulse": {"born": T0}}; I.step(R, None, T0 + B * (E + 60), log=lambda *a: None)
    assert not fired(R["impulse"])


def test_forward_only(tmp_path, monkeypatch):
    S = run(tmp_path, monkeypatch, born=E + 20)
    assert not S["counts"] and not S["open"] and not S["closed"]
    kl, lq, bk = market(); write(tmp_path, monkeypatch, kl, lq, bk)
    R = {}; I.step(R, None, T0 + B * N, log=lambda *a: None)                      # first run: born = now, nothing before it
    assert R["impulse"]["born"] == T0 + B * N and not R["impulse"]["closed"] and not R["impulse"]["open"]


def test_second_step_repeats_nothing(tmp_path, monkeypatch):
    S = run(tmp_path, monkeypatch)
    before = (dict(S["counts"]), len(S["closed"]), len(S["open"]))
    I.step({"impulse": S}, None, T0 + B * (E + 72), log=lambda *a: None)
    assert dict(S["counts"]) == before[0] and len(S["closed"]) + len(S["open"]) == before[1] + before[2]


def fresh():
    S = {"born": 0, "open": [], "closed": [], "pending": [], "exam": {}, "accounts": {f"{t}|{s}": I._account() for t in I.TRIGGERS for s in I.SHAPES}}
    return S


def bars(rows):
    a = np.array(rows, float)
    return {"t": T0 + B * np.arange(len(a)), "o": a[:, 0], "h": a[:, 1], "l": a[:, 2], "c": a[:, 3]}


def pos(S, shape="MID", trig="SQZ_LONG", coin="AAA", sig=0.01):
    return I.open_position(S, {"trigger": trig, "coin": coin, "m": {}}, shape, T0, 100.0, sig, "unknown")


def test_stop_wins_the_tie():
    p = pos(fresh())
    assert p["stopPct"] == 0.03
    px, t, how = I.advance(p, bars([[100, 103, 96, 100]]), T0)
    assert how == "stop" and px == pytest.approx(97.0) and t == T0 + B


def test_ratchet_locks_then_trails_half():
    p = pos(fresh(), "RUNNER")
    k = bars([[100, 101.6, 99.9, 101.5], [101.5, 103, 101, 102.8], [102.8, 102.9, 101.2, 101.3]])
    assert I.advance(p, k, T0) is None and p["lock"] == pytest.approx(0.003)
    assert I.advance(p, k, T0 + B) is None and p["lock"] == pytest.approx(0.015)
    px, _, how = I.advance(p, k, T0 + 2 * B)
    assert how == "ratchet" and px == pytest.approx(101.5)


def test_short_stop_and_time_exit():
    S = fresh()
    p = pos(S, "MICRO", "FLUSH_SHORT", sig=0.001)
    assert p["stopPct"] == 0.0035
    px, t, how = I.advance(p, bars([[100, 100.1, 99.9, 99.95]] * 24), T0 + 30 * B)
    assert how == "time" and t == T0 + 2 * 3600 and px == pytest.approx(99.95)


def test_margin_leverage_costs_and_funding():
    S = fresh(); p = pos(S, "MID", "SNAP_SHORT")
    assert p["margin"] == pytest.approx(150.0)
    F = {"AAA": (np.array([T0 + 100]), np.array([0.001]), np.array([0.001]))}
    I.close_position(S, F, p, 98.0, T0 + 600, "target")
    r = 0.02 - 0.0014 + 0.001                                                      # a short receives positive funding
    a = S["accounts"]["SNAP_SHORT|MID"]
    assert S["closed"][0]["r"] == pytest.approx(r)
    assert a["equity"] == pytest.approx(500 + 150 * 20 * r) and a["eq15"] == pytest.approx(500 + 150 * 15 * r)


def test_three_open_limit_and_one_per_coin():
    S = fresh()
    assert all(pos(S, coin=c) for c in "ABC")
    assert pos(S, coin="A") is None and pos(S, coin="D") is None
    assert S["accounts"]["SQZ_LONG|MID"]["skipped"] == 1 and S["skipped"][0]["why"] == "skipped: margin full"
    assert pos(S, "MICRO", coin="D")                                               # each account has its own places


def test_chair_call_enters_at_next_bar(tmp_path, monkeypatch):
    kl, lq, bk = market(liq=0.0); write(tmp_path, monkeypatch, kl, lq, bk)
    R = {"impulse": {"born": T0 + B * (E - 100)}}
    call = {"src": "CHAIR", "coin": "AAA", "side": "short", "t": T0 + B * E + 7}
    assert I.add_calls(R, [call]) == 1 and I.add_calls(R, [call]) == 0
    I.step(R, None, T0 + B * (E + 60), log=lambda *a: None)
    trades = R["impulse"]["closed"] + R["impulse"]["open"]
    assert len(trades) == 3 and all(p["t"] == T0 + B * (E + 1) and p["trigger"] == "CHAIR_SHORT" for p in trades)
    assert trades[0]["entry"] == pytest.approx(kl.o.iloc[E + 1])


def test_call_waits_for_its_bar(tmp_path, monkeypatch):
    kl, lq, bk = market(liq=0.0); write(tmp_path, monkeypatch, kl, lq, bk)
    R = {"impulse": {"born": T0}}
    I.add_calls(R, [{"coin": "AAA", "side": "long", "t": T0 + B * N}])
    I.step(R, None, T0 + B * N, log=lambda *a: None)
    assert len(R["impulse"]["pending"]) == 1 and not R["impulse"]["open"]


def test_exam_looks_at_30_and_holm():
    S = fresh()
    for i in range(30):
        p = pos(S); p["t"] = T0 + (i % 5) * I.WEEK
        I.close_position(S, {}, p, 102.5, p["t"] + 600, "target")
        assert bool(S["exam"]) == (i == 29)
    e = S["exam"]["SQZ_LONG|MID"]
    assert e["pass"] and e["weeks"] == 5 and e["compound"] > 1
    assert I.summary({"impulse": S})["accounts"]["SQZ_LONG|MID"]["exam"] == "PASS (paper)"
    E2 = {"a": {"p": 0.04, "mean": 1, "compound": 2, "weeks": 4}, "b": {"p": 0.04, "mean": 1, "compound": 2, "weeks": 4}}
    I.holm(E2)
    assert not E2["a"]["pass"] and not E2["b"]["pass"]


def test_missing_files(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path))
    R = {}
    I.step(R, None, "2026-12-23 01:00", log=lambda *a: None)
    I.step(R, None, "2026-12-23 02:00", log=lambda *a: None)
    assert R["impulse"]["born"] and not R["impulse"]["open"] and I.summary(R)["open"] == 0
    (tmp_path / "collect").mkdir(); (tmp_path / "collect" / "rec5m_liq.parquet").write_bytes(b"broken")
    market()[0].to_parquet(tmp_path / "collect" / "rec5m_buf.parquet", index=False)
    I.step(R, None, "2027-02-01 00:00", log=lambda *a: None)
