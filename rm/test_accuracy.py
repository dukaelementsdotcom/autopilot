"""Tests for the data-accuracy fixes (owner, Dec 8): capped forward-fill, retries + gap refill, NaN (not 0) for missing liquidations,
hourly liquidation witness, Polymarket by kind of market, no blind averaging across entities. Synthetic data, mocked HTTP.
Run: python -m pytest rm/test_accuracy.py -q"""
import json, os, time, numpy as np, pandas as pd
from . import config as C, fetch_ext as FX, liq, livew as LW

H = 3600; DAY = 86400

def _dirs(tmp, monkeypatch):
    monkeypatch.setattr(C, "DATA_DIR", str(tmp / "data")); monkeypatch.setattr(C, "STATE_DIR", str(tmp / "state"))
    os.makedirs(f"{C.DATA_DIR}/ext"); os.makedirs(f"{C.DATA_DIR}/raw"); os.makedirs(f"{C.STATE_DIR}/collect")

class Resp:
    def __init__(self, data, code=200): self.data, self.status_code, self.ok = data, code, code < 400
    def json(self): return self.data

# ── 1. capped forward-fill ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_daily_ffill_capped(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch)
    t0 = 1_700_000_000 // DAY * DAY; days = np.arange(t0, t0 + 20 * DAY, DAY)             # feed dies after day 19
    pd.DataFrame({"t": days, "fg": np.arange(20.0)}).to_parquet(FX.EXT("fng"), index=False)
    idx = np.arange(t0 + 10 * DAY, t0 + 30 * DAY, H)
    M = FX.market_frame(idx, None)
    assert M.fg.iloc[0] == 9.0                                            # known from day 10: day 9's value
    last_known = days[-1] + DAY                                            # the last value becomes known here
    assert M.fg.loc[last_known + 40 * H] == 19.0                          # still held within the cap
    assert M.fg.loc[last_known + 60 * H] != M.fg.loc[last_known + 60 * H]  # dead feed: NaN, not the last value forever
    assert M.fg.iloc[-1] != M.fg.iloc[-1]

def test_freshness_visible(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); now = int(time.time()); t = now // DAY * DAY - 5 * DAY
    pd.DataFrame({"t": [t], "fg": [50.0]}).to_parquet(FX.EXT("fng"), index=False)
    f = FX.freshness(now)
    assert f["fng"]["ageHours"] >= 120 and f["fng"]["newest"] and f["stab"]["newest"] is None

# ── 2. retry + gap refill ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_fetch_retries(monkeypatch):
    monkeypatch.setattr(FX, "SLEEP", lambda s: None); calls = []
    seq = [Resp({}, 500), Resp({}, 429), Resp([[1, 2]])]
    monkeypatch.setattr(FX.S, "get", lambda *a, **k: (calls.append(1), seq[len(calls) - 1])[1])
    assert FX._fetch("u", {}) == [[1, 2]] and len(calls) == 3
    monkeypatch.setattr(FX.S, "get", lambda *a, **k: Resp({}, 500))
    assert FX._fetch("u", {}, tries=2) is None                           # failure is None, never an empty list

def test_gaps_found_and_bounded(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); now = int(time.time()) // H * H; t = np.arange(now - 100 * H, now - 3 * H, H)
    keep = np.array([x for x in t if not (now - 70 * H <= x < now - 60 * H) and x != now - 30 * H])
    pd.DataFrame({"t": keep, "c": 1.0}).to_parquet(FX.EXT("cb_BTC"), index=False)
    g = FX._gaps("cb_BTC", now=now)
    assert g == [(now - 70 * H, now - 61 * H), (now - 30 * H, now - 30 * H)]
    assert FX._gaps("nonexistent") == []

