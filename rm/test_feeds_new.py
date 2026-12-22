"""New recorders (rm/feeds_new.py), all HTTP mocked: per-8h conversion, dispersion with 2 and 3 venues, Coinbase back-fill and dedupe, failures never raise."""
import calendar, time, pandas as pd, pytest, requests
from rm import feeds_new as F, config as C

H = 3600
T = 1_800_000_000 // H * H
NOW = T + 600

class Resp:
    def __init__(self, j, code=200): self.j, self.status_code = j, code
    def json(self): return self.j
    def raise_for_status(self):
        if self.status_code >= 400: raise requests.HTTPError(str(self.status_code))

def parse(s): return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))

@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path / "state")); (tmp_path / "state" / "collect").mkdir(parents=True)
    monkeypatch.setattr(F.time, "time", lambda: float(NOW))
    calls = []
    def post(url, json=None, **k):
        calls.append(url)
        ctx = lambda fr, oi, px: {"funding": fr, "openInterest": oi, "premium": "0.001", "markPx": px}
        return Resp([{"universe": [{"name": "BTC"}, {"name": "kPEPE"}, {"name": "HLONLY"}, {"name": "OLD", "isDelisted": True}]},
                     [ctx("0.00001", "2", "100"), ctx("0.00002", "1000", "0.5"), ctx("0.0001", "1", "1"), ctx("0", "0", "1")]])
    def get(url, params=None, **k):
        calls.append(url)
        if "okx" in url:
            return Resp({"data": [{"instId": f"{c}-USDT-SWAP", "fundingTime": str(T * 1000), "nextFundingTime": str((T + h * H) * 1000)} for c, h in (("BTC", 8), ("TIA", 4), ("PEPE", 8))]})
        if "coinbase" in url:
            a, b = parse(params["start"]), parse(params["end"]); assert (b - a) // 300 + 1 <= 300
            return Resp([[t, 0, 0, 0, 101.0, 7.0] for t in range(b, a - 1, -300)])
        a, b = params["startTime"] // 1000, params["endTime"] // 1000
        return Resp([[t * 1000, "0", "0", "0", "100.0"] for t in range(a, b + 1, 300)])
    monkeypatch.setattr(F.requests, "get", get); monkeypatch.setattr(F.requests, "post", post)
    return calls

def inputs():
    pd.DataFrame([("BTC", T - H, 0.5e-4), ("BTC", T, 1e-4), ("TIA", T, 1e-4), ("1000PEPE", T, 3e-4), ("ETH", T - 3 * H, 1e-4)],
                 columns=["coin", "t", "fr"]).assign(prem=0.0, next=float("nan")).to_parquet(F.KEEP("rec_funding.parquet"), index=False)
    pd.DataFrame([(T, "BTC", 2e-4), (T, "TIA", 2e-4), (T, "PEPE", 1e-4), (T, "ETH", 1e-4)], columns=["t", "coin", "fr"]).assign(oi_usd=1.0, oi_ccy=1.0).to_parquet(F.KEEP("ex_okx.parquet"), index=False)

def test_conversion_and_dispersion():
    inputs(); info = F.funding(NOW, NOW + 20)
    hl = pd.read_parquet(F.KEEP("hl_ctx.parquet")).set_index("coin")
    assert set(hl.index) == {"BTC", "1000PEPE", "HLONLY"} and (hl.t == T).all()
    assert hl.fr_hl["BTC"] == pytest.approx(8e-5) and hl.oi_usd["BTC"] == 200 and hl.oi_usd["1000PEPE"] == 500
    d = pd.read_parquet(F.KEEP("fund_disp.parquet")).set_index("coin")
    assert set(d.index) == {"BTC", "TIA", "1000PEPE"}                     # HLONLY has one venue; ETH's Binance row is older than 2 hours
    b = d.loc["BTC"]                                                       # three venues
    assert (b.fr_bn, b.fr_okx, b.fr_hl) == pytest.approx((1e-4, 2e-4, 8e-5))
    assert b.disp == pytest.approx(1.2e-4) and b.lead == pytest.approx(8e-5 - 1.5e-4)
    x = d.loc["TIA"]                                                       # two venues, both 4-hourly -> x2
    assert (x.fr_bn, x.fr_okx) == pytest.approx((2e-4, 4e-4)) and pd.isna(x.fr_hl) and x.disp == pytest.approx(2e-4) and pd.isna(x.lead)
    assert d.fr_okx["1000PEPE"] == pytest.approx(1e-4)                    # OKX "PEPE" = repo "1000PEPE"
    assert info["disp_coins"] == 3 and info["three_venues"] == 2

def test_okx_down_keeps_last_interval_and_dedupes(monkeypatch):
    inputs(); F.funding(NOW, NOW + 20); get = F.requests.get
    def down(url, **k):
        if "okx" in url: raise requests.ConnectionError("blocked")
        return get(url, **k)
    monkeypatch.setattr(F.requests, "get", down); info = F.funding(NOW, NOW + 20)
    d = pd.read_parquet(F.KEEP("fund_disp.parquet"))
    assert "okx_interval_error" in info and not d.duplicated(["coin", "t"]).any() and d.set_index("coin").fr_okx["TIA"] == pytest.approx(4e-4)
    assert not pd.read_parquet(F.KEEP("hl_ctx.parquet")).duplicated(["coin", "t"]).any()

