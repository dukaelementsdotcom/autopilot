"""Dec 9: a data witness may shift the Arbiter's odds by at most MAX_SHIFT log-odds; constant columns carry no signal."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from rm import livew as LW

def test_shift_capped():
    rng = np.random.default_rng(0); n = 400
    base = np.full(n, 0.5); x = rng.normal(size=n) * 50; y = (x > 0).astype(float)
    Xc = np.column_stack([LW._lg(base), x]); m = LogisticRegression(C=100, max_iter=500).fit(Xc, y)
    p = LW._capped(m, base, Xc); lo, hi = 1 / (1 + np.e), 1 / (1 + np.exp(-1))
    assert p.min() >= lo - 1e-9 and p.max() <= hi + 1e-9

def test_constant_column_gives_zero_z():
    X = np.column_stack([np.ones(10), np.arange(10.0), np.full(10, np.nan)])
    sd = LW._sd(X); assert np.isinf(sd[0]) and np.isfinite(sd[1]) and np.isinf(sd[2])


# ── Dec 13 (witness strictness A): whales / CFTC overconfidence ───────────────────────────────────────────────────────────
import pandas as pd
from types import SimpleNamespace as NS
from rm import witnesses as W

DAY = 86400; H = 3600; T0 = 1_760_000_000 // DAY * DAY

class _Extreme:
    """a model that is absurdly sure whatever it is shown (what the old whales / CFTC witnesses did)"""
    def __init__(self, p): self.p = p
    def predict_proba(self, X): n = len(X); return np.column_stack([np.full(n, 1 - self.p), np.full(n, self.p)])

def _shift(out, base): return np.abs(LW._lg(out) - LW._lg(base))

def test_cap_holds_on_every_path_a_witness_can_take():
    rng = np.random.default_rng(1); base = rng.uniform(0.05, 0.95, 200)
    J = NS(P=pd.DataFrame({"c1": rng.normal(size=300), "c2": rng.normal(size=300)})); rows = np.arange(200)
    for p in (1e-4, 0.9999):
        # live path (recorder / whales / news / auto-discovered tables such as CFTC): livew.prob_rows
        m = {"cols": ["c1", "c2"], "sides": {"short": {"comb": _Extreme(p), "mu": [0, 0], "sd": [1, 1]}}}
        assert _shift(LW.prob_rows(m, "short", J, rows, base), base).max() <= LW.MAX_SHIFT + 1e-6
        # ... and through the one door every witness uses (witnesses.prob_rows), for a live model
        W._MC["zz-live"] = (None, {**m, "live": True, "bundle": "b", "want": ["c1", "c2"]}); W.WITNESSES["zz-live"] = {"cols": ["c1", "c2"], "what": "t", "live": True}
        out = W.prob_rows("zz-live", "short", J, rows, {}, {"trainedAt": "b"}, base=base)
        assert _shift(out, base).max() <= LW.MAX_SHIFT + 1e-6
        # historical path (macro, on-chain, ... : a model trained on the discovery years + a combiner): same cap
        hist = {"cols": ["c1", "c2"], "bundle": "b", "want": ["c1", "c2"], "sides": {"short": {"model": _Extreme(p), "comb": _Extreme(p), "order": ["f1", "w:zz-hist"]}}}
        W._MC["zz-hist"] = (None, hist); W.WITNESSES["zz-hist"] = {"cols": ["c1", "c2"], "what": "t"}
        out = W.prob_rows("zz-hist", "short", J, rows, {"f1": base}, {"trainedAt": "b"}, base=base)
        assert _shift(out, base).max() <= LW.MAX_SHIFT + 1e-6
    for n in ("zz-live", "zz-hist"): W._MC.pop(n, None); W.WITNESSES.pop(n, None)

def _weekly_panel(weeks=5, coins=("AAA", "BBB", "CCC", "DDD"), rng=None):
    rng = rng or np.random.default_rng(0); rows = []
    wk_val = rng.normal(size=weeks + 1) * 1000
    for h in range(weeks * 7 * 24):
        t = T0 + h * H
        for c in coins: rows.append((c, t, wk_val[h // (7 * 24)], rng.normal(), rng.normal()))
    return pd.DataFrame(rows, columns=["coin", "t", "weekly", "hourly1", "hourly2"])

def test_weekly_constant_column_is_dropped_and_hourly_ones_are_kept():
    P = _weekly_panel(5); X = P[["weekly", "hourly1", "hourly2"]].values
    keep, dropped = LW.audit_cols(X, P.t.values, P.coin.values, ["weekly", "hourly1", "hourly2"])
    assert keep == ["hourly1", "hourly2"] and "weekly" in dropped and "week" in dropped["weekly"]
    P = _weekly_panel(LW.MIN_READINGS + 4)                                    # with enough weekly readings a model may learn from it
    keep, dropped = LW.audit_cols(P[["weekly", "hourly1"]].values, P.t.values, P.coin.values, ["weekly", "hourly1"])
    assert keep == ["weekly", "hourly1"] and not dropped

def test_count_or_constant_column_is_dropped():
    rng = np.random.default_rng(2); n = 600; t = T0 + np.arange(n) * H; coin = np.array(["AAA"] * n)
    cnt = rng.integers(-3, 4, n).astype(float)                                # a head count: 7 values
    X = np.column_stack([cnt, np.full(n, 3.0), rng.normal(size=n)])
    keep, dropped = LW.audit_cols(X, t, coin, ["cnt", "const", "ok"])
    assert keep == ["ok"] and set(dropped) == {"cnt", "const"}

def test_fit_gives_a_week_dummy_column_no_weight_and_no_absurd_odds(monkeypatch):
    """the CFTC failure in miniature: outcomes depend on WHICH WEEK it is; the weekly column would 'explain' that perfectly. It must be left out
    (zero weight), and whatever model is trained, no odds may move more than MAX_SHIFT from the Arbiter's."""
    from rm import archive
    rng = np.random.default_rng(3); P = _weekly_panel(5, rng=rng); P["hourly3"] = rng.normal(size=len(P))
    wk = (P.t.values - T0) // (7 * DAY); rate = np.array([0.2, 0.8, 0.3, 0.7, 0.4])[wk]
    J = NS(P=P, coin=P.coin.values, t=P.t.values)
    lo = np.log(rate / (1 - rate)) + 2.0 * P["hourly1"].values                  # the week AND one real hourly measurement drive the outcome: the hourly one lets the exam pass
    rate = 1 / (1 + np.exp(-lo))
    rows = [{"t": int(t), "coin": c, "side": s, "prob": 0.5, "y": float(rng.random() < r)} for t, c, r in zip(P.t.values, P.coin.values, rate) for s in ("long", "short")]
    monkeypatch.setattr(archive, "read", lambda n: []); monkeypatch.setattr(LW, "first_t", lambda n: T0 - 3 * DAY)
    monkeypatch.setitem(LW.LIVE, "zz-week", {"cols": ["weekly", "hourly1", "hourly2", "hourly3"], "what": "t", "warm": 0, "strict": True})
    out = LW.fit("zz-week", J, {"trainedAt": "b", "sides": {"long": 1, "short": 1}}, {"ledger": rows}, log=lambda *a: None)
    assert "weekly" in out["dropped"] and "weekly" not in out["cols"]
    assert out["sides"], out.get("why")                                       # at least one side passed its exam, so the loop below really runs
    for side, s in out["sides"].items():                                      # (a side may fail its exam; any side that joined carries no weekly weight)
        assert len(s["mu"]) == len(out["cols"]) == 3
        base = np.full(len(P), 0.5); o = LW.prob_rows(out, side, J, np.arange(len(P)), base); assert _shift(o, base).max() <= LW.MAX_SHIFT + 1e-6

