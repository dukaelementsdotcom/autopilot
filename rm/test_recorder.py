"""Recorder upgrade (owner, Dec 8): hourly aggregation of the new bands / venues, the recorder witness's w_ columns, the fresh order-book witness.
Synthetic data and a mocked server only (no network).  Run: python -m pytest -q rm/test_recorder.py"""
import json, os
import numpy as np, pandas as pd
import pytest
from . import config as C, collect, livew

H = 3600; T0 = 1_800_000_000 // H * H            # a whole hour


def _minute_rows(h, coin, cov, mid=100.0, b=1.0, a=1.0, venue=None, n=3):
    rows = []
    for i in range(n):
        r = dict(t=h + 60 * i, c=coin, mid=mid, spr=2.0, b02=1000 * b, a02=1000 * a, b05=2000 * b, a05=2000 * a, b1=3000 * b, a1=3000 * a, b2=4000 * b, a2=4000 * a, cov=cov)
        if cov >= 500: r.update(b5=9000 * b, a5=9000 * a)
        if venue: r["venue"] = venue
        rows.append(r)
    return rows


# ── hourly aggregation ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_agg_depth_bands_and_coverage():
    rows = _minute_rows(T0, "AAA", cov=600, b=3, a=1) + _minute_rows(T0, "BBB", cov=30, b=3, a=1)        # AAA's book reaches 6%, BBB's only 0.3%
    df = pd.DataFrame(rows); df["h"] = (df.t // H * H).astype("int64")
    g = collect.agg_depth(df, ["c"]).set_index("c")
    for c in ("b05", "a05", "b2", "a2", "b5", "a5", "cov", "imb1", "imb02c", "imb05c", "imb1c", "imb2c", "imb5c", "n", "front", "d05c"):
        assert c in g.columns
    assert g.loc["AAA", "imb5c"] == pytest.approx(0.5) and g.loc["AAA", "imb2c"] == pytest.approx(0.5)
    assert np.isnan(g.loc["BBB", "imb2c"]) and np.isnan(g.loc["BBB", "imb1c"]) and np.isnan(g.loc["BBB", "imb5c"])      # cut short by the depth limit: not a value
    assert g.loc["BBB", "imb02c"] == pytest.approx(0.5) and np.isnan(g.loc["BBB", "imb05c"])
    assert g.loc["BBB", "imb1"] == pytest.approx(0.5)                          # the old measure keeps its meaning (raw sums)
    assert g.loc["AAA", "n"] == 3 and g.loc["AAA", "front"] == pytest.approx(np.log(0.5))


def test_agg_depth_old_rows_without_new_fields():
    df = pd.DataFrame([dict(t=T0, c="AAA", mid=1.0, spr=1.0, b02=5, a02=5, b1=10, a1=30)]); df["h"] = T0
    g = collect.agg_depth(df, ["c"])
    assert g.imb1.iloc[0] == pytest.approx(-0.5) and np.isnan(g.imb2c.iloc[0]) and np.isnan(g.b2.iloc[0])


def test_agg_depth_missing_hours_absent():
    df = pd.DataFrame(_minute_rows(T0, "AAA", 600) + _minute_rows(T0 + 3 * H, "AAA", 600)); df["h"] = (df.t // H * H).astype("int64")
    assert sorted(collect.agg_depth(df, ["c"]).h) == [T0, T0 + 3 * H]


def test_agg_liq_venue():
    df = pd.DataFrame([dict(t=T0, c="AAA", venue="bybit", long=10, short=5, n=2), dict(t=T0 + 60, c="AAA", venue="bybit", long=1, short=0, n=1),
                       dict(t=T0, c="AAA", venue="okx", long=7, short=7, n=1)]); df["h"] = T0
    g = collect.agg_liq(df, ["c", "venue"]).set_index("venue")
    assert g.loc["bybit", "liqL"] == 11 and g.loc["bybit", "liqN"] == 3 and g.loc["okx", "liqS"] == 7


# ── rec(): mocked server ───────────────────────────────────────────────────────────────────────────────────────────────────
class FakeResp:
    def __init__(self, status=200, text="", js=None): self.status_code = status; self.text = text; self._js = js
    def json(self): return self._js


def _server(files, old=False):
    calls = []
    def get(url, params=None, headers=None, timeout=None):
        calls.append((url, params))
        if url.endswith("/rec/status"): return FakeResp(js={"writes": {"depth": 1}, "venues": {"bybit": {"ws": "connected"}}, "errors": 0})
        kind = params["kind"]
        if old and kind.endswith("_x"): return FakeResp(400, "bad request")
        rows = files.get(kind)
        if rows is None: return FakeResp(404, "none")
        since = params.get("since") or 0
        return FakeResp(200, "\n".join(json.dumps(r) for r in rows if r["t"] >= since))
    return get, calls


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path / "state")); monkeypatch.setattr(C, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("RM_OWN_RELAY", "http://own/api/live"); monkeypatch.setenv("RM_RELAY_KEY", "k")
    monkeypatch.setattr(collect.time, "sleep", lambda s: None)
    return tmp_path


def _now_h(): return int(pd.Timestamp.utcnow().timestamp()) // H * H - 5 * H


def test_rec_new_kinds_and_incremental(env, monkeypatch):
    h = _now_h()
    files = {"depth": _minute_rows(h, "BTC", 40), "depth_x": _minute_rows(h, "BTC", 300, venue="bybit") + _minute_rows(h, "BTC", 300, venue="okx", b=2),
             "liq": [dict(t=h, c="BTC", long=5, short=1, n=1)], "liq_x": [dict(t=h, c="BTC", venue="bybit", long=3, short=4, n=2), dict(t=h, c="BTC", venue="okx", long=1, short=0, n=1)]}
    get, calls = _server(files); monkeypatch.setattr(collect.S, "get", get)
    out = collect.rec(log=lambda *a: None)
    assert out["depth"] == 1 and out["depth_x"] == 2 and out["liq_x"] == 2 and out["funding"] == 0
    d = pd.read_parquet(collect.KEEP("rec_depth_x.parquet")); assert set(d.venue) == {"bybit", "okx"} and {"imb05c", "b2", "a2", "cov"} <= set(d.columns)
    assert set(pd.read_parquet(collect.KEEP("rec_liq_x.parquet")).venue) == {"bybit", "okx"}
    assert out["status"]["venues"]["bybit"]["ws"] == "connected"
    files["depth_x"] += _minute_rows(h + 2 * H, "BTC", 300, venue="bybit")             # next hour: an hour is added, the old one is not duplicated, the gap hour stays absent
    collect.rec(log=lambda *a: None)
    d = pd.read_parquet(collect.KEEP("rec_depth_x.parquet")); assert len(d) == 3 and sorted(d[d.venue == "bybit"].t) == [h, h + 2 * H]


def test_rec_old_server_and_failures(env, monkeypatch):
    h = _now_h(); files = {"depth": _minute_rows(h, "BTC", 40)}
    get, _ = _server(files, old=True); monkeypatch.setattr(collect.S, "get", get)
    out = collect.rec(log=lambda *a: None)                                             # a server that does not know the new kinds (400): old kinds still work
    assert out["depth"] == 1 and out["depth_x"] == 0 and out["liq_x"] == 0
    def boom(url, params=None, headers=None, timeout=None):
        if url.endswith("/rec/status"): return FakeResp(js={})
        if params["kind"] == "liq_x": raise RuntimeError("network down")
        return get(url, params=params, headers=headers, timeout=timeout)
    monkeypatch.setattr(collect.S, "get", boom)
    out = collect.rec(log=lambda *a: None)                                             # one kind failing is contained
    assert "error" in out["liq_x"] and out["depth"] in (0, 1)


# ── the witness measurements ───────────────────────────────────────────────────────────────────────────────────────────────
N = 120


def _build(env, gap=(50, 52), x_start=40):
    """hourly tables for AAA / BBB (BBB: not on the other venues). AAA's books: Binance leans bid, Bybit bid, OKX ask."""
    os.makedirs(collect.KEEP(""), exist_ok=True); hs = [T0 + i * H for i in range(N) if not (gap[0] <= i < gap[1])]
    def depth(venue_b, venue_a, coin, venue=None):
        r = pd.DataFrame({"coin": coin, "t": hs, "spr": 2.0, "b02": 100.0 * venue_b, "a02": 100.0 * venue_a, "b05": 200.0 * venue_b, "a05": 200.0 * venue_a,
                          "b1": 300.0 * venue_b, "a1": 300.0 * venue_a, "b2": 400.0, "a2": 400.0, "cov": 600.0, "n": 60})
        r["imb1"] = (r.b1 - r.a1) / (r.b1 + r.a1)
        for tag in ("02", "05", "1", "2"): r[f"imb{tag}c"] = (r[f"b{tag}"] - r[f"a{tag}"]) / (r[f"b{tag}"] + r[f"a{tag}"])
        r["d05c"] = r.b05 + r.a05; r["front"] = np.log((r.b02 + r.a02) / (r.b05 + r.a05))
        if venue: r["venue"] = venue
        return r
    pd.concat([depth(3, 1, "AAA"), depth(2, 1, "BBB")]).to_parquet(collect.KEEP("rec_depth.parquet"), index=False)
    xs = [h for h in hs if h >= T0 + x_start * H]
    dx = pd.concat([depth(3, 1, "AAA", "bybit"), depth(1, 3, "AAA", "okx")]); dx = dx[dx.t.isin(xs)]; dx.to_parquet(collect.KEEP("rec_depth_x.parquet"), index=False)
    f = pd.DataFrame([dict(coin=c, t=h, fr=1e-4, prem=1.0) for c in ("AAA", "BBB") for h in hs]); f.to_parquet(collect.KEEP("rec_funding.parquet"), index=False)
    l = pd.DataFrame([dict(coin=c, t=h, liqL=10.0, liqS=30.0, liqN=1) for c in ("AAA", "BBB") for h in hs[::2]]); l.to_parquet(collect.KEEP("rec_liq.parquet"), index=False)
    lx = pd.DataFrame([dict(coin="AAA", venue=v, t=h, liqL=100.0, liqS=0.0, liqN=1) for v in ("bybit", "okx") for h in xs[::2]]); lx.to_parquet(collect.KEEP("rec_liq_x.parquet"), index=False)
    P = pd.DataFrame([dict(coin=c, t=T0 + i * H) for c in ("AAA", "BBB") for i in range(N + 3)])
    return P


def _at(P, v, coin, i): return v[(P.coin == coin).values & (P.t == T0 + i * H).values][0]


def test_witness_columns_exist_and_spec_matches(env):
    P = _build(env); out = livew.recorder_features(P); fresh = livew.book_fresh_features(P)
    for c in livew.LIVE["recorder"]["cols"]: assert c in out, c
    for c in livew.LIVE["bookfresh"]["cols"]: assert c in fresh, c
    assert all(len(v) == len(P) for v in list(out.values()) + list(fresh.values()))
    assert all(c.startswith("w_") for c in list(out) + list(fresh))
    assert all(livew.features(P, log=lambda *a: None).get(c) is not None for c in livew.LIVE["bookfresh"]["cols"])


def test_cross_venue_agreement(env):
    P = _build(env); out = livew.recorder_features(P)
    i = 70                                                        # Binance +0.5, Bybit +0.5, OKX -0.5 -> the books partly disagree
    assert _at(P, out["w_r_ximb"], "AAA", i + 1) == pytest.approx((0.5 + 0.5 - 0.5) / 3)
    assert _at(P, out["w_r_xagree"], "AAA", i + 1) == pytest.approx((1 - 1 - 1) / 3)
    assert _at(P, out["w_r_xdiv"], "AAA", i + 1) == pytest.approx(0.5 - 0.0)                  # Binance vs the mean of (Bybit, OKX) = 0
    assert np.isnan(_at(P, out["w_r_ximb"], "BBB", i + 1)) and np.isnan(_at(P, out["w_r_xagree"], "BBB", i + 1))     # not on the other venues: stays NaN
    assert np.isnan(_at(P, out["w_r_ximb"], "AAA", 30))                                          # before the other venues were recorded


def test_no_lookahead_and_gaps_stay_nan(env):
    P = _build(env, gap=(50, 52)); out = livew.recorder_features(P); fr = livew.book_fresh_features(P)
    assert np.isnan(_at(P, out["w_r_imb"], "AAA", 51)) and np.isnan(_at(P, out["w_r_imb"], "AAA", 52))          # hour 50/51 missing -> rows 51/52 NaN, not frozen
    assert np.isfinite(_at(P, out["w_r_imb"], "AAA", 53))
    assert np.isnan(_at(P, fr["w_b_h_imb05"], "AAA", 51)) and np.isfinite(_at(P, fr["w_b_h_imb05"], "AAA", 53))
    assert np.isnan(_at(P, fr["w_b_h_imb05"], "AAA", 0))                                           # hour 0's recording is first usable at row 1 (one hour later)
    assert _at(P, fr["w_b_h_imb05"], "AAA", 1) == pytest.approx(0.5)
    # changing the LAST recorded hours must not move any earlier row
    base = {k: v.copy() for k, v in {**out, **fr}.items()}
    for n in ("rec_depth", "rec_depth_x", "rec_liq", "rec_liq_x", "rec_funding"):
        d = pd.read_parquet(collect.KEEP(n + ".parquet")); late = d.t >= T0 + 100 * H
        for c in d.columns:
            if c not in ("coin", "t", "venue") and pd.api.types.is_numeric_dtype(d[c]): d.loc[late, c] = d.loc[late, c] * -7 + 5
        d.to_parquet(collect.KEEP(n + ".parquet"), index=False)
    new = {**livew.recorder_features(P), **livew.book_fresh_features(P)}
    early = (P.t < T0 + 101 * H).values
    for k in base:
        a, b = base[k][early], new[k][early]
        assert np.array_equal(np.isnan(a), np.isnan(b)) and np.allclose(a[~np.isnan(a)], b[~np.isnan(b)], atol=1e-5), k


def test_cross_venue_liquidations(env):
    P = _build(env); out = livew.recorder_features(P)
    assert np.isnan(_at(P, out["w_r_xliq24"], "AAA", 30)) and np.isnan(_at(P, out["w_r_xlshare"], "AAA", 30))     # other venues not recorded yet
    i = 100
    v = _at(P, out["w_r_xlnet24"], "AAA", i)          # last 24 h before row i: Binance 12 events x (10 long, 30 short); Bybit+OKX 12 events x 100 long each venue
    assert v == pytest.approx((12 * 30 - (12 * 10 + 12 * 200)) / (12 * 30 + 12 * 10 + 12 * 200), abs=0.05)
    assert out["w_r_mxlnet24"][P.t.values == T0 + i * H][0] < 0                                   # market-wide: longs paid
    share = out["w_r_xlshare"][P.t.values == T0 + i * H][0]; assert 0.7 < share < 1.0              # most of the money was on the other two venues
    assert out["w_r_mxlnet24"].dtype == np.float32


def test_first_last_t_and_known_tables(env):
    _build(env)
    assert livew.first_t("bookfresh") == T0 and livew.last_t("bookfresh") == T0 + (N - 1) * H
    assert {"rec_depth_x.parquet", "rec_liq_x.parquet"} <= livew.KNOWN_COLLECT                   # not mistaken for auto-discovered tables
    old = pd.read_parquet(collect.KEEP("rec_depth.parquet")).drop(columns=["cov"]); old.to_parquet(collect.KEEP("rec_depth.parquet"), index=False)
    assert livew.first_t("bookfresh") is None and livew.book_fresh_features(pd.DataFrame({"coin": ["AAA"], "t": [T0]})) == {}      # no covered rows yet -> nothing, no crash


def test_recorder_extra_blocks_survive_missing_files(env):
    P = _build(env)
    for n in ("rec_depth_x", "rec_liq_x"): os.remove(collect.KEEP(n + ".parquet"))
    out = livew.recorder_features(P)
    assert "w_r_imb" in out and "w_r_lnet24" in out and "w_r_imb2c" in out and "w_r_ximb" not in out