def test_coinbase_refills_middle_gap(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); monkeypatch.setattr(FX, "SLEEP", lambda s: None); now = int(time.time()) // H * H
    t = np.arange(now - 100 * H, now - 2 * H, H); hole = (now - 60 * H, now - 50 * H)
    pd.DataFrame({"t": [x for x in t if not hole[0] <= x <= hole[1]], "c": 1.0}).to_parquet(FX.EXT("cb_BTC"), index=False)
    def get(url, params=None, timeout=None):
        s = int(pd.Timestamp(params["start"].rstrip("Z"), tz="UTC").timestamp()); e = int(pd.Timestamp(params["end"].rstrip("Z"), tz="UTC").timestamp())
        if get.n == 0: get.n += 1; return Resp({}, 500)                  # first window fails once: retried, not dropped
        return Resp([[x, 0, 0, 0, 2.0, 1] for x in range(s // H * H, e + 1, H) if x < now])
    get.n = 0; monkeypatch.setattr(FX.S, "get", get)
    FX.coinbase()
    d = pd.read_parquet(FX.EXT("cb_BTC")); have = set(d.t)
    assert all(x in have for x in range(hole[0], hole[1] + 1, H)), "gap was refilled"
    assert FX.INFO["cb_BTC"]["gapsOpenAfter"] == 0 and FX.INFO["cb_BTC"]["failedWindows"] == 0

def test_gap_windows_bounded(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); now = int(time.time()) // H * H; t = np.arange(now - 400 * H, now - 2 * H, 2 * H)        # a hole every other hour
    pd.DataFrame({"t": t, "dvol": 1.0}).to_parquet(FX.EXT("dvol_BTC"), index=False)
    seen = []; monkeypatch.setattr(FX, "_dv_window", lambda cur, a, b: (seen.append((a, b)), [])[1]); monkeypatch.setattr(FX, "SLEEP", lambda s: None)
    FX.dvol("BTC")
    assert len([w for w in seen]) <= 1 + FX.MAX_GAP_WINDOWS + 1

def test_dvol_failed_window_counted(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); monkeypatch.setattr(FX, "SLEEP", lambda s: None); monkeypatch.setattr(FX.S, "get", lambda *a, **k: Resp({}, 500))
    assert FX.dvol("ETH") == 0 and FX.INFO["dvol_ETH"]["failedWindows"] >= 1

# ── 3. liquidations stay NaN when missing ──────────────────────────────────────────────────────────────────────────────────
def test_pull_keeps_missing_nan(monkeypatch):
    items = [{"symbol": "A", "history": [{"t": 3600, "l": 5, "s": 0}, {"t": 7200, "l": None}, {"t": 10800}]}]
    monkeypatch.setattr(liq, "_get", lambda *a, **k: items)
    df, _, _ = liq._pull({"BTC": ["A"]}, "1hour", 0, 1, 1e9, time.time()); df = df.set_index("t")
    assert df.loc[3600, "l"] == 5 and df.loc[3600, "s"] == 0                # a reported zero is a zero
    assert np.isnan(df.loc[7200, "l"]) and np.isnan(df.loc[10800, "s"])      # absent is NaN

def _panel(t0, n, coins=("BTC", "ETH")):
    return pd.DataFrame([(c, t0 + i * H) for c in coins for i in range(n)], columns=["coin", "t"])

def test_daily_missing_day_is_nan(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); t0 = 1_600_000_000 // DAY * DAY; n = 450; rng = np.random.default_rng(1)
    rows = [(t0 + i * DAY, c, float(rng.uniform(1e6, 5e6)), float(rng.uniform(1e6, 5e6))) for i in range(n) for c in ("BTC", "ETH") if not (c == "ETH" and 300 <= i < 305)]
    pd.DataFrame(rows, columns=["t", "coin", "l", "s"]).to_parquet(liq.P_D(), index=False)
    P = _panel(t0 + 295 * DAY, 24 * 14)
    o = liq.daily_features(P)
    e = P.coin.values == "ETH"; tt = P.t.values
    day302 = (tt >= t0 + 302 * DAY + DAY + H) & (tt < t0 + 302 * DAY + 2 * DAY)       # the hours that would use missing day 302
    assert np.isnan(o["w_l_net1"][e & day302]).all() and np.isnan(o["w_l_size1"][e & day302]).all()
    assert np.isfinite(o["w_l_net1"][(P.coin.values == "BTC") & day302]).all()
    assert np.isfinite(o["w_l_mnet1"][day302]).all()                                   # market-wide: half the coins still reported

def test_daily_dead_feed_goes_nan(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); t0 = 1_600_000_000 // DAY * DAY; n = 450; rng = np.random.default_rng(2)
    pd.DataFrame([(t0 + i * DAY, "BTC", float(rng.uniform(1e6, 2e6)), float(rng.uniform(1e6, 2e6))) for i in range(n)], columns=["t", "coin", "l", "s"]).to_parquet(liq.P_D(), index=False)
    P = _panel(t0 + (n - 1) * DAY, 24 * 8, ("BTC",)); o = liq.daily_features(P)
    assert np.isfinite(o["w_l_net1"][:20]).any() and np.isnan(o["w_l_net1"][-24:]).all()

# ── 4. hourly liquidation witness ──────────────────────────────────────────────────────────────────────────────────────────
def test_hourly_features_lag_and_nan(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); t0 = 1_700_000_000 // H * H; n = 24 * 20; rng = np.random.default_rng(3)
    rows = []
    for i in range(n):
        for c in ("BTC", "ETH"):
            if c == "ETH" and 200 <= i < 210: continue                             # ETH feed missing for 10 hours
            l, s = (1e6, 0.0) if i == 300 else (float(rng.uniform(1e5, 2e5)), float(rng.uniform(1e5, 2e5)))
            rows.append((t0 + i * H, c, l, s))
    pd.DataFrame(rows, columns=["t", "coin", "l", "s"]).to_parquet(liq.P_H(), index=False)
    P = _panel(t0 + 250 * H, 200); o = liq.hourly_features(P)
    assert set(liq.HCOLS) <= set(o) and all(len(v) == len(P) for v in o.values())
    # no look-ahead: the spike hour (i=300, long-only) first shows up in row i=301
    b = P.coin.values == "BTC"; ti = (P.t.values - t0) // H
    assert abs(o["w_l_hnet6"][b & (ti == 300)][0]) < 0.2
    assert o["w_l_hnet6"][b & (ti == 301)][0] > 0.3 and o["w_l_hsp1"][b & (ti == 301)][0] > 3
    e = P.coin.values == "ETH"; assert np.isnan(o["w_l_hnet6"][e & (ti == 205)]).all()   # missing hours: NaN, never 0
    assert np.isnan(o["w_l_hnet6"][ti > n]).all()                                        # beyond the stored data: NaN (no carry-forward)
    from . import witnesses as W
    assert "liqh" in W.WITNESSES and set(W.WITNESSES["liqh"]["cols"]) == set(liq.HCOLS)

# ── 5. recorder liquidations: missing hour NaN, quiet hour with the recorder up = 0 ──────────────────────────────────────────
def test_recorder_liq_missing_is_nan(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); t0 = 1_700_000_000 // H * H; n = 24 * 12; ts = [t0 + i * H for i in range(n)]
    down = set(range(100, 160))                                                     # recorder down for 60 hours
    dep = pd.DataFrame([(c, t, 1.0, 1.0, 0.0) for c in ("BTC", "ETH") for i, t in enumerate(ts) if i not in down], columns=["coin", "t", "b1", "a1", "imb1"])
    fund = pd.DataFrame([(c, t, 1e-4, 1.0) for c in ("BTC", "ETH") for t in ts], columns=["coin", "t", "fr", "prem"])
    liqs = pd.DataFrame([(c, ts[i], 100.0, 50.0, 1) for c in ("BTC", "ETH") for i in range(0, n, 7) if i not in down], columns=["coin", "t", "liqL", "liqS", "liqN"])
    for nm, df in (("rec_depth", dep), ("rec_funding", fund), ("rec_liq", liqs)): df.to_parquet(f"{C.STATE_DIR}/collect/{nm}.parquet", index=False)
    P = pd.DataFrame([(c, t) for c in ("BTC", "ETH") for t in ts], columns=["coin", "t"]); o = LW.recorder_features(P)
    ti = (P.t.values - t0) // H
    assert np.isnan(o["w_r_lnet24"][ti == 150]).all() and np.isnan(o["w_r_mlnet24"][ti == 150]).all()      # unknown, not 'no liquidations'
    assert np.isfinite(o["w_r_lnet24"][ti == 50]).all()                                                    # recorder up, quiet hours = true zeros

# ── 6. Polymarket by kind + entity-safe auto join ──────────────────────────────────────────────────────────────────────────
def test_poly_category():
    from .collect_more import poly_category as pc
    assert pc("Will the Fed decrease interest rates by 25 bps?") == "fed_cut" and pc("Will the Fed increase interest rates by 25 bps?") == "fed_hike"
    assert pc("Will there be no change in Fed interest rates?") == "fed_hold" and pc("US recession in 2026?") == "recession"
    assert pc("Will Bitcoin dip to $50,000?") == "btc_dn" and pc("Will Bitcoin reach $90,000?") == "btc_up" and pc("Trump out as President?") == "other"

def test_poly_features_weighted_by_kind(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); t0 = 1_700_000_000 // H * H; rows = []
    for i in range(60):
        t = t0 + i * H
        rows += [{"t": t, "id": "a", "question": "Will the Fed decrease interest rates by 25 bps?", "yes": 0.2, "vol24": 1000.0},
                 {"t": t, "id": "b", "question": "Will the Fed decrease interest rates by 50 bps?", "yes": 0.6, "vol24": 3000.0},
                 {"t": t, "id": "c", "question": "Will Bitcoin reach $90,000 by Dec 31?", "yes": 0.30 + (0.1 if i >= 30 else 0), "vol24": 500.0},
                 {"t": t, "id": "d", "question": "Will Trump be Person of the Year?", "yes": 0.99, "vol24": 1e6}]
    pd.DataFrame(rows).to_parquet(f"{C.STATE_DIR}/collect/poly.parquet", index=False)
    P = pd.DataFrame({"coin": "BTC", "t": [t0 + i * H for i in range(70)]}); o = LW.poly_features(P)
    assert abs(o["w_p_fedcut"][10] - (0.2 * 1001 + 0.6 * 3001) / 4002) < 1e-4          # volume-weighted, the Trump market is not in it
    assert np.isnan(o["w_p_fedcut"][0])                                                  # row 0 would need the hour-0 snapshot before it is over
    assert np.isnan(o["w_p_btcup24"][10]) and abs(o["w_p_btcup24"][40] - 0.1) < 1e-4   # change in the odds of the same market over 24h
    assert np.isnan(o["w_p_fedcut"][-1])                                                 # snapshots stop: held 3h at most, then NaN
    assert "poly" in LW.LIVE and "poly.parquet" in LW.KNOWN_COLLECT and "auto-poly" not in LW.AUTO

def test_auto_join_no_blind_average_over_entities(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); import pyarrow.parquet as pq
    t0 = 1_700_000_000 // H * H; rows = [(t0 + i * H, tk, f, 0.5) for i in range(48) for tk, f in (("X", 10.0), ("Y", 5.0))]
    p = f"{C.DATA_DIR}/raw/ext/zz_flows.parquet"; os.makedirs(os.path.dirname(p))
    pd.DataFrame(rows, columns=["t", "ticker", "flow_usd", "ratio"]).to_parquet(p, index=False)
    monkeypatch.setattr(LW, "AUTO_SKIPPED", {}); sp = LW.discover(); nm = [k for k in sp if "zzflows" in k][0]; spec = sp[nm]
    assert spec["num"] == ["flow_usd"] and spec["ent"] == ["ticker"] and any("ratio" in w for w in LW.AUTO_SKIPPED[nm])
    P = pd.DataFrame({"coin": "BTC", "t": [t0 + i * H for i in range(40)]}); o = LW.auto_features(P, nm, spec)
    v = [k for k in o if not k.endswith("_z")][0]
    assert o[v][30] == 15.0                                                              # summed over tickers (10 + 5), not averaged to 7.5

def test_auto_join_unchanged_without_entities(tmp_path, monkeypatch):
    _dirs(tmp_path, monkeypatch); t0 = 1_700_000_000 // H * H
    p = f"{C.DATA_DIR}/raw/ext/zz_plain.parquet"; os.makedirs(os.path.dirname(p))
    pd.DataFrame({"t": [t0 + i * H for i in range(48)], "x": np.arange(48.0)}).to_parquet(p, index=False)
    sp = LW.discover(); nm = [k for k in sp if "zzplain" in k][0]
    assert sp[nm]["ent"] == [] and sp[nm]["num"] == ["x"]
