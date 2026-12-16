"""Tests for rm/stables.py with mocked HTTP (the sandbox cannot reach the real APIs). Run: python -m pytest rm/test_stables.py -q"""
import os, tempfile, json, numpy as np, pandas as pd
from . import config as C, stables as ST

H = 3600; DAY = 86400; T0 = 1_700_000_000 // DAY * DAY
_REAL_HTTP = ST._http_json          # the other tests replace ST._http_json with fakes

def _setup(tmp):
    C.STATE_DIR = tmp; os.makedirs(f"{tmp}/collect", exist_ok=True); ST._deadline[0] = 1e18
    for k in ("ETHERSCAN_KEY", "TRONSCAN_KEY", "TRONGRID_KEY"): os.environ.pop(k, None)

def _rows(n=300, start=100.0, step=0.5, drop=()):
    return [{"date": str(T0 + i * DAY), "totalCirculatingUSD": {"peggedUSD": start + step * i}} for i in range(n) if i not in drop]

def test_keccak_topics():
    assert "0x" + ST.keccak256(b"Transfer(address,address,uint256)").hex() == "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
    assert ST.TOPIC_ISSUE.startswith("0xcb8241adb0c3fdb3")

def test_series_skips_bad_rows():
    s = ST._series([{"date": "86400", "totalCirculatingUSD": {"peggedUSD": 0}}, {"date": "172800", "totalCirculatingUSD": {"peggedUSD": None}},
                    {"date": "259200", "totalCirculatingUSD": {"peggedUSD": 5.0}}, {"date": "x"}])
    assert list(s.index) == [259200] and s.iloc[0] == 5.0

def test_merge_daily_never_shrinks_and_rejects_jumps():
    t = T0 + np.arange(10) * DAY; old = pd.DataFrame({"t": t, "usdt_all": np.linspace(100, 109, 10)})
    fresh = pd.DataFrame({"t": t[5:].tolist() + [T0 + 10 * DAY, T0 + 11 * DAY], "usdt_all": [np.nan, 106, 107, 108, 109, 110, 900.0]})   # NaN, then a 8x jump on the newest day
    m = ST.merge_daily(old, fresh)
    assert len(m) == 11 and m.t.is_monotonic_increasing
    assert m.usdt_all.iloc[5] == 105.0 or m.usdt_all.iloc[5] == 105          # NaN did not overwrite
    assert m.usdt_all.iloc[-1] == 110 and not (m.usdt_all > 500).any()
    m2 = ST.merge_daily(old, pd.DataFrame({"t": [t[0]], "usdt_all": [np.nan]}))      # an empty answer leaves history intact
    assert len(m2) == 10 and m2.usdt_all.notna().all()

def test_update_daily_writes_validates_and_fills_gap():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); calls = []
        def fake(url, params=None, headers=None, timeout=15, tries=3):
            calls.append(url)
            if url.endswith("/stablecoins"): return {"peggedAssets": [{"id": 1, "symbol": "USDT", "name": "Tether"}, {"id": 2, "symbol": "USDC", "name": "USD Coin"}]}
            return _rows(drop=(50, 51))                                  # the source has a hole at first
        ST._http_json = fake
        r = ST.update_daily(log=lambda *a: None)
        assert r["series"] == 12 and r["gapDays"] == 2
        d = pd.read_parquet(f"{tmp}/collect/stables_daily.parquet"); assert len(d) == 298 and (d.drop(columns="t") > 0).all().all()
        ST._http_json = lambda *a, **k: _rows(300); m = ST._meta(); m["daily_at"] = 0; ST._save_meta(m)       # the hole is filled on the next download
        r = ST.update_daily(log=lambda *a: None); assert r["gapDays"] == 0 and len(pd.read_parquet(f"{tmp}/collect/stables_daily.parquet")) == 300
        n = len(calls); assert ST.update_daily(log=lambda *a: None) == {"fresh": True} and len(calls) == n    # throttled
        ST._http_json = lambda *a, **k: [{"date": "x"}]; m = ST._meta(); m["daily_at"] = 0; ST._save_meta(m)   # a garbage answer cannot damage or be stored
        assert "error" in ST.update_daily(log=lambda *a: None) and len(pd.read_parquet(f"{tmp}/collect/stables_daily.parquet")) == 300

