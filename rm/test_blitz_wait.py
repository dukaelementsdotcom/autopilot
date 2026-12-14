import json, copy
import numpy as np, pandas as pd
from rm import blitz as BL, risklab as RL

H = 3600; T0 = 1_700_000_000 // H * H     # signal hour open time t_now
CFG = BL.WAIT_ARMS["wait_see"]; CTL = BL.ARMS["blitz_control"]
SIG = {"coin": "X", "sd": -1, "prob": 0.7, "stop": 0.02}

def candles(t, cl=100.0, n=6):
    ts = [t - H * (n - 1 - i) for i in range(n)]
    return {"X": pd.DataFrame({"t": ts, "O": cl, "H": cl, "L": cl, "Cl": cl})}

def minutes(E, closes, hi=None, lo=None, n=None):
    n = n or len(closes); out = []
    for i in range(n):
        c = closes[min(i, len(closes) - 1)]
        out.append((E + 60 * i, c, hi.get(i, c) if hi else c, lo.get(i, c) if lo else c, c))
    return out

def fetcher(rows):
    def f(coin, a, b): return None if rows is None else [r for r in rows if a <= r[0] < b]
    return f

def pending_state(sd=-1):
    st = BL._step_wait("wait_see", CFG, None, candles(T0), [dict(SIG, sd=sd)], T0, fetch=fetcher(None))
    assert len(st["pending"]) == 1 and not st["open"] and st["pending"][0]["ref"] == 100.0 and st["pending"][0]["t"] == T0
    return st

def run_next(st, rows, sd_px=100.0):
    t1 = T0 + H
    return BL._step_wait("wait_see", CFG, st, candles(t1, sd_px), [], t1, fetch=fetcher(rows))

def test_enters_when_first_15_min_move_our_way_and_replays_minutes():
    E = T0 + H; st = pending_state(-1)
    # short: price falls to 99.5 at minute 15, then target (-1.125%) hit inside the first hour at minute 30
    rows = minutes(E, [100.0] * 14 + [99.5] * 16 + [98.0] * 30)
    st = run_next(st, rows)
    assert not st["pending"] and not st["open"] and len(st["closed"]) == 1
    c = st["closed"][0]; assert c["why"] == "TP" and c["side"] == "SHORT" and c["t_in"] == T0 and c["ref"] == 100.0 and c["move15_pct"] == 0.5
    assert c["t_out"] == E + 60 * 30 + 0 or c["t_out"] >= E + 15 * 60
    json.dumps(st)

def test_skips_when_it_moved_against_us_and_is_free_next_hour():
    E = T0 + H; st = pending_state(-1)
    rows = minutes(E, [100.0] * 14 + [100.4] * 46)
    t1 = T0 + H
    st = BL._step_wait("wait_see", CFG, st, candles(t1), [dict(SIG, coin="X")], t1, fetch=fetcher(rows))
    assert st["nSkipped"] == 1 and st["skipped"][0]["move_pct"] < 0 and not st["open"] and not st["closed"]
    assert len(st["pending"]) == 1 and st["pending"][0]["t"] == t1       # took the new hour's signal at once
    json.dumps(st)

def test_open_trade_continues_on_hourly_candles_and_one_at_a_time():
    E = T0 + H; st = pending_state(-1)
    st = run_next(st, minutes(E, [99.8] * 60))
    assert len(st["open"]) == 1 and st["open"][0]["entry"] == 99.8 and st["open"][0]["lastCheck"] == T0 + H
    t2 = T0 + 2 * H; c = candles(t2, 99.8); c["X"].loc[c["X"].t == t2, "L"] = 90.0
    st = BL._step_wait("wait_see", CFG, st, c, [SIG], t2, fetch=fetcher(None))
    assert len(st["closed"]) == 1 and st["closed"][0]["why"] == "TP"
    # pending blocks a second signal
    st2 = pending_state(-1)
    st2 = BL._step_wait("wait_see", CFG, st2, candles(T0), [SIG], T0, fetch=fetcher(None))
    assert len(st2["pending"]) == 1

def test_fetch_failure_drops_pending_without_exception():
    st = pending_state(-1)
    st = run_next(st, None)
    assert not st["pending"] and not st["open"] and st["nDropped"] == 1 and st["dropped"][0]["why"] == "no minute data"
    def boom(*a): raise RuntimeError("x")
    st = pending_state(-1); st = BL._step_wait("wait_see", CFG, st, candles(T0 + H), [], T0 + H, fetch=boom)
    assert not st["pending"] and st["nDropped"] == 1; json.dumps(st)

def test_control_identical_with_and_without_wait_arm():
    c = candles(T0); a = BL._step_arm("blitz_control", CTL, None, c, [SIG], T0)
    BL._step_wait("wait_see", CFG, None, c, [SIG], T0, fetch=fetcher(None))
    b = BL._step_arm("blitz_control", CTL, None, c, [SIG], T0)
    assert a == b and len(a["open"]) == 1

def test_step_wrapper_isolates_failure(monkeypatch):
    class J:
        pass
    monkeypatch.setattr(BL, "_step_wait", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    t = T0
    P = pd.DataFrame({"t": [t], "coin": ["X"]}); j = J(); j.P = P; j.t = P.t
    j._bars = lambda coin: (np.array([t]), np.array([100.0]), np.array([100.0]), np.array([100.0]), np.array([100.0]))
    mem = {"referee": {"blitzStream": {"t": t, "calls": [{"coin": "X", "side": "short", "pt": 0.7, "stop": 0.02}]}}}
    BL.step(mem, j, "2026-12-14T00:00:00Z"); assert "blitz_control" in mem["blitz"]["arms"] and "wait_see" not in mem["blitz"]["arms"]
    assert len(mem["blitz"]["arms"]["blitz_control"]["open"]) == 1; json.dumps(mem)

def test_graduation_carries_trades_per_day_and_skips():
    def tr(i, r): return {"coin": "X", "side": "SHORT", "t_in": i * 3600, "t_out": i * 3600 + 600, "ret_pct": r, "pnl": r, "why": "TP"}
    mem = {"blitz": {"arms": {"blitz_control": {"closed": [tr(i, 0.1) for i in range(40)], "maxDD": 5},
                              "wait_see": {"label": "w", "closed": [tr(i, 1.0) for i in range(25)], "maxDD": 5, "nSkipped": 7}}}}
    R = {}; RL.graduation(mem, R, log=lambda *a: None)
    p = R["labPending"]["wait_see"]; assert p["skipped"] == 7 and "perDay" in p and p["blitzPerDay"] >= p["perDay"]
    from rm.report import needs
    txt = " ".join(n["text"] for n in needs(R, mem)); assert "Trades a day" in txt and "skipped" in txt

def test_records_moves_at_5_10_15_30_for_entered_and_skipped():
    E = T0 + H
    st = run_next(pending_state(-1), minutes(E, [100.0] * 4 + [99.0] * 6 + [99.5] * 5 + [99.8] * 15 + [99.9] * 30)[:35])
    m = st["open"][0]["moves"]; assert m["m5"] == 1.0 and m["m10"] == 1.0 and m["m15"] == 0.5 and m["m30"] is not None
    st = run_next(pending_state(-1), minutes(E, [100.0] * 14 + [100.4] * 1)[:16])
    assert st["skipped"][0]["moves"]["m30"] is None and st["skipped"][0]["moves"]["m15"] == -0.4; json.dumps(st)
