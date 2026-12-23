"""Market climate model (owner, Dec 9): no look-ahead, purge gaps, training-only band, honest verdicts, feeds the full-data Arbiter only
when proven and only with unseen-day forecasts, and the champion is untouched."""
import numpy as np, pandas as pd, pytest
from rm import climate as CL, config as C

DAY, H = 86400, 3600

def panel(days=420, coins=6, seed=0, lead=None):
    """hourly panel shaped like features.build (features see only earlier hours). lead: a column that knows the next 3 days' basket move
    (built from the future on purpose, to prove the machinery CAN find a real signal)."""
    rng = np.random.default_rng(seed); n = days * 24; t0 = 1_600_000_000 // DAY * DAY; T = t0 + np.arange(n) * H
    mk = rng.normal(0, 0.004, n); out = []
    for k in range(coins):
        r = rng.normal(0, 0.004, n) + mk; c = pd.Series(np.cumsum(r))
        f = pd.DataFrame({"coin": "BTC" if k == 0 else f"C{k}", "t": T})
        for w in (24, 72, 168): f[f"r{w}"] = (c - c.shift(w)).shift(1).values
        f["vol24"] = pd.Series(r).rolling(24).std().shift(1).values; f["tr50"] = (c - c.rolling(240).mean()).shift(1).values
        f["oi24"] = rng.normal(0, 1, n); f["w_dxy5"] = np.repeat(rng.normal(0, 1, days + 1), 24)[:n]; f["fg"] = rng.normal(50, 10, n)
        out.append(f)
    P = pd.concat(out, ignore_index=True)
    if lead is not None:
        m = pd.Series(mk).rolling(72).sum().shift(-73).values             # the coming 3 days of the common move
        P["oi24"] = np.tile(np.sign(np.nan_to_num(m)) * lead + rng.normal(0, 1, n), coins)
    return P

class J:
    def __init__(self, P): self.P = P; self.t = P.t.values; self.coin = P.coin.values

@pytest.fixture(autouse=True)
def small(monkeypatch):
    monkeypatch.setattr(CL, "MIN_TRAIN_DAYS", 150); monkeypatch.setattr(CL, "MIN_TEST_DAYS", 60); monkeypatch.setattr(CL, "STEP_DAYS", 20)

def test_no_lookahead():
    P = panel(); T = int(P.t.min()) + 300 * DAY
    P2 = P.copy(); fut = P2.t > T
    for c in ("r24", "r72", "r168", "vol24", "tr50", "oi24", "w_dxy5", "fg"): P2.loc[fut, c] = np.random.default_rng(9).normal(0, 5, fut.sum())
    a, b = CL.fit(J(P)), CL.fit(J(P2))
    oa, ob = a["oos"], b["oos"]
    ka = oa[oa.t <= T - 8 * DAY].sort_values(["coin", "t"]).reset_index(drop=True); kb = ob[ob.t <= T - 8 * DAY].sort_values(["coin", "t"]).reset_index(drop=True)
    assert len(ka) > 100 and len(ka) == len(kb)
    cols = [c for c in ka.columns if c not in ("t", "coin")]
    assert np.allclose(ka[cols].to_numpy(float), kb[cols].to_numpy(float), equal_nan=True)

def test_purge_gap():
    t = np.arange(0, 400) * DAY; T = 300 * DAY
    for h in (1, 3, 7):
        m = CL.train_mask(t, h, T); assert (t[m] + (h + CL.PURGE_DAYS) * DAY <= T).all() and m.sum() == 300 - h - CL.PURGE_DAYS + 1

def test_band_from_training_only():
    rng = np.random.default_rng(1); n = 500; t = np.arange(n) * DAY; X = rng.normal(size=(n, 3)); scale = np.full(n, 0.02)
    fwd = rng.normal(0, 0.03, n); a = CL.walk(t, X, fwd, scale, 1, {}); T = a["dates"][-1]
    fwd2 = fwd.copy(); late = t + (1 + CL.PURGE_DAYS) * DAY > T; fwd2[late] *= 50          # outcomes not yet complete at the last refit change
    b = CL.walk(t, X, fwd2, scale, 1, {})
    assert a["last"]["k"] == b["last"]["k"]
    k = CL.band_k(fwd[:300], scale[:300], 1); y, ok = CL.labels(fwd[:300], scale[:300], 1, k)
    assert 0.25 < (y[ok] == 1).mean() < 0.42

def test_verdicts():
    P = panel(seed=3); m = CL.fit(J(P))
    assert all(v["market"]["verdict"] == "not proven yet" for v in m["horizons"].values())      # pure noise is never 'proven'
    P = panel(seed=4, lead=3.0); m = CL.fit(J(P))
    assert m["horizons"]["3d"]["market"]["verdict"] == "proven", m["horizons"]["3d"]["market"]