NOW = T0 + 40 * DAY + 5 * H + 600
def _fake_mints(url, params=None, headers=None, timeout=15, tries=3):
    p = params or {}
    if "etherscan" in url:
        if p.get("action") == "getblocknobytime": return {"status": "1", "result": "1000"}
        if p.get("action") == "tokentx":
            if p["contractaddress"] == ST.USDC_ETH:
                return {"result": [{"timeStamp": str(NOW - 2 * H), "from": ST.ZERO, "to": "0xabc", "value": str(5_000_000 * 10**6)},
                                   {"timeStamp": str(NOW - 2 * H + 60), "from": "0xabc", "to": ST.ZERO, "value": str(1_000_000 * 10**6)}]}
            return {"result": "No transactions found"}
        if p.get("action") == "getLogs":
            if p["topic0"] == ST.TOPIC_ISSUE: return {"result": [{"timeStamp": hex(NOW - 3 * H), "data": hex(20_000_000 * 10**6)}]}
            return {"result": "No records found"}
    if "trongrid" in url:
        if p["event_name"] == "Issue": return {"success": True, "data": [{"block_timestamp": (NOW - H) * 1000, "result": {"amount": str(10_000_000 * 10**6)}}], "meta": {}}
        return {"success": True, "data": [], "meta": {}}
    raise AssertionError(url)

def test_mints_no_key_skips_eth_and_runs_tron_keyless():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); ST._http_json = _fake_mints; r = ST.update_mints(log=lambda *a: None, now=NOW)
        assert r["eth"] == {"skipped": "no ETHERSCAN_KEY"} and "usdt_tron" in r["tron"]
        t = pd.read_parquet(f"{tmp}/collect/stables_mints.parquet"); assert set(t.chain) == {"tron"} and t.minted_usd.sum() == 10_000_000

def test_mints_with_keys_aggregate_and_are_incremental():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); os.environ["ETHERSCAN_KEY"] = "k"; ST._http_json = _fake_mints
        ST.update_mints(log=lambda *a: None, now=NOW); t = pd.read_parquet(f"{tmp}/collect/stables_mints.parquet")
        c = t[(t.coin == "usdc") & (t.chain == "eth")].iloc[0]; assert c.minted_usd == 5e6 and c.burned_usd == 1e6 and c.net_usd == 4e6 and c.n_mint == 1 and c.n_burn == 1
        u = t[(t.coin == "usdt") & (t.chain == "eth")].iloc[0]; assert u.minted_usd == 20e6 and u.t == (NOW - 3 * H) // H * H
        m = ST._meta(); assert m["streams"]["usdc_eth"]["covered"] == NOW // H * H and m["streams"]["usdc_eth"]["since"] == (NOW - ST.BACKFILL) // H * H
        ST.update_mints(log=lambda *a: None, now=NOW + H)                       # re-run: same events must not be counted twice
        t2 = pd.read_parquet(f"{tmp}/collect/stables_mints.parquet"); assert len(t2) == len(t) and t2.minted_usd.sum() == t.minted_usd.sum()
        os.environ.pop("ETHERSCAN_KEY")

def test_mints_error_does_not_raise_or_damage():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); os.environ["ETHERSCAN_KEY"] = "k"; ST._http_json = _fake_mints; ST.update_mints(log=lambda *a: None, now=NOW)
        def boom(*a, **k): raise RuntimeError("down")
        ST._http_json = boom; r = ST.update_mints(log=lambda *a: None, now=NOW + 3 * H)
        assert "error" in r["eth"] and len(pd.read_parquet(f"{tmp}/collect/stables_mints.parquet")) >= 3; os.environ.pop("ETHERSCAN_KEY")

