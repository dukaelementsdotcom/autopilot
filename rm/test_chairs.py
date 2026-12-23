"""synthetic checks of rm/chairs.py (paper-only mask and promotion gate)"""
import numpy as np, pytest
from rm import chairs as CH
from rm import config as C

H = 3600
T0 = 20000 * 86400
FAMS = ("volatility", "trend", "flow")

@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path))

def _R(rows=(), cells=None, racing=()):
    m = {"base": 0.5, "weights": {"volatility": 0.8, "trend": 0.5, "flow": 0.4}}
    return {"model": {"long": m, "short": m}, "voterMap": {"cells": cells or {}}, "ledger": list(rows), "layers": {"racing": list(racing)}}

def _row(t=T0, coin="BTC", side="long", prob=0.6, y=None, fams=None, cp=None, reg="up-calm", g=None, champ=None):
    x = {"t": t, "coin": coin, "side": side, "prob": prob, "be": 0.6, "need": 0.7, "reg": reg, "unf": False,
         "fams": fams or {f: 0.5 for f in FAMS}, "cp": {"champion": {"p": champ or prob, "g": g}, **(cp or {})}}
    if y is not None: x["y"] = y
    return x

HURT = {"flow|long|up-calm": {"v": "hurts"}, "trend|long|up-calm": {"v": "helps"}, "trend|short|up-calm": {"v": ""}}

def test_mask_from_cells():
    assert CH.mask_from(HURT) == {"flow|long|up-calm": 0, "trend|long|up-calm": 1, "trend|short|up-calm": 1}

def test_masked_odds_direction():
    R = _R(cells=HURT); CH.update(R, now=T0 + 10, log=lambda *a: None); e = R["chairs"]["masks"][-1]
    against = _row(prob=0.55, fams={"volatility": 0.6, "trend": 0.6, "flow": 0.3})
    for_ = _row(prob=0.55, fams={"volatility": 0.6, "trend": 0.6, "flow": 0.7})
    assert CH.masked_prob(against, e) > 0.55 > CH.masked_prob(for_, e)
    z = np.log(0.55 / 0.45) - 0.4 * np.log(0.7 / 0.3)
    assert CH.masked_prob(for_, e) == pytest.approx(1 / (1 + np.exp(-z)), abs=1e-4)
    assert CH.masked_prob(_row(side="short", prob=0.55, fams={"flow": 0.7}), e) == 0.55
    assert CH.masked_prob(_row(reg="down-calm", prob=0.55, fams={"flow": 0.7}), e) == 0.55

def test_forward_only_and_no_hindsight_mask():
    R = _R([_row(t=T0 - 48 * H, y=1), _row(t=T0, y=1, fams={"flow": 0.7}), _row(t=T0 + 24 * H, y=0, fams={"flow": 0.7})])
    CH.update(R, now=T0 + 5, log=lambda *a: None)                       # nothing hurts yet
    assert R["chairs"]["born"] == T0 and R["chairs"]["record"]["long"]["n"] == 2
    R["voterMap"]["cells"] = HURT
    CH.update(R, now=T0 + 24 * H + 5, log=lambda *a: None)
    assert R["chairs"]["record"]["long"]["changed"] == 1                # only the call made after the mask started

def test_waiting_counts():
    rows = [_row(t=T0 + i * H, coin=f"c{i}", y=i % 2, cp={"witness-x": {"p": 0.5}}) for i in range(50)]
    R = _R(rows, racing=["witness-x", "state-weights"]); CH.update(R, now=T0, log=lambda *a: None)
    v = R["chairs"]["gate"]["witness-x"]["long"]
    assert v["why"] == "waiting: 50 of 300, 3 of 10 days" and "state-weights" not in R["chairs"]["gate"]
    assert CH.summary(R)["gate"]["witness-x"]["short"] == "waiting: 0 of 300, 0 of 10 days"

def _world(days=16, coins=8):
    """helper: independent of the chairs and knows the result; replacer: tracks volatility, sees its value 6 h early"""
    rng = np.random.default_rng(1); rows = []; n = days * 4
    for c in range(coins):
        vol = np.full(n + 1, 0.5)                                           # slowly moving, like real volatility
        for k in range(1, n + 1): vol[k] = 0.5 + 0.8 * (vol[k - 1] - 0.5) + rng.normal(0, 0.08)
        for i in range(n):
            y = int(rng.random() < 0.3 + 0.4 * (vol[i + 1] > 0.5))
            helper = float(np.clip(0.5 + 0.15 * (2 * y - 1) + rng.normal(0, 0.1), 0.05, 0.95))
            rows.append(_row(t=T0 + i * 6 * H, coin=f"c{c}", y=y, prob=0.5, fams={"volatility": float(vol[i]), "trend": float(rng.uniform(0.3, 0.7)), "flow": 0.5},
                             cp={"helper": {"p": helper}, "replacer": {"p": float(vol[i + 1])}, "noise": {"p": float(rng.uniform(0.3, 0.7))}}))
    return rows

def test_helper_and_replacement_recognised():
    R = _R(_world(), racing=["helper", "replacer", "noise"]); CH.update(R, now=T0, log=lambda *a: None)
    g = R["chairs"]["gate"]
    assert g["helper"]["long"]["verdict"] == "HELPER", g["helper"]["long"]
    r = g["replacer"]["long"]
    assert r["verdict"] == "REPLACEMENT" and r["evicts"] == "volatility" and r["lead"] > 0, r
    assert g["noise"]["long"]["verdict"] == "no"