def test_inject_only_when_proven(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATA_DIR", str(tmp_path))
    P = panel(seed=3); CL._save(CL.fit(J(P))); P0 = P.copy()
    assert CL.inject(J(P)) == [] and list(P.columns) == list(P0.columns)
    P = panel(seed=4, lead=3.0); m = CL.fit(J(P)); CL._save(m)
    assert CL.inject(J(P)) == []                                                    # proven once is not enough (hysteresis)
    for v in m["horizons"].values():
        for k in ("market", "coin"): v[k]["provenStreak"] = 2 if v[k].get("verdict") == "proven" else 0
    CL._save(m); added = CL.inject(J(P)); assert "w_climm_up3" in added
    today = int(P.t.max()) // DAY * DAY; assert P.loc[P.t >= today, "w_climm_up3"].notna().all()     # live hours of today always carry a value
    oos = CL.cached()["oos"]; oos = oos[oos.t < today - 3 * DAY]; mk = oos[oos.coin == "_MKT"].set_index("t")
    P = P[P.t < today - 3 * DAY]
    day = (P.t.values // DAY) * DAY; exp = mk["up3"].reindex(day).to_numpy(np.float32)
    assert np.allclose(P["w_climm_up3"].to_numpy(), exp, equal_nan=True)
    first = m["horizons"]["3d"]["oosFrom"]; assert P.loc[P.t < first, "w_climm_up3"].isna().all()     # nothing before the first unseen day
    from rm import fulldata as FD
    assert "climate" in FD.groups(P)

def test_champion_untouched_and_side_gate():
    from rm import challengers as CH, referee as RF
    assert CH.CHAMP["climate"] is False and RF.CHAMP_DEFAULT["climate"] is False
    assert CH.cfg_of({}, "champion").get("climate") is False
    assert CL.side_ok({}, "long", 0) is None and RF._climate_side({}, "long", 0) is None
    R = {"climate": {"side": {"long": False, "short": True, "at": 1000}}}
    assert CL.side_ok(R, "short", 1000) is True and CL.side_ok(R, "long", 1000) is False and CL.side_ok(R, "long", 1000 + 7 * H) is None
    assert CL.side_now({"horizons": {"3d": {"market": {"verdict": "not proven yet"}}}}, {"market": {"3d": {"up": .9, "down": .05}}}) is None

def test_publish_and_forecast(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATA_DIR", str(tmp_path))
    P = panel(seed=4, lead=3.0); mem = {}
    CL.maybe_fit(J(P), mem); assert not mem["referee"]["climate"]["fed"]           # first proven fit: shown, not fed
    m = CL.cached(); m["fitAt"] = "2020-01-01 00:00"; CL._save(m)
    CL.maybe_fit(J(P), mem); c = mem["referee"]["climate"]
    assert set(c["horizons"]) == {"1d", "3d", "7d"} and "3d" in c["proven"] and c["fed"]
    f = c["now"]["market"]["3d"]; assert abs(f["up"] + f["side"] + f["down"] - 1) < 0.01
    assert c["side"] is not None and set(c["side"]) >= {"long", "short"}
    import json; assert len(json.dumps(c)) < 20000                                         # memory stays small

def test_bootstrap_rejects_noise():
    rng = np.random.default_rng(5); n = 600; t = np.repeat(np.arange(200), 3) * DAY; y = rng.integers(0, 3, n)
    ref = np.full((n, 3), 1 / 3); p = rng.dirichlet([20, 20, 20], n)
    assert CL.boot_gain(t, y, p, ref) < 0


# ── Dec 23: the forecast may only block, and only in the Arbiter's own paper record ──
def test_blitz_never_hears_the_climate(monkeypatch):
    """the calls Blitz (and through it the real account) chooses from are the same whatever the forecast says, also with climate-side approved and proven"""
    from rm import shorts as SH, challengers as CH, referee as RF, test_v2 as V2
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04)); J_, B, S, rows = V2._stub([0.50, 0.715, 0.78, 0.95]); T = int(np.max(J_.t[rows]))
    for live in (True, False):
        got = []
        for side in (None, {"long": True, "short": True, "at": T}, {"long": False, "short": False, "at": T}):
            R = {"champ": {"cfg": {**CH.CHAMP, "climate": True}}, "override": {"short": {"live": live}}, "costs": {"estimate": 0.002, "measuredFills": 20}, "climate": {"side": side}}
            assert SH._entry_cfg(R)["climate"] is True and SH._entry_cfg(R)["v2"]; got.append(list(RF._cands(J_, B, R, None, SH._entry_cfg(R), rows, S, {})["short"]["grade"]))
        assert got[0] == got[1] == got[2] and any(got[0]) is live
    for f in ("shorts.py", "realcopy.py", "fast.py"): assert "climate" not in open(__import__("os").path.join(__import__("os").path.dirname(SH.__file__), f)).read().lower()

def test_the_paper_record_can_be_blocked_but_not_opened(monkeypatch):
    from types import SimpleNamespace as N
    from rm import referee as RF
    T = 1_797_000_000 // H * H; Jx = N(t=np.array([T]), coin=np.array(["SOL"]), dvol=np.array([.03])); B = {"sides": {"short": {"live": True}}}; opened = []
    monkeypatch.setattr(RF, "_cands", lambda *a, **k: {"short": {"grade": ["A"], "ev": [1.0], "pt": [.8], "stop": [.03], "be": [.6], "T": [.02], "Hz": [48]}}); monkeypatch.setattr(RF, "_open", lambda *a, **k: opened.append(1))
    monkeypatch.setattr(RF.time, "time", lambda: T + 60)
    def go(climate, live, cfg={}):
        opened.clear(); A = {"open": [], "closed": [], "cash": 500.0, "equity": 500.0}; R = {"override": {"short": {"live": live}}, "climate": {"side": None if climate is None else {"short": climate, "long": climate, "at": T}}}
        RF._trade(Jx, B, R, None, A, {"climate": True, "relaxedBar": True, **cfg}, np.array([0]), {}, {T: "up-calm"}, {}, "2026-12-12 00:00", T, {}, lambda *a: None); return len(opened)
    assert go(None, True) == 1 and go(True, True) == 1 and go(False, True) == 0            # it can block
    assert go(True, False) == 0 and go(None, False) == 0                                   # it cannot open a side the live record switched off