def test_build_columns_lagged_and_unknown_outside_coverage():
    n = 200; t = T0 + np.arange(n) * DAY; rng = np.random.default_rng(1)
    d = pd.DataFrame({"t": t}); 
    for k in ST.DAILY_COLS: d[k] = 100 * np.cumprod(1 + rng.normal(0.001, 0.01, n))
    d.loc[d.t == t[150], "usdt_all"] = 1e6                                      # a spike on day 150 must not show before day 151 starts
    h0 = t[-1] + DAY; ts = np.arange(t[100], h0 + 8 * DAY, H)
    mt = pd.DataFrame({"t": [h0 - 30 * H, h0 - 5 * H], "coin": ["usdc", "usdt"], "chain": ["eth", "eth"], "minted_usd": [9e6, 7e6], "burned_usd": [0.0, 0.0], "net_usd": [9e6, 7e6], "n_mint": [1, 1], "n_burn": [0, 0]})
    mt = pd.concat([mt, pd.DataFrame({"t": np.arange(h0 - 24 * 40 * H, h0 - 40 * H, 7 * H), "coin": "usdc", "chain": "eth", "minted_usd": 1e6, "burned_usd": 0.0, "net_usd": 1e6, "n_mint": 1, "n_burn": 0})])
    meta = {"streams": {"usdt_eth": {"since": int(h0 - 24 * 40 * H), "covered": int(h0)}, "usdc_eth": {"since": int(h0 - 24 * 40 * H), "covered": int(h0)}}}
    out = ST.build(d, mt, meta, ts)
    for c in ("w_f_usdt1", "w_f_usdt7", "w_f_usdt30", "w_f_usdc7", "w_f_usdc30", "w_f_sheth7", "w_f_shtron7", "w_f_shsol7", "w_f_emint1", "w_f_emint6", "w_f_emint24"): assert c in out and len(out[c]) == len(ts), c
    i149 = np.searchsorted(ts, t[150] + DAY - H); i150 = np.searchsorted(ts, t[150] + DAY)
    assert abs(out["w_f_usdt1"][i149]) < 6 and out["w_f_usdt1"][i150] > 6                  # day-150 spike appears exactly one day later
    assert np.isnan(out["w_f_usdt1"][-1])                                          # supply stale for > 5 days -> missing, not frozen
    assert np.isnan(out["w_f_emint1"][np.searchsorted(ts, h0 + 2 * H)])                # beyond the covered range: unknown, not zero
    i5, i4 = np.searchsorted(ts, h0 - 5 * H), np.searchsorted(ts, h0 - 4 * H)
    assert out["w_f_emint1"][i5] < 1 and out["w_f_emint1"][i4] > 3                     # the 7e6 mint of bucket h0-5h shows only from h0-4h (when that hour has ended)
    assert "w_f_tmint6" not in out                                                  # no Tron stream known -> no column, never zeros

def test_witness_group_and_panel_wiring():
    from . import witnesses as W
    cols = W.WITNESSES["flows"]["cols"]; assert "w_f_stab7" in cols and "w_f_emint24" in cols and "w_f_usdt7" in cols and all(c.startswith("w_") for c in cols)
    P = pd.DataFrame({"t": np.repeat(np.arange(T0, T0 + 5 * H, H), 2), "coin": ["A", "B"] * 5}); got = {}
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); ST.features(P, np.sort(P.t.unique()), lambda k, v: got.__setitem__(k, v))      # no files -> nothing, no crash
    assert got == {}

def test_update_never_raises():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp)
        def boom(*a, **k): raise RuntimeError("down")
        ST._http_json = boom; r = ST.update(log=lambda *a: None); assert "error" in r["daily"] and "secs" in r["mints"]


# ── Dec 13: Tron rate limit (HTTP 429) ───────────────────────────────────────────────────────────────────────────────
import requests

def _err429():
    r = requests.Response(); r.status_code = 429; e = requests.HTTPError("429 Client Error: Too Many Requests for url: https://api.trongrid.io/v1/contracts/x/events"); e.response = r; return e

def _tron_fake(calls, fail_from=None, pages=None):
    """Issue has two pages (fingerprint 'p2' then none); request number `fail_from` (1-based) and every later one answers 429"""
    def f(url, params=None, headers=None, timeout=15, tries=3):
        calls.append((params, headers))
        if fail_from is not None and len(calls) >= fail_from: raise _err429()
        if params["event_name"] == "Issue":
            if not params.get("fingerprint"): return {"success": True, "data": [{"block_timestamp": (NOW - 5 * H) * 1000, "result": {"amount": str(1_000_000 * 10**6)}}], "meta": {"fingerprint": "p2"}}
            return {"success": True, "data": [{"block_timestamp": (NOW - H) * 1000, "result": {"amount": str(2_000_000 * 10**6)}}], "meta": {}}
        return {"success": True, "data": [], "meta": {}}
    return f

