"""Dec 9: shock alarm (step 2) - record and learn only. No look-ahead, honest record, verdicts, collectors."""
import os, json, gzip, numpy as np, pandas as pd
from rm import shocks as SH

H, DAY = 3600, 86400
T0 = 1_700_000_000 // DAY * DAY

def panel(n_h=24 * 60, coins=("BTC", "ETH", "SOL", "XRP", "ADA", "DOGE"), shocks=(), seed=1):
    """hourly bars; each shock = (hour index, size of the move in that hour, follow-through over the next 24h)"""
    rng = np.random.default_rng(seed); t = T0 + np.arange(n_h) * H; rows = []
    base = rng.normal(0, 0.004, n_h)
    for i, mv, follow in shocks:
        base[i] += mv
        base[i + 1:i + 25] += follow / 24
    for c in coins:
        r = base + rng.normal(0, 0.002, n_h); cl = 100 * np.exp(np.cumsum(r)); op = np.r_[100, cl[:-1]]
        wig = np.abs(rng.normal(0, 0.002, n_h)); hi = np.maximum(op, cl) * (1 + wig); lo = np.minimum(op, cl) * (1 - wig)
        rows.append(pd.DataFrame({"t": t, "coin": c, "_cl": cl, "_hi": hi, "_lo": lo}))
    return pd.concat(rows, ignore_index=True)

def test_robust_z_uses_past_only():
    x = np.random.default_rng(0).normal(size=500); a = SH.robust_z(x, n=100, min_n=50)
    y = x.copy(); y[400] = 50; b = SH.robust_z(y, n=100, min_n=50)
    assert np.allclose(a[:400], b[:400], equal_nan=True) and b[400] > 10      # changing hour 400 cannot change any earlier score

def test_price_gap_episode_direction_and_outcome():
    P = panel(shocks=[(24 * 30, -0.06, -0.03), (24 * 45, -0.06, +0.03)])
    R = SH.compute(P)
    bars = SH.learn_bars(R["S"]); Lv, comb = SH.levels(R["S"], bars, R["breadth"])
    E = SH.outcomes(SH.episodes(comb, Lv, R["S"], R["dir"]), R["btc"], R["mkt"], R["sd1"])
    e1 = E[E.h == T0 + 24 * 30 * H].iloc[0]; e2 = E[E.h == T0 + 24 * 45 * H].iloc[0]
    assert "gap" in e1.kinds and e1["dir"] == -1 and e2["dir"] == -1
    assert e1.cont24 > 0.015 and e2.cont24 < -0.015                           # the first drop continued, the second bounced
    assert R["breadth"].loc[T0 + 24 * 30 * H] >= 0.5                          # every coin jumped in the same hour

def test_features_see_only_the_previous_hour():
    P = panel(shocks=[(24 * 30, -0.06, 0.0)]); R = SH.compute(P)
    bars = SH.learn_bars(R["S"]); _, comb = SH.levels(R["S"], bars, R["breadth"])
    cols = SH.add_features(P, R["S"], comb); b = P[P.coin == "BTC"].set_index("t"); hs = T0 + 24 * 30 * H
    assert "sh_gap" in cols and "sh_level" in cols and "sh_since" in cols
    assert b.loc[hs, "sh_gap"] == np.float32(R["S"].gap.loc[hs - H])         # during the shock hour only the hour before is known
    assert b.loc[hs + H, "sh_gap"] == np.float32(R["S"].gap.loc[hs]) and b.loc[hs + H, "sh_level"] >= 2 and b.loc[hs + H, "sh_since"] == 0
    assert b.loc[hs, "sh_level"] < 2 and b.loc[hs + 5 * H, "sh_since"] == 4

def test_incomplete_hour_never_scores():
    P = panel(n_h=24 * 20); last = int(P.t.max())
    assert SH.compute(P, now=last + H)["S"].index.max() == last
    assert SH.compute(P, now=last + H - 60)["S"].index.max() == last - H       # the last bar is still open: dropped

def test_levels_combination():
    S = pd.DataFrame({"liq": [5, 3.5, 3.5, 5, 0], "thin": [0, 3.5, 3.5, 5, 0], "gap": [0, 0, 3.5, 3.5, 0], "stable": [0, 0, 0, 0, 80.0], "news": [0] * 5}, dtype=float)
    bars = {k: {"watch": 3.0, "alarm": 4.5} for k in ("liq", "thin", "gap", "news")}; bars["stable"] = dict(SH.STABLE_BP)
    _, comb = SH.levels(S, bars)
    assert list(comb) == [2, 2, 2, 3, 2]          # one alarm / two watches = alarm; two alarms = severe; a depeg of 0.8% = alarm

def test_liquidations_three_venues_and_lean():
    t = T0 + np.arange(24 * 20) * H; rng = np.random.default_rng(3)
    rec = pd.DataFrame({"coin": "BTC", "t": t, "liqL": rng.lognormal(13, 0.4, len(t)), "liqS": rng.lognormal(13, 0.4, len(t))})
    x = pd.concat([pd.DataFrame({"coin": "BTC", "venue": v, "t": t, "liqL": rng.lognormal(12, 0.4, len(t)), "liqS": rng.lognormal(12, 0.4, len(t))}) for v in ("bybit", "okx")])
    k = 24 * 15; rec.loc[k, "liqL"] *= 60; x.loc[x.t == t[k], "liqL"] *= 60
    s, lean, src = SH.liq_score(rec, x)
    assert set(src) == {"binance", "bybit", "okx"} and s.loc[t[k]] > 6 and lean.loc[t[k]] > 0.9
    x.loc[x.t == t[k + 1], "liqL"] = np.nan; s2, _, _ = SH.liq_score(rec, x.dropna())
    assert np.isfinite(s2.loc[t[k + 1]])                                       # a venue missing an hour: the others still score it