def test_auc_exact():
    p = np.array([0.9, 0.1, 0.5, 0.5]); y = np.array([1, 0, 1, 0])
    assert CH.auc_days(p, y, np.array([0, 0, 1, 1]), B=10)[0] == pytest.approx(0.875)

def test_calls_now_filters():
    good = {"volatility": 0.6, "trend": 0.6, "flow": 0.2}                # flow pushes against: muting it lifts 0.6 to about 0.73
    rows = [_row(coin="OK", fams=good), _row(coin="ALREADY", fams=good, g="B"), _row(coin="ABOVE", fams=good, champ=0.66),
            _row(coin="FLAT"), _row(coin="OLD", t=T0 - H, fams=good), dict(_row(coin="UNF", fams=good), unf=True),
            _row(coin="HELP", side="short", cp={"helper": {"p": 0.8}}), _row(coin="NOHELP", cp={"helper": {"p": 0.8}})]
    R = _R(rows, cells=HURT); CH.update(R, now=T0 + 1, log=lambda *a: None)
    assert [c["coin"] for c in CH.calls_now(R, T0)] == ["OK"]
    R["chairs"]["gate"] = {"helper": {"short": {"verdict": "HELPER"}, "long": {"verdict": "no"}}}
    out = CH.calls_now(R, T0)
    assert {c["coin"] for c in out} == {"OK", "HELP"} and set(out[0]) == {"src", "coin", "side", "t", "why"} and out[0]["src"] == "CHAIR"
    R["ledger"] = [_row(coin=f"c{i}", fams=good) for i in range(25)]
    assert len(CH.calls_now(R, T0)) == 10
    assert CH.calls_now(_R(rows), T0) == []


# ── Dec 23: the new data feeds as candidate chairs ──
def _feed_state(tmp_path, monkeypatch, T, poison=0.0):
    import pandas as pd
    from rm import config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); (tmp_path / "collect").mkdir(exist_ok=True); g = np.random.default_rng(0); h = np.arange(T - 60 * 3600, T + 5 * 3600, 3600); b = np.arange(T - 40 * 3600, T + 5 * 3600, 300)
    late = lambda t, known: np.where(t + known > T, poison, 0.0); w = lambda n, d: pd.DataFrame(d).to_parquet(tmp_path / "collect" / f"{n}.parquet")
    w("fund_disp", {"t": h, "coin": "AAA", "disp": g.random(len(h)) + late(h, 3600), "lead": g.random(len(h)) + late(h, 3600)}); w("deribit_opt", {"t": h, "cur": "BTC", "rr25_7": g.random(len(h)) + late(h, 3600)})
    w("cb_prem5", {"t": b, "coin": "BTC", "prem": g.random(len(b)) + late(b, 300)}); w("venue5", {"t": b, "coin": "AAA", **{f"{k}_{v}": g.random(len(b)) + 1 + late(b, 60) for k in ("oi", "bs") for v in ("okx", "bitget", "gate", "hl")}})
    w("macro5", {"t": np.r_[b, b], "coin": ["DXY"] * len(b) + ["IBIT"] * len(b), "c": 1 + np.r_[g.random(len(b)), g.random(len(b))] + late(np.r_[b, b], 300), "v": np.r_[b * 0, b * 0 + 5] + late(np.r_[b, b], 300)})


def test_feeds_never_use_what_came_after_the_call(tmp_path, monkeypatch):
    from rm import chairs as CH
    T = 1_800_000_000 // 3600 * 3600; rows = [{"t": T, "coin": "AAA"}, {"t": T, "coin": "BBB"}]
    _feed_state(tmp_path, monkeypatch, T); a = CH.feed_values(rows); _feed_state(tmp_path, monkeypatch, T, poison=1e6); b = CH.feed_values(rows)
    assert set(a) == set(CH.FEEDS)
    for k in a: np.testing.assert_array_equal(a[k], b[k], err_msg=k); assert np.isfinite(a[k][0]), k
    assert np.isnan(a["funding gap"][1]) and np.isfinite(a["dollar 1 h"][1])                 # a coin without its own rows stays empty; market-wide feeds reach every coin


def test_feed_judge_finds_skill_and_refuses_noise_and_thin_data():
    from rm import chairs as CH
    g = np.random.default_rng(0); n = 1600; T = 1_800_000_000 // 86400 * 86400; v = g.standard_normal(n); y = (g.random(n) < 1 / (1 + np.exp(1.2 * v))).astype(int); fam = g.standard_normal((n, 2))
    d = [{"t": int(T + i * 20 * 86400 // n), "coin": "AAA", "side": "long", "y": int(y[i]), "prob": .5, "fams": {"volatility": fam[i, 0], "trend": fam[i, 1]}} for i in range(n)]
    r = CH.judge_feed(v, d); assert r["verdict"] == "HELPER" and r["sign"] == -1 and CH.judge_feed(g.standard_normal(n), d)["verdict"] == "no" and CH.judge_feed(v[:200], d[:200])["verdict"] == "waiting"
    for i in range(n): d[i]["fams"]["trend"] = v[i] ** 2                                     # a bent relation: rank correlation sees nothing, mutual information does
    assert CH.judge_feed(v, d)["verdict"] == "no" and CH.judge_feed(v, d)["rhoTrend"] > .35