def test_tron_429_first_request_never_raises_and_says_so(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None)
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); calls = []; ST._http_json = _tron_fake(calls, fail_from=1)
        r = ST.update_mints(log=lambda *a: None, now=NOW)
        assert "error" not in r["tron"] and r["tron"]["rateLimited"] is True
        assert r["tron"]["note"] == "Tron rate-limited, resumes next run; a Tronscan key (TRONSCAN_KEY secret) or a free TronGrid key (TRONGRID_KEY secret) removes the limit"
        m = ST._meta(); assert m["streams"]["usdt_tron"]["covered"] <= (NOW - ST.BACKFILL) // H * H          # no progress, no false coverage

def test_tron_429_midway_keeps_events_and_resumes_from_saved_cursor(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None)
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); calls = []; ST._http_json = _tron_fake(calls, fail_from=2)       # page 1 of Issue works, page 2 is limited, Redeem is limited
        r = ST.update_mints(log=lambda *a: None, now=NOW); assert r["tron"]["rateLimited"] is True
        t = pd.read_parquet(f"{tmp}/collect/stables_mints.parquet"); assert t.minted_usd.sum() == 1_000_000            # the page that did arrive is kept
        cov1 = ST._meta()["streams"]["usdt_tron"]["covered"]
        assert cov1 < (NOW - 5 * H) // H * H + 1 and cov1 >= (NOW - ST.BACKFILL) // H * H                           # complete only before the last event we hold, never ahead of it
        calls2 = []; ST._http_json = _tron_fake(calls2); r2 = ST.update_mints(log=lambda *a: None, now=NOW + H)       # next run: not limited
        assert "rateLimited" not in r2["tron"] and calls2[0][0]["min_block_timestamp"] == cov1 * 1000                  # resumed from the saved cursor
        t2 = pd.read_parquet(f"{tmp}/collect/stables_mints.parquet"); assert t2.minted_usd.sum() == 3_000_000           # nothing lost, nothing counted twice
        assert ST._meta()["streams"]["usdt_tron"]["covered"] == (NOW + H) // H * H

def test_tron_key_header_sent_never_logged_and_pacing(monkeypatch):
    sleeps = []; monkeypatch.setattr(ST.time, "sleep", lambda x: sleeps.append(x)); logs = []
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); os.environ["TRONGRID_KEY"] = "SECRET-KEY-123"; calls = []; ST._http_json = _tron_fake(calls)
        ST.update_mints(log=lambda *a: logs.append(" ".join(map(str, a))), now=NOW); os.environ.pop("TRONGRID_KEY")
        assert calls and all((h or {}).get("TRON-PRO-API-KEY") == "SECRET-KEY-123" for _, h in calls)
        assert not any("SECRET-KEY-123" in l for l in logs)
        calls = []; ST._http_json = _tron_fake(calls); sleeps.clear(); ST.update_mints(log=lambda *a: None, now=NOW + 3 * H)    # keyless: no header, a real pause between pages
        assert all(h is None for _, h in calls) and max(sleeps or [0]) >= ST.TRON_PAUSE_KEYLESS

def test_tron_429_is_not_retried_in_http_json(monkeypatch):
    n = []
    class Resp:
        status_code = 429
        def raise_for_status(self): raise _err429()
    monkeypatch.setattr(ST.S, "get", lambda *a, **k: (n.append(1), Resp())[1]); ST._deadline[0] = 1e18
    try: _REAL_HTTP("https://api.trongrid.io/v1/x", {}); assert False
    except requests.HTTPError: pass
    assert len(n) == 1                                 # one request, no hammering

def test_is_429_reads_the_status_code_not_the_text():
    assert ST._is_429(_err429()) and not ST._is_429(RuntimeError("block 429 failed")) and not ST._is_429(requests.HTTPError("500 at 429"))

def _tron_then(calls, exc):
    ok = _tron_fake([])
    def f(url, params=None, headers=None, timeout=15, tries=3):
        calls.append(1)
        if len(calls) >= 2: raise exc
        return ok(url, params, headers, timeout, tries)
    return f

def test_tron_error_stop_and_requests_timeout_get_their_own_notes(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None)
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); ST._http_json = _tron_then([], RuntimeError("boom 429 in the text"))      # page 1 arrives, then a plain error
        r = ST.update_mints(log=lambda *a: None, now=NOW)
        assert r["tron"]["note"] == "Tron stopped on an error, resumes next run" and "used up" not in r["tron"]["note"]
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); ST._http_json = _tron_then([], requests.exceptions.ReadTimeout("slow"))    # a requests timeout is a time stop, not an error
        r = ST.update_mints(log=lambda *a: None, now=NOW); assert "time was used up" in r["tron"]["note"]


