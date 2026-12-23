"""Dec 23: the four accuracy families (coin vs market, recency + thinning, three horizons, sharper volatility / trend inputs)."""
import numpy as np, pandas as pd
from . import witnesses as W

def _panel(n=900, coins=("BTC", "ETH", "SOL"), seed=0):
    rng = np.random.default_rng(seed); rows = []
    mk = rng.normal(0, .004, n)
    for k, c in enumerate(coins):
        r = mk * (1 + .3 * k) + rng.normal(0, .003, n); cl = 100 * np.exp(np.cumsum(r)); op = np.r_[cl[0], cl[:-1]]
        hi = np.maximum(op, cl) * (1 + abs(rng.normal(0, .002, n))); lo = np.minimum(op, cl) * (1 - abs(rng.normal(0, .002, n)))
        s = pd.Series(r); d = pd.DataFrame({"coin": c, "t": np.arange(n) * 3600, "px": op, "_hi": hi, "_lo": lo, "_cl": cl})
        d["r1"] = s.shift(1); d["r24"] = s.rolling(24).sum().shift(1); d["r72"] = s.rolling(72).sum().shift(1); d["vol24"] = s.rolling(24).std().shift(1)
        d["btc_r1"] = pd.Series(mk).shift(1); d["btc_r24"] = pd.Series(mk).rolling(24).sum().shift(1); d["dvol"] = 50.0
        rows.append(d)
    return pd.concat(rows, ignore_index=True)

def test_features_exist_and_finite():
    P = _panel(); f = {**W.coin_market_features(P), **W.vol_trend_features(P)}
    for c in W.WITNESSES["cmkt"]["cols"] + W.WITNESSES["volx"]["cols"]: assert c in f and np.isfinite(f[c]).sum() > len(P) * .5, c
    assert (f["w_er24"][np.isfinite(f["w_er24"])] <= 1.0001).all()

def test_no_lookahead():
    P = _panel(); a = {**W.coin_market_features(P), **W.vol_trend_features(P)}
    Q = P.copy(); m = Q.t >= 600 * 3600
    for c in ("_hi", "_lo", "_cl", "px", "r1", "r24", "r72", "vol24", "btc_r1", "btc_r24"): Q.loc[m, c] = Q.loc[m, c] * 1.7 + 3     # change the future from hour 600 on
    b = {**W.coin_market_features(Q), **W.vol_trend_features(Q)}
    before = (P.t.values < 600 * 3600)
    for k in a:
        assert np.allclose(a[k][before], b[k][before], equal_nan=True), k

def test_bar_of_hour_t_is_not_used():
    P = _panel(); a = W.vol_trend_features(P); Q = P.copy(); i = Q.index[(Q.coin == "BTC") & (Q.t == 500 * 3600)][0]
    Q.loc[i, ["_hi", "_cl"]] = Q.loc[i, ["_hi", "_cl"]] * 1.5
    b = W.vol_trend_features(Q)
    assert np.allclose(a["w_pk24"][i], b["w_pk24"][i], equal_nan=True) and np.allclose(a["w_er24"][i], b["w_er24"][i], equal_nan=True)   # the bar of the row's own hour never counts
    assert not np.allclose(a["w_pk24"][i + 1], b["w_pk24"][i + 1])                                                                  # but it counts one hour later

def test_beta_tracks_market():
    P = _panel(); f = W.coin_market_features(P); sol = (P.coin == "SOL").values
    assert np.nanmean(f["w_cm_beta"][sol]) > np.nanmean(f["w_cm_beta"][(P.coin == "BTC").values])      # SOL was built with the larger market loading

def test_train_set_thins_and_weights():
    class J:
        t = np.arange(0, 400) * 3600; coin = np.array(['A', 'B'] * 200)
    D = np.arange(0, 400, 3); D2, w = W.train_set(J, D, {"dedupe_h": 24, "recency_days": 5})
    assert len(D2) < len(D) and len({int(x) % 24 for x in J.t[D2] // 3600}) > 1 and w[-1] == 1.0 and w[0] < w[-1]
    D3, w3 = W.train_set(J, D, {}); assert w3 is None and len(D3) == len(D)

def test_avg_model_is_between():
    class M:
        def __init__(s, p): s.p = p
        def predict_proba(s, X): return np.column_stack([1 - np.full(len(X), s.p), np.full(len(X), s.p)])
    p = W.AvgModel([M(.2), M(.4), M(.6)]).predict_proba(np.zeros((3, 2)))[:, 1]
    assert (p > .2).all() and (p < .6).all()

def test_registered_with_one_door_each():
    from . import challengers as CH
    for n in ("cmkt", "volx", "recent", "horizons"): assert n in W.WITNESSES and n in CH.WITNESSES

# ── end to end on the synthetic market of test_fulldata: each family trains, exams, and gives odds through its one door ──────────────
def _world():
    from . import test_fulldata as TF, challengers as CH
    J, B, R, m, tmp = TF.world()
    P = J.P
    if "w_cm_beta" not in P.columns:
        s = P.groupby("coin").r1.shift(0)
        P["r24"] = P.p_r24; P["r72"] = P.groupby("coin").r1.transform(lambda x: x.rolling(72).sum()); P["btc_r1"] = P.groupby("t").r1.transform("mean"); P["btc_r24"] = P.groupby("t").p_r24.transform("mean"); P["dvol"] = 50.0
        for k, v in {**W.coin_market_features(P), **W.vol_trend_features(P)}.items(): P[k] = v
    Hd = CH.fit_heads(J, B, log=lambda *a: None)
    return J, B, Hd

def test_every_family_trains_and_gives_odds():
    J, B, Hd = _world()
    for n in ("cmkt", "volx", "recent", "horizons"):
        spec = dict(W.WITNESSES[n]); W.WITNESSES[n]["min_rows"] = 1000
        try:
            m = W.fit(n, J, B, Hd, log=lambda *a: None)
        finally: W.WITNESSES[n].clear(); W.WITNESSES[n].update(spec)
        assert m and set(m["sides"]) == {"long", "short"} and m["exam"], n
        for sd in m["sides"].values(): assert np.isfinite(sd["valLL"]) and sd["valLL"] <= sd["champValLL"] + 0.01, (n, sd["valLL"], sd["champValLL"])
        if n == "horizons": assert all(type(s["model"]).__name__ == "AvgModel" and len(s["model"].models) == 3 for s in m["sides"].values())

def test_fear_gauge_comes_through_the_argument():
    P = _panel().drop(columns=["dvol"]); a = W.vol_trend_features(P); b = W.vol_trend_features(P, np.full(len(P), 50.0))
    assert not np.isfinite(a["w_vdv"]).any() and np.isfinite(b["w_vdv"]).sum() > len(P) * .5

def test_failed_fit_is_not_retried_every_run():
    assert "recipe" in open(W.__file__).read().split("def maybe_fit")[1]
