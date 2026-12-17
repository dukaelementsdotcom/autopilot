"""Trade snapshots (rm/tradesnap.py): record only. Entry snapshot with every panel column, no duplicates, price path signs for long and short, exit record, failures never raise."""
import json, os, time, numpy as np, pandas as pd, pytest
from rm import tradesnap as TS, archive, config as C

H = 3600; T = 1_800_000_000 // H * H            # signal hour
TE = T + H                                       # entry moment (hour close)
NOW = TE + 5 * 60

class FJ:
    def __init__(self, t=T):
        rows = []
        for c, r4 in (("BTC", 0.01), ("ETH", -0.01), ("SOL", 0.02), ("ADA", 0.03)):
            rows.append({"coin": c, "t": t, "px": 100.0, "r1": 0.001, "r4": r4, "r24": 0.02, "basis": 0.05, "hlprem": 0.01, "p_r4": 0.9, "w_c_div24": np.nan, "L_x": 5.0, "S_x": 1.0, "oi4": 0.01})
        self.P = pd.DataFrame(rows); self.coin = self.P.coin.values; self.t = self.P.t.values; self.O = self.P.px.values

def blitz_pos(coin="SOL", side="SHORT", t=T):
    sd = 1 if side == "LONG" else -1; e = 100.0
    return {"coin": coin, "side": side, "sd": sd, "t": t, "entry": e, "stop": e * (1 - sd * 0.02), "target": e * (1 + sd * 0.01125), "tgtPct": 0.01125, "stopPct": 0.02, "lev": 20, "margin": 150.0,
            "notional": 3000.0, "prob": 0.61, "be": 0.5, "grade": "A", "maxHold": 8, "fill": "live price", "ft": TE + 20, "card": {"for": ["flow", "trend"], "against": ["macro"], "similar": 55, "rules": []},
            "fams": {"flow": 0.6, "trend": 0.58, "macro": 0.4}, "cfg": {}, "entryFeat": {"snap": {"r4": 0.02}, "regime": "down"}}

def real_pos(coin="SOL", side="SHORT", t=T, fill=99.9):
    return {"pid": f"{coin}|{t}", "cid": "vx", "coin": coin, "side": side, "qty": 1.0, "fill": fill, "lev": 20, "margin": 3.0, "stop": 102.0, "target": 98.9, "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(TE + 30)),
            "t0ms": (TE + 29) * 1000, "paperEntry": 100.0}

def mem_with(*, blitz=(), real=(), closed_blitz=(), closed_real=()):
    R = {"regimeNow": "down", "squeeze": {"at": "x", "wave": False, "liqx": 1.2, "share": 0.4, "fed": []}, "btcRule": {"BTC": {"on": False}},
         "model": {"short": {"weights": {"flow": 1.0, "trend": 0.5, "macro": 0.8}, "base": 0.5}, "long": {"weights": {}, "base": 0.5}},
         "chal": {"blitz": {"acct": {"open": list(blitz), "closed": list(closed_blitz)}}}, "real": {"pos": {p["coin"] + "USDT": p for p in real}, "closed": list(closed_real)},
         "ledger": [{"t": T, "coin": "SOL", "side": "short", "prob": 0.61, "be": 0.5, "grade": "A", "nfor": 2, "nag": 1, "fams": {"flow": 0.6}, "base": 0.5, "cp": {"champion": {"p": 0.6, "g": "A"}, "wit-x": {"p": 0.55, "g": "B"}}}]}
    return {"referee": R}

@pytest.fixture(autouse=True)
def dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path / "state")); os.makedirs(tmp_path / "state" / "collect")
    d = tmp_path / "state" / "collect"
    pd.DataFrame([("SOL", TE - 600, 1000.0, 5000.0), ("ETH", TE - 900, 10.0, 20.0)], columns=["coin", "t", "liqL", "liqS"]).to_parquet(d / "rec5m_liq.parquet", index=False)
    pd.DataFrame([("SOL", TE - 300, -0.2), ("SOL", TE - 600, 0.1)], columns=["coin", "t", "imb"]).to_parquet(d / "rec5m_book.parquet", index=False)
    pd.DataFrame([("SOL", TE - H, 0.0001, 3.0), ("BTC", TE - H, 0.0002, 1.0)], columns=["coin", "t", "fr", "prem"]).to_parquet(d / "rec_funding.parquet", index=False)
    pd.DataFrame([{"t": TE + 5 * H, "kind": "cpi", "name": "CPI", "coin": None}, {"t": TE - 3 * H, "kind": "fomc", "name": "Fed", "coin": None}]).to_parquet(d / "events.parquet", index=False)
    monkeypatch.setattr(TS, "fetch_1m", lambda coin, a, b: None)
    yield

def minute_bars(start, n, f):
    """f(i) -> close price of minute i; high/low +-0.01 around it"""
    return [(start + i * 60, f(i), f(i) + 0.01, f(i) - 0.01, f(i)) for i in range(n)]