# ── Dec 16: Etherscan pacing / retry, Tronscan path, key never shown ─────────────────────────────────────────────────
class _Clock:
    def __init__(self): self.t = 1000.0; self.sleeps = []
    def mono(self): return self.t
    def sleep(self, x): self.sleeps.append(x); self.t += x

def _clock(monkeypatch):
    c = _Clock(); monkeypatch.setattr(ST.time, "monotonic", c.mono); monkeypatch.setattr(ST.time, "sleep", c.sleep); ST._eth_last[0] = 0.0; return c

def test_etherscan_calls_are_paced_to_two_per_second(monkeypatch):
    c = _clock(monkeypatch); at = []; ST._deadline[0] = 1e18
    def fake(url, params=None, headers=None, timeout=15, tries=3): at.append(c.t); return {"status": "0", "message": "No transactions found", "result": "No transactions found"}
    ST._http_json = fake
    for _ in range(8): assert ST._eth({"module": "account"}, "K") == []
    assert len(at) == 8 and all(b - a >= 0.5 - 1e-9 for a, b in zip(at, at[1:]))
    assert all(sum(1 for x in at if s <= x < s + 1.0) <= 2 for s in at)           # never more than 2 calls inside any one second

def test_etherscan_rate_limit_waits_1_2s_and_retries_once(monkeypatch):
    c = _clock(monkeypatch); ST._deadline[0] = 1e18; n = []
    def fake(url, params=None, headers=None, timeout=15, tries=3):
        n.append(c.t)
        if len(n) == 1: return {"status": "0", "message": "NOTOK", "result": "Max calls per sec rate limit reached (3/sec)"}
        return {"status": "1", "message": "OK", "result": [{"a": 1}]}
    ST._http_json = fake
    assert ST._eth({"module": "account"}, "K") == [{"a": 1}] and len(n) == 2 and 1.2 in c.sleeps and n[1] - n[0] >= 1.2
    n.clear(); ST._http_json = lambda *a, **k: (n.append(1), {"status": "0", "message": "NOTOK", "result": "Max calls per sec rate limit reached"})[1]
    try: ST._eth({"module": "account"}, "K"); assert False
    except RuntimeError as e: assert "rate limit" in str(e)
    assert len(n) == 2                                                           # two tries at most, then it gives up for this run

def test_etherscan_block_lookup_also_retries(monkeypatch):
    _clock(monkeypatch); ST._deadline[0] = 1e18; n = []
    def fake(url, params=None, headers=None, timeout=15, tries=3):
        n.append(params["action"])
        if len(n) == 1: return {"status": "0", "message": "NOTOK", "result": "Max calls per sec rate limit reached (3/sec)"}
        return {"status": "1", "message": "OK", "result": "12345"}
    ST._http_json = fake; assert ST._etherscan({"module": "block", "action": "getblocknobytime"}, "K")["result"] == "12345" and len(n) == 2

# Tronscan: the same two real mints / burns as TronGrid would give (amounts in 6 decimals)
def _scan_row(ts, f, t, usd, **kw): return {"block_ts": ts * 1000, "from_address": f, "to_address": t, "quant": str(int(usd * 10**6)), "contract_address": ST.USDT_TRON, "confirmed": True, "contractRet": "SUCCESS", "event_type": "Transfer", **kw}

def _fake_both(calls, scan_answer):
    def f(url, params=None, headers=None, timeout=15, tries=3):
        calls.append((url, params, headers))
        if "tronscanapi.com" in url: return scan_answer(params)
        if params["event_name"] == "Issue": return {"success": True, "data": [{"block_timestamp": (NOW - 5 * H) * 1000, "result": {"amount": str(1_000_000 * 10**6)}}], "meta": {}}
        return {"success": True, "data": [{"block_timestamp": (NOW - 2 * H) * 1000, "result": {"amount": str(250_000 * 10**6)}}], "meta": {}}
    return f

def _run_mints(tmp, calls, scan_answer, logs, env):
    _setup(tmp)
    for k, v in env.items(): os.environ[k] = v
    ST._http_json = _fake_both(calls, scan_answer)
    try: ST.update_mints(log=lambda *a: logs.append(" ".join(map(str, a))), now=NOW)
    finally:
        for k in env: os.environ.pop(k, None)
    return pd.read_parquet(f"{tmp}/collect/stables_mints.parquet")