def test_binance_interval_from_next_column():
    d = pd.DataFrame({"coin": ["NEW4"] * 3 + ["BTC"] * 3, "t": [T, T + 4 * H, T + 8 * H] * 2,
                      "next": [T, T + 4 * H, T + 8 * H, T, T + 8 * H, T + 16 * H]})
    iv = F.bn_intervals(d)
    assert iv["NEW4"] == 4 and "BTC" not in iv and iv["TIA"] == 4

def test_backfill_window_then_incremental_and_dedupe(monkeypatch):
    info = F.coinbase(NOW, NOW + 20); d = pd.read_parquet(F.KEEP("cb_prem5.parquet")); end = NOW // 300 * 300 - 300
    assert len(d) == 3 * 2016 and info["new_rows"] == len(d)
    assert d.t.min() == end - 7 * 86400 + 300 and d.t.max() == end       # 7 days, no unfinished bar
    assert d.prem.iloc[0] == pytest.approx(0.01) and d.cb_vol.iloc[0] == 7 and not d.duplicated(["t", "coin"]).any()
    info = F.coinbase(NOW + 600, NOW + 20); d2 = pd.read_parquet(F.KEEP("cb_prem5.parquet"))
    assert info["new_rows"] == 3 * 3                                       # last stored bar again + 2 new
    assert len(d2) == len(d) + 6 and not d2.duplicated(["t", "coin"]).any()

def test_record_ok():
    inputs(); lines = []; out = F.record(log=lines.append)
    assert "error" not in out["funding"] and "error" not in out["coinbase"] and len(lines) == 1

def test_failures_return_error_dicts(monkeypatch):
    def boom(*a, **k): raise requests.ConnectionError("no network")
    monkeypatch.setattr(F.requests, "get", boom); monkeypatch.setattr(F.requests, "post", boom)
    out = F.record(log=lambda *a: None)
    assert "no network" in out["funding"]["error"] and "no network" in out["coinbase"]["error"]

def test_one_feed_crashing_does_not_stop_the_other(monkeypatch):
    def bad(*a): raise RuntimeError("bug")
    monkeypatch.setattr(F, "funding", bad)
    out = F.record(log=lambda *a: None)
    assert out["funding"]["error"].startswith("RuntimeError") and out["coinbase"]["new_rows"] > 0


# ── Dec 23: exchanges' open interest / basis, and the dollar + ETFs ──
def test_venues_join_names_and_survive_one_down(tmp_path, monkeypatch):
    import pandas as pd, pytest
    from rm import feeds_new as F, config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); monkeypatch.setenv("RM_IMPULSE_STATE", str(tmp_path / "lane"))
    def get(url, dl, **k):
        if "bitget" in url: return {"data": [{"symbol": "PEPEUSDT", "holdingAmount": "10", "markPrice": "2", "indexPrice": "2.02"}, {"symbol": "BTCUSDT", "holdingAmount": "1", "markPrice": "100", "indexPrice": "100"}]}
        if "gateio" in url: return [{"name": "PEPE_USDT", "position_size": 100, "quanto_multiplier": "0.1", "mark_price": "2", "index_price": "2"}, {"name": "BTC_USDT", "position_size": 1, "quanto_multiplier": "1", "mark_price": "101", "index_price": "100"}]
        raise RuntimeError("down")
    monkeypatch.setattr(F, "_get", get); monkeypatch.setattr(F, "_hl", lambda dl: (_ for _ in ()).throw(RuntimeError("down")))
    now = 1_800_000_123; d, info = F.venue_snapshot(now, now, ["BTC", "1000PEPE"]); p = d.set_index("coin").loc["1000PEPE"]
    assert len(d) == 2 and p.oi_bitget == 20 and p.oi_gate == 20 and p.bs_bitget == pytest.approx(2 / 2.02 - 1) and pd.isna(p.oi_okx) and "down" in info["okx"] and (d.t == now // 300 * 300).all()
    (tmp_path / "lane").mkdir(); buf = pd.concat([d.assign(t=now // 300 * 300 - 300 * i) for i in range(30)]); buf.to_parquet(tmp_path / "lane/venue_buf.parquet")
    r = F.venues(now, now); assert r["from_lane"] == 60 and "own" not in r and r["rows5"] == 60 and r["rowsH"] == 2 * len({t // 3600 for t in buf.t}); assert F.venues(now, now)["rows5"] == 60
    assert "own" in F.venues(now + 7200, now)                                   # the lane went silent: the hourly run takes its own snapshot


def test_macro_drops_the_unfinished_bar(tmp_path, monkeypatch):
    import pandas as pd
    from rm import feeds_new as F, config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); now = 1_800_000_000 // 300 * 300 + 100
    class R:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"chart": {"result": [{"timestamp": [now - 100 - 600, now - 100 - 300, now - 100], "indicators": {"quote": [{"close": [1.0, None, 3.0], "volume": [5, 6, None]}]}}]}}
    monkeypatch.setattr(F.requests, "get", lambda *a, **k: R()); monkeypatch.setattr(F, "_timeout", lambda *a: 1); r = F.macro(now, now + 9)
    assert r["rows"] == 4 and set(pd.read_parquet(tmp_path / "collect/macro5.parquet").coin) == set(F.MACRO)
