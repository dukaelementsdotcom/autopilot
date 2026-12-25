"""Patient Fever: when it reads, what it orders, how it fills, what it pays. Synthetic data only"""
import inspect, json, math, time
import pytest
from rm import fever as FV, inventions as I
H = 3600; T = 1_798_416_000
Q = {f"C{i}": (1., 1.0005, 0., 5e6, 0.) for i in range(80)}; Q.update({"BTC": (50000., 50001., 0., 1e9, 0.), "1000MEME": (1., 1.0005, 0., 5e6, 0.)})

def world(hour, hot=("C1",), krw_shut=(), share=.05, name=None, n=80):
    """80 coins of $24m a day; Korea has 5% of each, wobbling; the hot ones jump to half in the last hours"""
    P, K = {}, {}
    for i in range(n):
        c = f"C{i}"; T_ = [hour - (190 - a) * H for a in range(190)]; f = 1.0
        P[c] = {"s": c, "n": 373, "k": [[t, 1.0, 1_000_000] for t in T_]}
        K[c] = {t: (1500., 1500 * 1e6 * share * (1 + .1 * math.sin(a * (i + 1))) * (10 if c in hot and a >= 189 else 1)) for a, t in enumerate(T_) if a not in krw_shut}
    return P, K
flat = lambda *a: 100.
class Bars:
    def __init__(s, path, now=9e18): s.p, s.now, s.calls = path, now, 0
    def __call__(s, c, g, a, b):
        s.calls += 1; f = s.p if c != "BTC" else (lambda t: 50000.); st = 60; r = []
        for t in range((int(a) + 59) // 60 * 60, int(min(b, s.now)), 60): x = f(t); x = x if isinstance(x, tuple) else (x, x, x, x); r.append([t, *x])
        return r
none = lambda c, a, b: 0.0
def go(S, now, path=lambda t: 1., take=None, fund=none, q=Q, shares=None):
    b = Bars(path, now); return FV.step(S, q, now, take or (lambda hour, clock=None, stop=None: world(hour, ())), b, fund, shares, lambda: now)
def ordered(hot=("C1",)): return go(None, T + 130, take=lambda h, **k: world(h, hot))

def test_reading_finds_the_fever_once():
    R = FV.reading(*world(T), T); assert R[0][3] == "C1" and R[0][4] and R[0][0] > 2.5 and sum(x[4] for x in R) == 1
    P, K = world(T + H); K["C1"][T - H] = (1500., 1500 * 1e6 * .5); assert not any(x[4] for x in FV.reading(P, K, T + H) if x[3] == "C1")       # it was already hot an hour ago
def test_reading_needs_share_size_and_age():
    assert not any(x[4] for x in FV.reading(*world(T, share=.01), T))                                                                      # 10% at the top: below 15%
    P, K = world(T); P["C1"]["n"] = 300; assert not any(x[4] for x in FV.reading(P, K, T))
    P, K = world(T); P["C1"]["k"] = [[a, b, v / 2] for a, b, v in P["C1"]["k"]]; assert not any(x[3] == "C1" for x in FV.reading(P, K, T))      # $12m a day
def test_an_hour_upbit_was_shut_does_not_blind_it():
    assert any(x[4] for x in FV.reading(*world(T, krw_shut=(60, 61)), T))
def test_thousand_contracts_are_the_same_coin():
    P, K = world(T, ()); P["MEME"] = {"s": "1000MEME", "n": 373, "k": P["C0"]["k"]}; K["MEME"] = {t: (1.5, v * (10 if t == T - H else 1)) for t, (p, v) in K["C0"].items()}
    assert [x[3] for x in FV.reading(P, K, T) if x[4]] == ["MEME"]
    S = go(None, T + 130, take=lambda h, **k: (P, K)); assert S["orders"][0]["c"] == "1000MEME"
def test_order_is_planned_after_the_answer_and_read_once_an_hour():
    calls = []; tk = lambda h, **k: calls.append(h) or world(h); S = go(None, T + 30, take=tk); assert not calls and not S["orders"]
    now = T + 130; S = FV.step(S, Q, now, tk, Bars(flat, now), none, None, lambda: T + 200); assert S["orders"][0]["at"] == T + 240 and calls == [T]
    S = go(S, T + 600, take=tk); assert calls == [T] and len(S["orders"]) == 1
    S = go(S, T + 5 * H + 50 * 60, take=tk); assert calls == [T] and S["missed"] == 5                                             # too late: written down, never traded
def test_limit_fill_needs_a_price_through_it():
    at = T + 180; S = ordered(); assert S["orders"][0]["at"] == at
    S1 = go(S, T + 2 * H - 600, lambda t: 1. if t < T + H else 1.0021); assert not S1["open"] and S1["orders"]                             # touched, not traded through
    S1 = go(S, T + 2 * H - 600, lambda t: 1. if t < T + H else (1.001, 1.0025, 1., 1.)); p = S1["open"][0]; assert p["at"] == T + H and abs(p["in"] - 1.002) < 1e-12 and p["btc"] == 50000. and p["stake"] == 30.0 and not S1["orders"]; json.dumps(S1)
    S1 = go(S, T + 3 * H + 600); assert S1["nobody"] == 1 and not S1["orders"] and not S1["open"]
def test_the_wait_is_three_hours_even_after_a_silent_lane():
    S = go(ordered(), T + 9 * H + 300, lambda t: 1. if t < T + 4 * H else 1.1); assert S["nobody"] == 1 and not S["open"]
def opened(): S = go(ordered(), T + H - 60, lambda t: 1. if t < T + 1200 else (1.001, 1.003, 1., 1.)); assert S["open"][0]["at"] == T + 1200; return S
def test_target_stop_time_and_costs():
    S = opened(); e = 1.002
    x = go(S, T + 5 * H, lambda t: 1. if t < T + 4 * H else .8)["closed"][0]; assert x["how"] == "target" and abs(x["r"] - (.15 - .0004 - .0014) / 2) < 1e-6
    x = go(S, T + 5 * H, lambda t: 1. if t < T + 4 * H else 1.2); c = x["closed"][0]; assert c["how"] == "stop" and abs(c["out"] - 1.2 * 1.0005) < 1e-9 and abs(c["r"] - (1 - c["out"] / e - .0008 - .0014) / 2) < 1e-6 and x["eq"] == 470.0      # filled at the jump; never more than its margin
    y = go(S, T + 49 * H + 600); c = y["closed"]; assert not c and y["open"]                                                       # price never goes through our own price: waits an hour, then the market
    y = go(y, T + 50 * H); c = y["closed"][0]; assert c["how"] == "2 days" and c["exit"] == T + 1200 + 49 * H and abs(c["out"] - 1.0005) < 1e-12
    y = go(S, T + 50 * H, lambda t: 1. if t < T + 1200 + 48 * H + 600 else .999); c = y["closed"][0]; assert c["out"] == 1. and c["exit"] == T + 1200 + 48 * H + 600
def test_stop_counts_before_target():
    assert go(opened(), T + 5 * H, lambda t: 1. if t < T + 4 * H else (1., 1.3, .5, 1.))["closed"][0]["how"] == "stop"
def test_both_tolls_are_charged_and_a_missing_one_waits():
    S = opened(); path = lambda t: 1. if t < T + 4 * H else .8
    def broken(*a): raise OSError
    W = go(S, T + 5 * H, path, fund=broken); assert W["open"] and "FEVER" in W["errors"]
    x = go(W, T + 5 * H + 300, path, fund=lambda c, a, b: .001 if c == "BTC" else -.01)["closed"][0]; assert abs(x["r"] - (.15 - .0004 - .0014 - .011) / 2) < 1e-6
def test_a_loss_is_never_larger_than_its_margin():
    S = FV.fresh(T); FV.book(S, {"c": "X", "u": "X", "at": T, "in": 1., "btc": 1., "stake": 30.}, -.4, 0., 1., (2., T, "stop"), T); assert S["eq"] == 470.0
def test_three_an_hour_five_at_a_time_and_a_day_of_rest():
    S = ordered(("C1", "C2", "C3", "C4", "C5")); assert len(S["orders"]) == 3
    S = go(S, T + H + 130, take=lambda h, **k: world(h, ("C6", "C7", "C8"))); assert len(S["orders"]) == 6
    S = go(S, T + 2 * H - 60, lambda t: 1. if t < T + H + 1200 else 1.01); assert len(S["open"]) == 5 and S["full"] == 1
    S = go(ordered(), T + 20 * H + 130, take=lambda h, **k: world(h)); assert not S["orders"] and S["signals"] == 1
    S = go(ordered(), T + 25 * H + 130, take=lambda h, **k: world(h)); assert len(S["orders"]) == 1
def test_refusals():
    tk = lambda h, **k: world(h)
    for q in ({**Q, "C1": (1., 1.01, 0., 5e6, 0.)}, {**Q, "C1": (1., 1.0005, 0., 1e5, 0.)}, {**Q, "C1": (30., 30.01, 0., 5e6, 0.)}, {k: v for k, v in Q.items() if k != "C1"}): S = go(None, T + 130, take=tk, q=q); assert not S["orders"] and S["skipped"] == 1
    assert go(None, T + 130, take=tk, shares={"C1": 1})["skipped"] == 1
def test_half_a_picture_is_no_reading():
    def bad(h, **k): raise RuntimeError("x")
    S = None
    for i in range(4): S = go(S, T + 130 + 300 * i, take=bad); assert bool(S["errors"]) == (i == 3) and S["hour"] == 0
    assert not go(S, T + 1500)["errors"]
def test_collect():
    P, K = world(T, n=170); iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)); dead = set()
    def get(url, **q):
        if url.endswith("market/all"): return [{"market": "KRW-" + c} for c in list(P) + ["BTC", "USDT"]]
        c = q["market"][4:]
        if c in dead: raise OSError
        return [{"candle_date_time_utc": iso(t), "trade_price": p, "candle_acc_trade_price": v} for t, (p, v) in K[c].items()] + [{"candle_date_time_utc": iso(T), "trade_price": 9., "candle_acc_trade_price": 9.}]
    feed = lambda L, h: {"coins": {c: P[c] for c in L if c in P}, "none": [], "errors": {}}
    p, k = FV.collect(T, get, pause=0, feed=feed); assert len(p) == 170 and T not in k["C1"] and FV.reading(p, k, T) == FV.reading(P, K, T)          # the running hour is never read
    dead |= {f"C{i}" for i in range(20)}
    with pytest.raises(RuntimeError): FV.collect(T, get, pause=0, feed=feed)
    dead.clear()
    with pytest.raises(RuntimeError): FV.collect(T, get, pause=0, feed=lambda L, h: {"coins": {}, "errors": {c: "x" for c in L}})
    with pytest.raises(RuntimeError): FV.collect(T + H, get, pause=0, feed=feed)                                                           # the feed is still an hour behind
