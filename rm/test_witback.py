import numpy as np
from rm import witback as WB, layers as LY, livew as LW

def _data(n=3000, seed=0, signal=True):
    r = np.random.default_rng(seed); t = np.sort(r.integers(0, 40 * 86400, n)); x = r.normal(size=(n, 3))
    base = np.clip(r.normal(0.6, 0.05, n), 0.3, 0.9)
    lg = np.log(base / (1 - base)) + (1.2 * x[:, 0] if signal else 0)
    y = (r.random(n) < 1 / (1 + np.exp(-lg))).astype(float)
    return t, y, base, x

def _mk():
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(C=0.3, max_iter=500)

def test_walk_forward_has_no_opinion_for_oldest_fold_and_never_peeks():
    t, y, base, x = _data()
    p = WB.wf_scores(t, y, base, x, _mk, LW._capped)
    cut0 = (np.unique(t // 86400)[int(len(np.unique(t // 86400)) / 5)]) * 86400
    assert np.isnan(p[t < cut0]).all() and np.isfinite(p[t >= cut0]).mean() > 0.95
    # changing the FUTURE outcomes must not change an earlier fold's odds
    y2 = y.copy(); y2[t > 30 * 86400] = 1 - y2[t > 30 * 86400]
    p2 = WB.wf_scores(t, y2, base, x, _mk, LW._capped)
    early = (t < 20 * 86400) & np.isfinite(p)
    assert np.allclose(p[early], p2[early])

def test_walk_forward_finds_a_real_signal_and_is_capped():
    t, y, base, x = _data(6000)
    p = WB.wf_scores(t, y, base, x, _mk, LW._capped); m = np.isfinite(p)
    ll = lambda q: -np.mean(y[m] * np.log(q[m]) + (1 - y[m]) * np.log(1 - q[m]))
    assert ll(p) < ll(base)
    assert np.all(np.abs(LW._lg(p[m]) - LW._lg(base[m])) <= LW.MAX_SHIFT + 1e-6)

def test_too_few_days_gives_no_opinion():
    t, y, base, x = _data(300); t = t % (3 * 86400)
    assert np.isnan(WB.wf_scores(t, y, base, x, _mk, LW._capped)).all()

def test_merge_keeps_live_opinion_and_adds_back_fill(monkeypatch):
    monkeypatch.setattr(WB, "wit_cp", lambda: {("BTC", "short", 5): {"witness-a": {"p": .4, "bf": 1}, "witness-b": {"p": .5, "bf": 1}}})
    rows = [{"coin": "BTC", "side": "short", "t": 5, "cp": {"witness-a": {"p": .9}}}, {"coin": "ETH", "side": "short", "t": 5}]
    out = WB.merge_cp(rows)
    assert out[0]["cp"]["witness-a"]["p"] == .9 and out[0]["cp"]["witness-b"]["bf"] == 1 and out[1] is rows[1]

def test_reset_family_accepts_only_back_filled_rows_before_the_reset():
    reset = LY.LAYER_RESET["witness-whales"]
    rows = [{"t": reset - 100, "cp": {"witness-whales": {"p": .5}}}, {"t": reset - 100, "cp": {"witness-whales": {"p": .5, "bf": 1}}}, {"t": reset + 5, "cp": {"witness-whales": {"p": .5}}}]
    assert len(LY._fam_rows(rows, "witness-whales")) == 2
    assert len(LY._fam_rows([dict(x, cp={"witness-cvd": x["cp"]["witness-whales"]}) for x in rows], "witness-cvd")) == 3

def test_reset_family_old_live_opinion_is_void_before_reset(monkeypatch):
    r = LY.LAYER_RESET["witness-whales"]
    monkeypatch.setattr(WB, "wit_cp", lambda: {("A", "long", r - 10): {"witness-whales": {"p": .3, "bf": 1}}, ("A", "long", r + 10): {"witness-whales": {"p": .3, "bf": 1}}})
    out = WB.merge_cp([{"coin": "A", "side": "long", "t": r - 10, "cp": {"witness-whales": {"p": .99}}}, {"coin": "A", "side": "long", "t": r + 10, "cp": {"witness-whales": {"p": .99}}}])
    assert out[0]["cp"]["witness-whales"]["p"] == .3 and out[1]["cp"]["witness-whales"]["p"] == .99

def test_layers_scored_is_never_back_filled():
    import inspect; assert "witback" not in inspect.getsource(LY._scored)