def test_tronscan_rows_identical_to_trongrid_rows(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None); Z, M = ST.TRON_ZERO, ST.TRON_TREASURY
    ok = lambda p: {"total": 2, "token_transfers": [_scan_row(NOW - 5 * H, Z, M, 1_000_000), _scan_row(NOW - 2 * H, M, Z, 250_000)]}
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        sc = []; scan = _run_mints(a, sc, ok, [], {"TRONSCAN_KEY": "SCANKEY-999"})
        gc = []; grid = _run_mints(b, gc, ok, [], {})
        assert any("tronscanapi.com" in u for u, _, _ in sc) and all(h == {"TRON-PRO-API-KEY": "SCANKEY-999"} for u, _, h in sc if "tronscanapi" in u)
        assert not any("trongrid" in u for u, _, _ in sc)                         # no TronGrid call when the Tronscan path worked
        assert list(scan.columns) == list(grid.columns) and scan.dtypes.equals(grid.dtypes)
        pd.testing.assert_frame_equal(scan[scan.chain == "tron"].reset_index(drop=True), grid[grid.chain == "tron"].reset_index(drop=True))

def test_trongrid_key_wins_over_tronscan_key(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None); calls = []
    with tempfile.TemporaryDirectory() as a:
        _run_mints(a, calls, lambda p: {"token_transfers": []}, [], {"TRONGRID_KEY": "GRIDKEY-1", "TRONSCAN_KEY": "SCANKEY-2"})
    assert calls and all("trongrid.io" in u for u, _, _ in calls)

def test_tronscan_unexpected_shape_falls_back_to_trongrid_without_key_in_log(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None)
    for bad in ({"message": "SERVER_ERROR SCANKEY-999"}, {"token_transfers": [{"foo": 1}]}, {"token_transfers": "x"},
                {"token_transfers": [_scan_row(NOW - H, ST.TRON_ZERO, ST.TRON_TREASURY, 5, contract_address="TOther")]},
                {"token_transfers": [_scan_row(NOW - 40 * DAY, ST.TRON_ZERO, ST.TRON_TREASURY, 5)]}):      # last: the time filter was ignored
        with tempfile.TemporaryDirectory() as a:
            calls = []; logs = []; t = _run_mints(a, calls, lambda p, bad=bad: bad, logs, {"TRONSCAN_KEY": "SCANKEY-999"})
            grid = [(u, h) for u, _, h in calls if "trongrid.io" in u]
            assert grid and all(h is None for _, h in grid)                            # fell back to TronGrid keyless (the key is not sent there)
            assert any("falling back" in l for l in logs) and not any("SCANKEY-999" in l for l in logs)
            assert t[t.chain == "tron"].minted_usd.sum() == 1_000_000                  # the data still arrived, from the fallback