def test_exam():
    def rec(r, n, per=9):
        S = FV.fresh(T)
        for i in range(n): FV.book(S, {"c": "X", "u": "X", "at": T + i * 7 * 86400 // per, "in": 1., "btc": 1., "stake": 1.}, r + (.02 if i % 2 else -.02), 0., 1., (1., T, "target"), T)
        return S
    assert rec(.01, 120)["status"] == "passed" and rec(-.01, 120)["status"] == "retired" and rec(.01, 59)["status"] == "running" and rec(.01, 60, 30)["status"] == "running"
def test_a_fault_never_touches_the_others(monkeypatch):
    from rm import seoul as SE
    monkeypatch.setattr(SE, "step", lambda S, *a, **k: {**(S or {}), "errors": {}}); monkeypatch.setattr(FV, "step", lambda *a, **k: 1 / 0); tick = [{"symbol": f"C{i}USDT", "bidPr": "1", "askPr": "1", "indexPrice": "1", "usdtVolume": "1", "fundingRate": "0"} for i in range(250)]
    S = I.run({"fever": {"keep": 1}, "seoul": {"k": 2}}, T + 1800, lambda p, **q: tick if p == "tickers" else []); assert S["fever"] == {"keep": 1} and S["seoul"]["k"] == 2 and "FEVER" in S["errors"] and S["ats"]
def test_it_can_touch_nothing_that_trades():
    src = inspect.getsource(FV); assert not any(x in src for x in ("BINANCE", "RM_RELAY", "realcopy", "api_key", "X-MBX", "from .", "place_order", "/api/live"))
def test_view(): json.dumps(FV.view(opened())); json.dumps(FV.view(FV.fresh(T))); assert FV.view(ordered())["orders"][0]["c"] == "C1"
def test_it_keeps_to_its_time():
    """Upbit's list answers, its prices hang: nothing may run on after the budget"""
    tick = [0.]; P, K = world(T, n=170); n = []
    def get(url, **q):
        if url.endswith("market/all"): return [{"market": "KRW-" + c} for c in P]
        n.append(1); tick[0] += 11; raise OSError
    feed = lambda L, h: {"coins": {c: P[c] for c in L}, "errors": {}}
    with pytest.raises(RuntimeError): FV.collect(T, get, lambda: tick[0], 60, 0, feed)
    assert len(n) <= 10; n.clear(); asked = []
    with pytest.raises((TimeoutError, RuntimeError)): FV.collect(T, get, lambda: 100., 60, 0, lambda L, h: asked.append(1) or feed(L, h))
    assert not asked and not n
    S = FV.step(None, Q, T + 130, lambda *a, **k: asked.append(1), Bars(flat, T + 130), none, None, lambda: 100., 120.); assert not asked and S["hour"] == 0 and not S["errors"]
def test_hourly_tolls_are_all_counted():
    rows = [{"fundingRate": "-0.01", "fundingTime": str((T + k * H) * 1000)} for k in range(1, 60)]; seen = {}
    def fetch(path, **q): seen.update(q); return rows[::-1][:q["pageSize"]]
    assert abs(FV.funding("X", T, T + 49 * H, fetch) + .49) < 1e-9 and seen["pageSize"] == 100
def test_hours_nobody_looked_are_counted():
    S = ordered(); assert S["missed"] == 0; assert go(S, T + H + 130)["missed"] == 0; assert go(S, T + 9 * H + 130)["missed"] == 8
def test_a_contract_that_disappears_frees_its_place():
    S = opened(); q = {k: v for k, v in Q.items() if k != "C1"}
    class Gone(Bars):
        def __call__(s, c, *a): return [] if c != "BTC" else super().__call__(c, *a)
    f = lambda S, now: FV.step(S, q, now, lambda h, **k: world(h, ()), Gone(flat, now), none, None, lambda: now)
    S = f(S, T + 60 * H); assert S["open"]; S = f(S, T + 75 * H); assert not S["open"] and S["closed"][0]["how"] == "late, contract gone"
    def refused(*a): raise OSError
    f = lambda S, now: FV.step(S, q, now, lambda h, **k: world(h, ()), Gone(flat, now), refused, None, lambda: now)
    S = f(opened(), T + 75 * H); assert S["open"]; S = f(S, T + 98 * H); assert not S["open"] and "without them" in json.dumps(S["notes"])
def test_two_fills_seen_together_are_booked_by_their_minute():
    S = go(ordered(("C1", "C2")), T + 200); S["open"] = [{"c": f"D{i}", "u": f"D{i}", "z": 3, "share": .2, "at": T, "in": 1., "btc": 5e4, "seen": T + 9 * H, "stake": 30., "now": 0.} for i in range(4)]; a, b = [o["c"] for o in S["orders"]]
    class Two(Bars):
        def __call__(s, c, g, x, y): s.p = (lambda t: 1.1 if t >= T + (3000 if c == a else 1500) else 1.); return super().__call__(c, g, x, y)
    now = T + H + 30; S["hour"] = T; S = FV.step(S, Q, now, None, Two(flat, now), none, None, lambda: now); assert len(S["open"]) == 5 and S["open"][-1]["c"] == b and S["full"] == 1
def test_a_stop_in_the_minute_of_the_fill_counts():
    S = go(ordered(), T + H, lambda t: 1. if t < T + 1200 else (1., 1.2, .5, 1.)); S = go(S, T + H + 30, lambda t: 1. if t < T + 1200 else (1., 1.2, .5, 1.)); assert S["closed"][0]["how"] == "stop" and S["closed"][0]["exit"] == T + 1200
def test_the_volume_feed():
    import os, shutil, subprocess
    if not shutil.which("node"): pytest.skip("no node here")
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_volumes.js"); r = subprocess.run(["node", f], capture_output=True, text=True, timeout=60); assert r.returncode == 0, r.stderr
