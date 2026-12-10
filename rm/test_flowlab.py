"""Flow lab (owner, Dec 10): collects, knows when data is enough, tests honestly, promotes and paper-trades by itself."""
import numpy as np, pandas as pd, pytest
from rm import flowlab as FL

STEP, DAY = 300, 86400
T0 = 1_790_000_000 // DAY * DAY

def market(days=45, coins=FL.COINS[:8], edge=0.0, seed=0):
    """5-minute bars. With edge > 0, a sudden move with a volume surge and aggressive flow keeps drifting the same way for an hour."""
    rng = np.random.default_rng(seed); rows = []
    n = days * DAY // STEP
    for coin in coins:
        r = rng.normal(0, 0.002, n); v = rng.uniform(80, 120, n); tb = v * rng.uniform(0.45, 0.55, n)
        for k in rng.integers(400, n - 40, n // 300):
            d = rng.choice([-1, 1]); r[k] += d * 0.02; v[k] *= 6; tb[k] = v[k] * (0.85 if d > 0 else 0.15)
            r[k + 1:k + 13] += d * edge / 12
        c = 100 * np.exp(np.cumsum(r)); o = np.r_[100, c[:-1]]
        hi = np.maximum(o, c) * 1.0005; lo = np.minimum(o, c) * 0.9995
        rows.append(pd.DataFrame({"coin": coin, "t": T0 + np.arange(n) * STEP, "o": o, "h": hi, "l": lo, "c": c, "v": v, "tb": tb}))
    return pd.concat(rows, ignore_index=True)

def frames(kl): return {c: FL.frame(c, kl) for c in sorted(set(kl.coin))}

def test_one_minute_candles_become_complete_five_minute_bars():
    rows = [[T0 + 60 * i, 1 + i, 2 + i, 0.5, 1.5 + i, 10, 6] for i in range(12)]                  # 12 minutes: two full bars, one partial
    g = FL.kl_5m(rows)
    assert list(g.t) == [T0, T0 + 300] and g.o.iloc[0] == 1 and g.c.iloc[0] == 1.5 + 4 and g.h.iloc[1] == 2 + 9 and g.v.iloc[0] == 50 and g.tb.iloc[0] == 30

def test_server_minutes_become_five_minute_bars():
    book = FL.agg_server("book", [{"c": "BTC", "t": T0 + 10, "b1": 3, "a1": 1}, {"c": "BTC", "t": T0 + 70, "b1": 1, "a1": 1}, {"c": "PEPE", "t": T0, "b1": 1, "a1": 1}])
    assert list(book.coin) == ["BTC"] and abs(book.imb.iloc[0] - 0.25) < 1e-9
    liq = FL.agg_server("liq", [{"c": "ETH", "t": T0, "long": 5, "short": 1}, {"c": "ETH", "t": T0 + 120, "long": 2, "short": 0}])
    assert liq.liqL.iloc[0] == 7 and liq.liqS.iloc[0] == 1
    prem = FL.agg_server("prem", [{"c": "SOL", "t": T0, "mark": 101, "index": 100}])
    assert abs(prem.prem.iloc[0] - 100) < 1e-6

def test_ready_only_with_enough_complete_days_and_coins():
    kl = market(days=31)
    r = FL.readiness(frames={"kl": kl, "book": kl[kl.t < T0 + 10 * DAY].assign(imb=0.1)})
    assert r["kl"]["ready"] and r["kl"]["coins"] == 8 and not r["book"]["ready"] and r["book"]["days"] == 10
    r = FL.readiness(frames={"kl": market(days=31, coins=FL.COINS[:7])}); assert not r["kl"]["ready"]          # 7 coins < 8

def test_entry_is_the_next_bars_open_and_a_gap_fills_at_the_open():
    t = T0 + np.arange(10) * STEP
    f = pd.DataFrame({"o": [100, 101, 102, 103, 104, 90, 90, 90, 90, 90], "h": [101, 101.5, 102.5, 103.5, 104.5] + [91] * 5, "l": [100, 101, 102, 103, 104] + [89] * 5,
                      "c": [100, 101, 102, 103, 104, 90, 90, 90, 90, 90], "sd": [0.001] * 10}, index=t)
    sig = np.zeros(10); sig[0] = 1
    (te, r), = FL.simulate(f, sig, ("trail", 8), 0.0)
    assert te == T0 and abs(r - (90 / 101 - 1)) < 1e-9                                    # entered at 101 (next open); gap -> filled at 90, not the stop

def test_a_real_edge_passes_on_unseen_days():
    kl = market(days=45, edge=0.03, seed=1); ready = FL.readiness(frames={"kl": kl})
    res = FL.run_battery(frames(kl), ["ignition", "book"], ready)
    assert res["ignition"]["passed"], res["ignition"] and "book" not in res                # book has no data: not tested at all
    assert res["ignition"]["test"]["trades"] >= 40 and all(s > 0 for s in res["ignition"]["test"]["slices"])

def test_pure_noise_does_not_pass():
    kl = market(days=45, edge=0.0, seed=2); ready = FL.readiness(frames={"kl": kl})
    res = FL.run_battery(frames(kl), ["ignition"], ready)
    assert not res["ignition"]["passed"] and "not proven" in res["ignition"]["verdict"]

def test_maybe_test_runs_when_ready_promotes_and_waits_a_week(monkeypatch):
    kl = market(days=45, edge=0.03, seed=1)
    monkeypatch.setattr(FL, "load_frames", lambda: frames(kl))
    R = {"flowlab": {"ready": FL.readiness(frames={"kl": kl})}}; now = T0 + 46 * DAY
    res = FL.maybe_test(R, log=lambda *a: None, now=now)
    rule = R["flowlab"]["rules"]["ignition"]; assert res["ignition"]["passed"] and rule["acct"]["cash"] == 500.0
    assert FL.maybe_test(R, log=lambda *a: None, now=now + DAY) is None                     # not due again for a week
    assert FL.maybe_test(R, log=lambda *a: None, now=now + 8 * DAY) is not None
    R2 = {"flowlab": {"ready": FL.readiness(frames={"kl": kl})}}
    assert FL.maybe_test(R2, log=lambda *a: None, now=now, time_left=60) is None             # never squeezed into a run without time

def test_nothing_ready_nothing_tested():
    R = {"flowlab": {"ready": {"kl": {"ready": False}}}}
    assert FL.maybe_test(R, log=lambda *a: None, now=T0) is None and "tests" not in R["flowlab"]

def _rule(exit_=("hold", 12)):
    return {"family": "ignition", "params": {"N": 3, "z": 3, "f": 0.05}, "exit": list(exit_),
            "acct": {"start": 500.0, "cash": 500.0, "equity": 500.0, "open": {}, "closed": [], "lastBar": {}}}

def test_paper_trader_opens_on_a_signal_and_closes_on_time():
    kl = market(days=3, coins=("BTC",), edge=0.03, seed=3); f = FL.frame("BTC", kl)
    sig = FL.signal("ignition", f, {"N": 3, "z": 3, "f": 0.05}); k = int(np.flatnonzero(sig)[-1])
    fk = f.iloc[:k + 1]; t_end = int(fk.index[-1]) + STEP
    mins = [[t_end - 60, 100, 100, 100, 100.0]]
    R = {"flowlab": {"rules": {"ignition": _rule()}}}
    out = FL.trade(R, log=lambda *a: None, now=t_end, fetch=lambda coin, rule: (fk, mins) if coin == "BTC" else (None, []))
    A = R["flowlab"]["rules"]["ignition"]["acct"]; p = A["open"]["BTC"]
    assert out[0]["open"] == "BTC" and p["entry"] == 100.0 and p["side"] == int(sig[k])
    later = [[t_end + 60 * i, 100, 101, 99, 100 + p["side"] * 0.5] for i in range(70)]
    FL.trade(R, log=lambda *a: None, now=t_end + 70 * 60, fetch=lambda coin, rule: (fk, later) if coin == "BTC" else (None, []))
    c = A["closed"][-1]; assert c["how"].startswith("time (60 min)") and abs(c["pct"] - (0.5 - 0.15)) < 1e-6 and "BTC" not in A["open"]
    FL.trade(R, log=lambda *a: None, now=t_end + 75 * 60, fetch=lambda coin, rule: (fk, later) if coin == "BTC" else (None, []))
    assert "BTC" not in A["open"]                                                           # the same bar never opens twice

def test_paper_trader_trailing_stop_on_minute_prices():
    R = {"flowlab": {"rules": {"ignition": _rule(("trail", 288))}}}; A = R["flowlab"]["rules"]["ignition"]["acct"]
    A["open"]["BTC"] = {"coin": "BTC", "side": 1, "entry": 100.0, "t0": T0, "checked": T0, "best": 100.0, "exit": ["trail", 288], "dist": 0.01, "bar": T0 - 300}
    mins = [[T0, 100, 103, 100, 103], [T0 + 60, 103, 103, 101.5, 101.6]]                   # best 103 -> stop 101.97: hit
    FL.trade(R, log=lambda *a: None, now=T0 + 120, fetch=lambda coin, rule: (pd.DataFrame({"sd": [0.001]}, index=[T0]), mins) if coin == "BTC" else (None, []))
    c = A["closed"][-1]; assert c["how"] == "trailing stop" and abs(c["exit"] - 103 * 0.99) < 1e-9

def test_a_losing_rule_retires_itself():
    R = {"flowlab": {"rules": {"ignition": _rule()}}}; A = R["flowlab"]["rules"]["ignition"]["acct"]
    A["closed"] = [{"pct": -0.1}] * 40
    out = FL.trade(R, log=lambda *a: None, now=T0, fetch=lambda coin, rule: (None, []))
    assert R["flowlab"]["rules"]["ignition"]["retired"] and any("retired" in o for o in out)