def test_auto_discovered_weekly_table_is_measured_as_change_and_names_never_clash(tmp_path, monkeypatch):
    t = (T0 + np.arange(40) * 7 * DAY + 20 * H + 1800).astype("int64"); rng = np.random.default_rng(4)
    lvl = 1000 + np.cumsum(rng.normal(size=40) * 20) + np.arange(40) * 30           # a drifting level (like open interest over the years)
    pd.DataFrame({"t": t, "market": "BITCOIN - CME", "dealer_positions_long_all": lvl, "dealer_positions_short_all": lvl * 0.5}).to_parquet(tmp_path / "zzweekly.parquet")
    monkeypatch.setattr(LW, "_ext_files", lambda: [str(tmp_path / "zzweekly.parquet")]); monkeypatch.setattr(LW, "AUTO_SKIPPED", {})
    spec = LW.discover()["auto-zzweekly"]
    assert spec["weekly"] and spec["strict"] and len(spec["cols"]) == len(set(spec["cols"])) == 4        # dealer long / short used to share one name
    assert all(c.endswith(("_chg", "_z")) for c in spec["cols"])                  # no raw level column
    P = pd.DataFrame({"coin": "BTC", "t": T0 + 39 * 7 * DAY + np.arange(0, 7 * 24 * 2) * H}); o = LW.auto_features(P, "auto-zzweekly", spec)
    v = o[spec["cols"][0]]; assert np.nanmax(np.abs(v)) < 1.0                    # a relative change, not a drifting level in the thousands