def test_tronscan_ignores_other_zero_address_transfers_unconfirmed_and_failed(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None); Z, M = ST.TRON_ZERO, ST.TRON_TREASURY; logs = []
    rows = [_scan_row(NOW - 6 * H, Z, M, 100), _scan_row(NOW - 5 * H, "TSomeUser", Z, 7), _scan_row(NOW - 4 * H, Z, M, 50, contractRet="REVERT"),
            _scan_row(NOW - H // 2, Z, M, 9, confirmed=False)]
    with tempfile.TemporaryDirectory() as a:
        t = _run_mints(a, [], lambda p: {"token_transfers": rows}, logs, {"TRONSCAN_KEY": "SCANKEY-999"})
        tr = t[t.chain == "tron"]; assert tr.minted_usd.sum() == 100 and tr.burned_usd.sum() == 0
        assert ST._meta()["streams"]["usdt_tron"]["covered"] <= (NOW - H // 2) // H * H      # an unconfirmed transfer is not declared covered
    assert any("ignored" in l for l in logs)

def test_tronscan_429_keeps_events_and_reports_keyed_limit(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None); Z, M = ST.TRON_ZERO, ST.TRON_TREASURY; n = []
    def ans(p):
        n.append(1)
        if len(n) == 1: return {"token_transfers": [_scan_row(NOW - 5 * H, Z, M, 10)] * ST.SCAN_LIMIT}
        raise _err429()
    with tempfile.TemporaryDirectory() as a:
        _setup(a); os.environ["TRONSCAN_KEY"] = "SCANKEY-999"; ST._http_json = _fake_both([], ans)
        try: r = ST.update_mints(log=lambda *x: None, now=NOW)
        finally: os.environ.pop("TRONSCAN_KEY")
        assert r["tron"]["rateLimited"] is True and "error" not in r["tron"] and r["tron"]["note"] == ST.TRON_NOTE_KEYED

def test_keys_never_in_logs_or_exception_text(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None); logs = []
    def boom(url, params=None, headers=None, timeout=15, tries=3):
        raise requests.HTTPError(f"500 Server Error for url: {url}?chainid=1&apikey={(params or {}).get('apikey')}&x=1")
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp); os.environ["ETHERSCAN_KEY"] = "ETHKEY-ABCDEF"; os.environ["TRONSCAN_KEY"] = "SCANKEY-999"; ST._http_json = boom; ST._deadline[0] = 1e18
        try: r = ST.update_mints(log=lambda *a: logs.append(" ".join(map(str, a))), now=NOW)
        finally: os.environ.pop("ETHERSCAN_KEY"); os.environ.pop("TRONSCAN_KEY")
    blob = json.dumps(r) + " ".join(logs); assert "ETHKEY-ABCDEF" not in blob and "SCANKEY-999" not in blob
    # the real _http_json scrubs the URL that requests puts into its own error text
    class Resp:
        status_code = 500
        def raise_for_status(self): raise requests.HTTPError("500 for url: https://api.etherscan.io/v2/api?apikey=ETHKEY-ABCDEF&a=1")
    monkeypatch.setattr(ST.S, "get", lambda *a, **k: Resp()); ST._deadline[0] = 1e18
    try: _REAL_HTTP("https://api.etherscan.io/v2/api", {"apikey": "ETHKEY-ABCDEF"}, tries=1); assert False
    except requests.HTTPError as e: assert "ETHKEY-ABCDEF" not in str(e)

def test_tronscan_newest_first_order_is_handled(monkeypatch):
    monkeypatch.setattr(ST.time, "sleep", lambda *a: None); Z, M = ST.TRON_ZERO, ST.TRON_TREASURY
    rows = [_scan_row(NOW - 2 * H, M, Z, 250_000), _scan_row(NOW - 5 * H, Z, M, 1_000_000)]          # newest first, like the real API
    with tempfile.TemporaryDirectory() as a:
        t = _run_mints(a, [], lambda p: {"token_transfers": rows}, [], {"TRONSCAN_KEY": "SCANKEY-999"}); tr = t[t.chain == "tron"]
        assert tr.minted_usd.sum() == 1_000_000 and tr.burned_usd.sum() == 250_000
        assert ST._meta()["streams"]["usdt_tron"]["covered"] == NOW // H * H
    n = []
    def cut(p):
        n.append(1)
        if len(n) == 1: return {"token_transfers": [_scan_row(NOW - H, Z, M, 5)] * ST.SCAN_LIMIT}
        raise _err429()
    # newest-first and cut short: events kept but coverage does not advance
    def desc_cut(p):
        n.append(1)
        if len(n) == 1: return {"token_transfers": [_scan_row(NOW - H, Z, M, 5), _scan_row(NOW - 2 * H, Z, M, 5)] + [_scan_row(NOW - 3 * H, Z, M, 5)] * (ST.SCAN_LIMIT - 2)}
        raise _err429()
    with tempfile.TemporaryDirectory() as a:
        n.clear(); _run_mints(a, [], desc_cut, [], {"TRONSCAN_KEY": "SCANKEY-999"})
        assert ST._meta()["streams"]["usdt_tron"]["covered"] <= (NOW - ST.BACKFILL) // H * H
    # newest-first and more transfers than pages -> surprise -> TronGrid fallback
    big = lambda p: {"token_transfers": [_scan_row(NOW - H, Z, M, 5), _scan_row(NOW - 2 * H, Z, M, 5)] + [_scan_row(NOW - 3 * H, Z, M, 5)] * (ST.SCAN_LIMIT - 2)}
    with tempfile.TemporaryDirectory() as a:
        calls = []; logs = []; _run_mints(a, calls, big, logs, {"TRONSCAN_KEY": "SCANKEY-999"})
        assert any("trongrid.io" in u for u, _, _ in calls) and any("falling back" in l for l in logs)
