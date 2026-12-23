"""The weather forecast: no look-ahead, fixed history, useful on a market with changing volatility, and wired as a data family only"""
import json, os, re
import numpy as np, pandas as pd, pytest
from rm import weather as WX, witnesses as W

H = 3600; T0 = 1_640_995_200
def panel(n=24 * 800, coins=("BTC", "ETH", "SOL", "ADA"), seed=0):
    g = np.random.default_rng(seed); reg = np.zeros(n); x = 0.0
    for i in range(1, n): x = .995 * x + .05 * g.standard_normal(); reg[i] = x
    hour = .35 * np.sin(2 * np.pi * ((np.arange(n) % 24) - 8) / 24); out = []
    for c in coins:
        s = .006 * np.exp(reg + hour); r = s * g.standard_normal(n); cl = 100 * np.exp(np.cumsum(r)); op = np.r_[100, cl[:-1]]; d = pd.DataFrame({"coin": c, "t": T0 + H * np.arange(n), "px": op, "_hi": np.maximum(op, cl) * np.exp(s * .4 * np.abs(g.standard_normal(n))), "_lo": np.minimum(op, cl) * np.exp(-s * .4 * np.abs(g.standard_normal(n))), "_cl": cl})
        d["vol24"] = pd.Series(r).rolling(24).std().shift(1); d["_qv24"] = pd.Series(1e6 * np.exp(reg)).rolling(24, min_periods=12).sum().shift(1); d["dvol"] = 50 * np.exp(reg * .5); out.append(d)
    return pd.concat(out, ignore_index=True)
@pytest.fixture(scope="module")
def P(): return panel()
quiet = lambda *a: None

def test_the_future_changes_nothing(P):
    """everything from hour 15000 on replaced by nonsense, also inside the hour itself"""
    a = WX.features(P, quiet, P.dvol.values); Q = P.copy(); m = (Q.t >= T0 + 15000 * H).values; g = np.random.default_rng(9); f = np.exp(g.normal(0, .5, m.sum()))
    for c in ("_cl", "px"): Q.loc[m, c] *= f
    Q.loc[m, "_hi"] = Q.loc[m, ["_cl", "px"]].max(axis=1) * 1.3; Q.loc[m, "_lo"] = Q.loc[m, ["_cl", "px"]].min(axis=1) * .7; Q.loc[m, "dvol"] = 5.0; Q.loc[m & (Q.t > T0 + 15000 * H), ["vol24", "_qv24"]] = 9.0      # row t itself holds only finished hours
    b = WX.features(Q, quiet, Q.dvol.values); keep = (P.t <= T0 + 15000 * H).values; assert sorted(a) == sorted(WX.COLS)
    for c in WX.COLS: np.testing.assert_array_equal(a[c][keep], b[c][keep], err_msg=c); assert np.isfinite(a[c][keep]).sum() > 5000 and not np.array_equal(a[c][~keep], b[c][~keep])

def test_yesterdays_forecast_never_changes(P):
    """a run one week later gives the same forecast for the same hour"""
    cut = T0 + 24 * 780 * H; S = P[P.t < cut].reset_index(drop=True); a, b = WX.features(S, quiet, S.dvol.values), WX.features(P, quiet, P.dvol.values); k = (P.t < cut).values
    for c in WX.COLS: np.testing.assert_allclose(a[c], b[c][k], rtol=0, atol=1e-5, equal_nan=True)

def test_it_forecasts_volatility(P):
    WX.features(P, quiet, P.dvol.values); s = WX.SUMMARY["score"]; assert s["8"]["365"] > 15 and s["24"]["365"] > 5 and set(WX.SUMMARY["market"]) == {"8", "24", "72"} and WX.SUMMARY["at"] == P.t.max(); json.dumps(WX.SUMMARY)
    R = {}; WX.publish(R, quiet); assert R["weather"]["coins"]["BTC"]["24"] > 0; WX.SUMMARY.clear(); WX.publish(R, quiet); assert R["weather"]["coins"]        # a run without a new panel keeps the last one

def test_touch_chances():
    p = lambda w, s, v: 1 / (1 + np.exp(-WX.touch(w, np.array([s]), np.log(np.array([v])))[0])); assert p("t48", .03, .002) < p("t48", .03, .004) < p("t48", .03, .008) and p("t48", .02, .006) < p("t48", .04, .006)
    assert abs(p("t48", .02, .02) - .5) < .06 and abs(p("t8", .015, .02) - .57) < .06 and np.isnan(WX.touch("t8", np.array([np.nan]), np.array([-5.0]))[0])

def test_bad_or_short_data_never_raises(P):
    assert WX.features(P.drop(columns=["_hi"]), quiet) == {}; S = P[P.t < T0 + 200 * H].reset_index(drop=True); f = WX.features(S, quiet); assert all(np.isnan(v).all() for v in f.values())
    Q = P[~((P.coin == "SOL") & (P.t > T0 + 9000 * H) & (P.t < T0 + 9100 * H))].sample(frac=1, random_state=0).reset_index(drop=True); f = WX.features(Q, quiet); assert len(f["w_wx_8"]) == len(Q) and np.isfinite(f["w_wx_8"]).mean() > .4        # holes, shuffled rows, no fear gauge

def test_it_is_a_data_family_and_nothing_else():
    from rm import challengers as CH, voters as VT
    assert W.WITNESSES["weather"]["cols"] == WX.COLS and "weather" in CH.WITNESSES and "weather" in VT._THEME_OF
    root = os.path.dirname(WX.__file__); src = {f: open(os.path.join(root, f)).read() for f in ("shorts.py", "realcopy.py", "referee.py", "fast.py")}; assert not any(re.search(r"weather|w_wx", s) for s in src.values())      # no way into a trade except the odds door

def test_the_squeeze_engine_writes_it_down(tmp_path, monkeypatch):
    from rm import impulse_auto as A, impulse_live as L, config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); A.hand_over({"regimeNow": "up-calm", "weather": {"at": 7, "coins": {"SOL": {"8": 3.1, "24": 4.0, "72": 4.1, "ratio": .8}}}}, [], now=9); x = json.load(open(tmp_path / "collect/impulse_in.json")); assert x["weather"] == {"at": 7, "coins": {"SOL": [3.1, .8]}}
    S = L.prepare({}, 1e9); S["wx"] = x["weather"]["coins"]; p = L.enter(S, "SQZ_LONG|BASE|MICRO", {"coin": "SOL", "sid": 1}, 1e9, (100.0, .0002, False, "X"), .004, "x"); assert p["wx"] == [3.1, .8]; L.close(S, p, 100.6, 1e9 + 60, "target", 0.0); assert S["closed"][-1]["wx"] == [3.1, .8]