def test_new_entry_one_snapshot_with_all_panel_columns_and_no_duplicates():
    mem = mem_with(blitz=[blitz_pos()], real=[real_pos()]); J = FJ()
    st = TS.run(mem, J, now=NOW); assert st["new"] == 2 and not st["errors"], st
    rows = archive.read("tradesnap"); assert {(r["account"], r["id"]) for r in rows} == {("blitz", f"SOL|{T}"), ("real", f"SOL|{T}")}
    b = next(r for r in rows if r["account"] == "blitz")
    cols = {c for c in J.P.columns if c not in ("coin", "t") and not c.startswith(("L_", "S_"))}
    assert set(b["panel"]) == cols and b["panel"]["w_c_div24"] is None and b["panel"]["p_r4"] == 0.9 and "L_x" not in b["panel"]     # NaN kept as null, outcome labels left out
    assert b["prob"] == 0.61 and b["grade"] == "A" and b["nFor"] == 2 and b["nAgainst"] == 1 and b["regime"] == "down" and b["tEntry"] == TE + 20
    c = b["ctx"]; assert c["squeeze"]["liqx"] == 1.2 and c["liquidations"]["coin3h"]["short"] == 5000.0 and c["book"]["imbLatest"] == -0.2 and c["funding"]["binanceFr"] == 0.0001
    assert c["events"]["marketNext"]["kind"] == "cpi" and c["events"]["marketPrev"]["kind"] == "fomc" and abs(c["events"]["marketNext"]["hours"] - (5 * H - 20 * 0 - (TE + 20 - TE)) / H) < 0.1 + 1
    assert c["btcAndBreadth"]["btc4h"] == pytest.approx(1.005, abs=0.01) and c["btcAndBreadth"]["up4h"] == 0.75 and "hourUTC" in c["clock"]
    a = b["arbiter"]; assert a["fams"]["flow"] == 0.6 and a["topVoter"] == "flow" and a["contestantOdds"]["wit-x"]["p"] == 0.55 and a["bbar"]["raiseOn"] is False
    r = next(r for r in rows if r["account"] == "real"); assert r["fill"] == 99.9 and r["paperEntry"] == 100.0 and r["slipAdversePct"] == pytest.approx(0.1, abs=1e-6)   # short filled lower than decided = worse
    st2 = TS.run(mem, J, now=NOW + 3600); assert st2["new"] == 0 and len(archive.read("tradesnap")) == 2
    mem["referee"]["tradesnapDone"] = []; st3 = TS.run(mem, J, now=NOW + 7200); assert st3["new"] == 0 and len(archive.read("tradesnap")) == 2          # lost list: the archive still prevents duplicates

def test_path_record_signs_long_and_short():
    for side, sign in (("LONG", 1), ("SHORT", -1)):
        archive_dir = C.STATE_DIR + "/archive"
        if os.path.isdir(archive_dir):
            for f in os.listdir(archive_dir): os.remove(f"{archive_dir}/{f}")
        mem = mem_with(blitz=[blitz_pos(side=side)]); J = FJ(); TS.run(mem, J, now=NOW)
        E = (TE + 20) // 60 * 60
        bars = minute_bars(E - 60, 130, lambda i: 100.0 * (1 + sign * 0.0001 * i) if i <= 11 else 100.0 * (1 + sign * 0.0001 * 11 - sign * 0.0002 * (i - 11)))      # price first goes our way, then against
        TS.fetch_1m = lambda coin, a, b: [x for x in bars if a <= x[0] < b]
        assert TS.run(mem, J, now=E + H + 30)["path"] == 0                        # 60 full minutes not in yet
        st = TS.run(mem, J, now=E + H + 5 * 60); assert st["path"] == 1 and not st["errors"], st
        p = archive.read("tradesnap_path")[0]; assert p["id"] == f"SOL|{T}" and p["basis"] == "paper" and p["scaledToRef"]
        assert p["moves"]["m1"] > 0 and p["moves"]["m5"] > 0 and p["moves"]["m60"] < 0                    # + = our way for both sides
        assert p["maxFavPct"] > 0 and p["maxFavMin"] == 11 and p["maxAdvPct"] < 0 and p["maxAdvMin"] == 60
        assert TS.run(mem, J, now=E + 2 * H)["path"] == 0 and len(archive.read("tradesnap_path")) == 1       # written once
    TS.fetch_1m = lambda *a: None