def test_merge_keeps_first_seen_marks_live_and_dedupes():
    old = pd.DataFrame({"h": [T0], "level": [2], "kinds": ["liq"], "main": ["liq"], "dir": [-1], "cont24": [np.nan], "live": [True], "seenAt": [T0 + H]})
    new = pd.DataFrame({"h": [T0, T0 + 2 * H, T0 + 30 * H], "level": [3, 2, 2], "kinds": ["liq,gap", "gap", "news"], "main": ["gap", "gap", "news"], "dir": [-1, -1, -1], "cont24": [0.01, 0.0, 0.0]})
    m = SH._merge_episodes(old, new, now_h=T0 + 31 * H)
    assert len(m) == 2                                                        # T0+2h is the same shock found again: not a new episode
    a = m[m.h == T0].iloc[0]; b = m[m.h == T0 + 30 * H].iloc[0]
    assert a.level == 2 and a.kinds == "liq" and a.cont24 == 0.01 and bool(a.live)   # first-seen fields kept, outcome filled in
    assert bool(b.live)

def test_study_verdicts():
    rng = np.random.default_rng(5)
    def eps(mean, n=40):
        return pd.DataFrame({"h": T0 + np.arange(n) * 2 * DAY, "main": "gap", "dir": -1, "cont1": 0.0, "cont4": 0.0, "cont24": rng.normal(mean, 0.01, n),
                             "size1": 1.0, "size4": 1.0, "size24": 1.0, "live": False})
    assert SH.study(eps(0.02))["gap"]["verdict"].startswith("helps exits")
    assert SH.study(eps(-0.02))["gap"]["verdict"].startswith("shocks usually bounce")
    assert SH.study(eps(0.02, n=10))["gap"]["verdict"].startswith("learning")
    assert SH.study(eps(0.0005))["all"]["verdict"] == "no clear edge yet"

def test_news_hits(tmp_path):
    d = tmp_path / "news"; d.mkdir(); t = T0 + 10 * H
    items = [{"t": t, "topic": "crypto", "title": "Exchange X halts withdrawals after $50M exploit - CoinDesk", "pub": t - 600},
             {"t": t, "topic": "crypto", "title": "Exchange X halts withdrawals after $50M exploit - Reuters", "pub": t - 300},     # same story
             {"t": t, "topic": "regulation", "title": "Country Y bans crypto mining", "pub": t - 2 * H},
             {"t": t, "topic": "crypto", "title": "Old hack story resurfaces", "pub": t - 30 * H},                                   # stale
             {"t": t, "topic": "macro", "title": "Bank hacked", "pub": t},                                                          # other topic
             {"t": t, "topic": "crypto", "title": "Bitcoin rises 2%", "pub": t}]
    with gzip.open(d / "2023-11-14.jsonl.gz", "wt") as f:
        for x in items: f.write(json.dumps(x) + "\n")
    h = SH.news_hits(str(d))
    assert len(h) == 2 and sorted(h.w) == [1, 2] and set(h.t) == {t}        # known from the fetch hour, not the earlier publish hour

def test_stable_collector_and_score(tmp_path, monkeypatch):
    import time; monkeypatch.setattr(SH.C, "STATE_DIR", str(tmp_path)); now = int(time.time()) // H * H
    def get(url, params):
        k = params["pair"]; c = 0.990 if k == "USDCUSD" else 0.9998
        return {"error": [], "result": {k: [[now - 2 * H, "1", "1.0", str(c), str(c), "1", "1", 1], [now, "1", "1", "1", "1", "1", "1", 1]], "last": 0}}
    out = SH.collect_stable_px(log=lambda *a: None, get=get)
    px = pd.read_parquet(tmp_path / "collect" / "stable_px.parquet")
    assert out["rows"] == 2 and px.t.max() == now - 2 * H                     # the open candle is never stored
    s = SH.stable_score(px); assert abs(s.loc[now - 2 * H] - 100) < 1e-6       # USDC 1% off -> 100 bp (the worse of the two)

def test_record_writes_the_log_and_changes_nothing_else(tmp_path):
    P = panel(shocks=[(24 * 30, -0.06, -0.03)]); R = SH.compute(P); mem = {"referee": {"x": 1}}
    path = str(tmp_path / "ep.parquet"); out, _ = SH.record(R, mem, now=int(P.t.max()) + H, log=lambda *a: None, path=path)
    assert os.path.exists(path) and out["episodes"] >= 1 and out["status"].startswith("learning") and mem["referee"] == {"x": 1}
    out2, _ = SH.record(R, mem, now=int(P.t.max()) + H, log=lambda *a: None, path=path)
    assert out2["episodes"] == out["episodes"]                                # a second run does not duplicate the record


def test_robust_z_warms_up_after_one_min_n_not_two():
    """Dec 17: a score needs min_n past hours, not min_n for the median and then min_n again for the spread (thin took ~360 h instead of 168)."""
    import numpy as np
    from rm import shocks as SH
    z = SH.robust_z(np.random.default_rng(1).normal(size=SH.MIN_H + 60))
    assert z.notna().sum() >= 10
