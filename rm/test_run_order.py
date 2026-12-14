"""Dec 14: the trading pass (Blitz decides, the REAL order is sent) comes before all the slow work of the hourly run; the live-data readiness helper."""
import os, time, calendar
import numpy as np, pandas as pd
import ast
from rm import fetch, config as C

SRC = open(os.path.join(os.path.dirname(__file__), "run.py")).read()
def at(s): 
    i = SRC.index(s); return i

def test_trading_pass_comes_before_all_slow_work():
    step = at('safe("referee account", referee.step')
    fallback = at("if not real_ran: _real()")
    real_hook = at('safe("REAL account (Blitz copy)", realcopy.run')
    assert real_hook < step or real_hook < fallback                       # the real-account call lives in the hook the step calls / the fallback
    assert "after_entries=_real" in SRC[step:step + 300]
    for later in ('referee.maybe_train', 'risklab.maybe_run', '── 2/6', 'blitz.step', 'arbiter_tests.maybe_run', 'referee.maybe_fit_heads', 'witnesses.maybe_fit',
                  'climate.maybe_fit', 'fulldata.maybe_fit', 'flowlab.maybe_test', '── 4/6', 'ideas.ai_ideas', 'wide.step', 'report.write,'):
        assert step < at(later), later
        assert fallback < at(later), later

def _run_calls():
    """every call in run() as (source line of the call, dotted name), by line, from the AST"""
    tree = ast.parse(SRC); fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run"); out = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            parts = []; f = n.func
            while isinstance(f, ast.Attribute): parts.append(f.attr); f = f.value
            if isinstance(f, ast.Name): parts.append(f.id)
            out.append((n.lineno, n.col_offset, ".".join(reversed(parts)), [ast.unparse(a) for a in n.args]))
    return sorted(out)

def _first(calls, name, arg0=None):
    return next((l, c) for l, c, nm, a in calls if nm == name and (arg0 is None or (a and arg0 in a[0])))

def test_whole_old_data_step_runs_in_the_old_order_before_the_panel_is_built():
    """parity with the old '1/6 data' block: archive, ext, spot+HL, live relay, ALL collectors (full), flow lab, stables, events, in that order, all before features.build"""
    calls = _run_calls()
    order = [_first(calls, "safe", "'archive download"), _first(calls, "safe", "'market extras"), _first(calls, "safe", "'spot + Hyperliquid data"),
             _first(calls, "safe", "'live data (relay)"), _first(calls, "safe", "'collectors"), _first(calls, "safe", "'flow lab (collect"),
             _first(calls, "safe", "'stablecoin supply"), _first(calls, "safe", "'scheduled events")]
    assert order == sorted(order), order
    build = _first(calls, "features.build")
    assert order[-1] < build
    assert "collect.run, log=log)" in SRC and "only=" not in SRC and "skip=" not in SRC          # the full collector run, nothing split
    for src_arg in ("fetch.update,", "fetch_ext.update", "fetch_more.update", "fetch.update_live", "collect.run", "flowlab.collect", "stables.update", "_ev.collect"):
        assert SRC.index(src_arg) < SRC.index("features.build("), src_arg
    assert "bust=True" in SRC[SRC.index("fetch.update_live"):SRC.index("fetch.update_live") + 60]
    assert SRC.index("fetch.live_ready") < SRC.index("features.build(")                           # the readiness wait is part of the data step

def test_panel_then_columns_then_referee_step():
    calls = _run_calls(); build = _first(calls, "features.build"); step = _first(calls, "safe", "'referee account")
    assert build < step
    for before in ("fulldata.add_timing", "_ev.add_features", "shocks.run", "climate.inject", "regime_vote.compute", "squeeze.update"):
        assert SRC.index(before) > SRC.index("features.build(") and SRC.index(before) < SRC.index('safe("referee account", referee.step'), before
    tail = SRC.index("── 2/6")
    assert SRC.index('safe("referee account", referee.step') < SRC.index("if not real_ran: _real()") < tail
    assert "log(f\"TRADING PASS done at" in SRC and "'%H:%M:%S'" in SRC
    assert '"tradingDone"' in SRC and '"runTiming"' in SRC
    assert "prior_data_fresh" not in SRC and "catchup" not in SRC

def test_a_failed_real_step_is_recorded_after_realcopy_and_realcopy_always_runs():
    i = at("def _real():"); j = at("safe(\"referee account\"")
    body = SRC[i:j]
    assert "realcopy.run" in body and 'x_["error"]' in body and "safe(" in body
    assert "if not real_ran: _real()" in SRC          # step died before reaching the hook: still looked after

def _live(tmp, coin, t_last):
    os.makedirs(f"{tmp}/live", exist_ok=True)
    pd.DataFrame({"t": [t_last - 3600, t_last], "o": 1.0, "h": 1.0, "l": 1.0, "c": 1.0, "v": 1.0, "tb": 1.0}).to_parquet(f"{tmp}/live/{coin}_k.parquet")

def test_live_ready_helper(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATA_DIR", str(tmp_path))
    now = calendar.timegm(time.strptime("2026-12-14 13:03", "%Y-%m-%d %H:%M")); want = calendar.timegm(time.strptime("2026-12-14 12:00", "%Y-%m-%d %H:%M"))
    coins = ["BTC", "ETH", "SOL", "XRP"]
    for c in coins: _live(tmp_path, c, want)
    r = fetch.live_ready(now=now, coins=coins)
    assert r["ok"] and r["expected"] == want and r["have"] == 4
    for c in coins: _live(tmp_path, c, want - 3600)                          # the relay still serves last hour's answer
    r = fetch.live_ready(now=now, coins=coins)
    assert not r["ok"] and r["have"] == 0 and r["btc"] == want - 3600
    for c in ("ETH", "SOL", "XRP"): _live(tmp_path, c, want)                  # coins have it but BTC does not: the panel stops at BTC's hour, so not ready
    assert not fetch.live_ready(now=now, coins=coins)["ok"]
    _live(tmp_path, "BTC", want); _live(tmp_path, "XRP", want - 3600)         # 3 of 4 coins (75%) is enough, BTC present
    assert fetch.live_ready(now=now, coins=coins)["ok"]
    _live(tmp_path, "SOL", want - 3600)                                       # 2 of 4 is not
    assert not fetch.live_ready(now=now, coins=coins)["ok"]