def test_exit_record_and_load_join():
    mem = mem_with(blitz=[blitz_pos()], real=[real_pos()]); J = FJ(); TS.run(mem, J, now=NOW); R = mem["referee"]
    E = (TE + 29) // 60 * 60; bars = minute_bars(E - 60, 400, lambda i: 99.9 - 0.0005 * i); TS.fetch_1m = lambda coin, a, b: [x for x in bars if a <= x[0] < b]
    bp = R["chal"]["blitz"]["acct"]; p = bp["open"].pop(); bp["closed"].append({**p, "exit": 98.9, "exitT": TE + 3 * H, "how": "target", "usd": 50.0, "pct": 1.1, "roe": 33.0, "mfe": 0.012, "mae": 0.003})
    R["real"]["pos"].clear(); R["real"]["closed"].append({"pid": f"SOL|{T}", "coin": "SOL", "side": "SHORT", "fill": 99.9, "exit": 98.9, "usd": 0.4, "how": "target: limit order filled (maker fee)", "closedAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime(TE + 3 * H))})
    st = TS.run(mem, J, now=TE + 4 * H); assert st["path"] == 1 and st["exit"] == 1 and not st["errors"], st
    x = archive.read("tradesnap_exit")[0]; assert x["paper"]["how"] == "target" and x["real"]["usd"] == 0.4 and x["hoursHeld"] == pytest.approx(3.0, abs=0.01) and x["hold"]["maxFavPct"] > 0
    df = TS.load(); assert len(df) == 2 and "panel.p_r4" in df and "path_moves.m5" in df and (df["exit_real.usd"].dropna() == 0.4).all()
    assert not R["tradesnapPend"]                                              # both done: forgotten
    assert TS.audit(R, now=TE + 4 * H) == {"missingEntry": [], "missingPath": [], "missingExit": []}

def test_audit_reports_missing():
    mem = mem_with(blitz=[blitz_pos()]); R = mem["referee"]
    assert TS.audit(R, now=NOW)["missingEntry"] == [f"blitz|SOL|{T}"]
    R["chal"]["blitz"]["acct"]["closed"].append({**blitz_pos(), "exit": 99.0, "exitT": TE + H, "how": "stop"}); R["chal"]["blitz"]["acct"]["open"].clear()
    a = TS.audit(R, now=TE + 5 * H); assert a["missingPath"] == [f"SOL|{T}"] and a["missingExit"] == [f"SOL|{T}"]

def test_failures_never_raise_and_budget(monkeypatch):
    mem = mem_with(blitz=[blitz_pos()]); 
    class Bad:
        P = None; coin = None; t = None
    st = TS.run(mem, Bad(), now=NOW); assert isinstance(st, dict)                    # no panel at all: still a snapshot (panel null), no exception
    assert TS.run({"referee": "garbage"}, FJ(), now=NOW)["errors"] is not None
    assert TS.run(None, None) is not None
    monkeypatch.setattr(TS, "context", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    mem2 = mem_with(blitz=[blitz_pos(coin="ETH")]); st = TS.run(mem2, FJ(), now=NOW); assert st["new"] == 0 and st["errors"]          # recorded as a problem, not raised

def test_hanging_download_is_abandoned(monkeypatch):
    mem = mem_with(blitz=[blitz_pos()]); J = FJ(); TS.run(mem, J, now=NOW); monkeypatch.setattr(TS, "FETCH_TIMEOUT", 1); monkeypatch.setattr(TS, "fetch_1m", lambda *a: time.sleep(20))
    t0 = time.time(); st = TS.run(mem, J, now=TE + 3 * H, budget=6); assert time.time() - t0 < 8 and st["path"] == 0

def test_backfill_marks_and_record_size():
    old_t = T - 3 * 86400; pb = {**blitz_pos(t=old_t), "ft": old_t + H + 20, "exit": 99.0, "exitT": old_t + 3 * H, "how": "target"}; pr = {"pid": f"SOL|{old_t}", "coin": "SOL", "side": "SHORT", "fill": 99.9, "at": "x", "closedAt": "2026-12-14 10:00", "how": "stop", "usd": -1.0, "exit": 102.0}
    mem = mem_with(closed_blitz=[pb], closed_real=[pr]); J = FJ(old_t); st = TS.run(mem, J, now=NOW)
    assert st["backfill"] == 2 and not st["errors"], st
    rows = archive.read("tradesnap"); assert all(r["backfill"] for r in rows) and mem["referee"]["tradesnapBackfill"]["done"]
    assert TS.run(mem, J, now=NOW + 3600)["backfill"] == 0
    full = len(json.dumps(rows[0], separators=(",", ":"))); print("entry record bytes (json):", full)
    assert full < 20000

def test_record_size_with_a_wide_panel(tmp_path):
    """a realistic panel is ~500 columns: the record stays small (bytes reported by -s)"""
    import gzip
    rng = np.random.default_rng(1); J = FJ()
    for i in range(500): J.P[f"p_feat{i}"] = rng.random(4) if i % 9 else np.nan
    mem = mem_with(blitz=[blitz_pos()], real=[real_pos()]); TS.run(mem, J, now=NOW)
    rows = archive.read("tradesnap"); raw = [len(json.dumps(r, separators=(",", ":"))) for r in rows]; gz = os.path.getsize(f"{C.STATE_DIR}/archive/tradesnap.jsonl.gz")
    print(f"500-column panel: {raw} bytes raw per record, {gz} bytes gzipped for both"); assert max(raw) < 30000 and gz < 12000
