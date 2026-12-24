"""Seoul Opens the Door: when it trades, what it pays, what it refuses. Synthetic data only"""
import inspect, json, time
from rm import seoul as SE, inventions as I
H = 3600; T = 1_798_416_000                                                          # Dec 28 2026, 00:00 UTC
Q = {"NEW": (100., 100.1, 0., 5e6, 0.), "1000MEME": (1., 1.001, 0., 5e6, 0.), "THIN": (1., 1.001, 0., 2e5, 0.), "BTC": (50000., 50001., 0., 1e9, 0.)}
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t))

class World:
    def __init__(s, path=lambda t: 100., age=60): s.m = {"Upbit": ["BTC"] + [f"C{i}" for i in range(300)], "Bithumb": ["BTC"] + [f"C{i}" for i in range(400)]}; s.won = {"MEME": 1.5, "THIN": 1500.}; s.calls = 0; s.door = {}; s.path = path; s.age = age; s.now = T; s.down = set()
    def get(s, url, **q):
        ex = "Upbit" if "upbit" in url else "Bithumb"
        s.calls += 1
        if ex in s.down: raise OSError("no answer")
        if url.endswith("market/all"): return [{"market": "KRW-" + c} for c in s.m[ex]] + [{"market": "BTC-X"}]
        c = q["market"][4:]; t0 = s.now - 600 if c == "BTC" else s.door.get((ex, c)); pr = 75e6 if c == "BTC" else s.won.get(c, 150000.); return [{"candle_date_time_utc": iso(t), "trade_price": pr} for t in range(t0 // 60 * 60, s.now, 60)][-200:][::-1] if t0 and t0 <= s.now else []
    def bars(s, c, gran, a, b):
        st = {"1m": 60, "1H": H}[gran]; a0 = a if gran == "1m" else max(a, b - s.age * H); return [[t, s.path(t), s.path(t) * 1.0001, s.path(t) * .9999, s.path(t)] for t in range((a0 + st - 1) // st * st, min(b, s.now), st)]
    def run(s, S, now, fund=lambda c, a, b: 0.0, Q_=Q, shares=None): s.now = int(now); return SE.step(S, Q_, now, s.get, s.bars, fund, shares, lambda: s.now)

def opened(path=lambda t: 100., door=T + 5 * 60, coin="NEW", ex="Upbit", w=None):
    w = w or World(path); S = w.run(None, T - H); w.m[ex] = w.m[ex] + [coin]; S = w.run(S, T); assert [x["c"] for x in S["waiting"]] == [coin] and not S["open"]
    w.door[(ex, coin)] = door; S = w.run(S, T + 10 * 60); assert S["waiting"][0]["t0"] == door and not S["open"]; return w, S

def test_what_was_there_before_is_not_an_opening():
    w = World(); S = w.run(None, T); assert not S["waiting"] and not S["open"]; S = w.run(S, T + 300); assert not S["waiting"]
def test_short_at_the_next_full_hour_at_its_first_price():
    w, S = opened(lambda t: 100. if t < T + H + 60 else 101.); S = w.run(S, T + 59 * 60); assert not S["open"]
    S = w.run(S, T + H + 30); assert not S["open"]                                     # the first minute is not finished yet
    S = w.run(S, T + H + 7 * 60); p = S["open"][0]; assert p["at"] == T + H and abs(p["in"] - 99.9) < 1e-9 and p["stake"] == 150.0 and not S["waiting"]; json.dumps(S)
def test_target_stop_and_time():
    for end, how, r in ((94., "target", .05 - .0012), (106., "stop", None), (100., "12 hours", None)):
        w, S = opened(lambda t, e=end: 100. if t < T + 3 * H else e); S = w.run(S, T + H + 120); S = w.run(S, T + 4 * H); 
        if how == "12 hours": assert S["open"]; S = w.run(S, T + 13 * H + 120)
        c = S["closed"][0]; assert c["how"] == how and not S["open"]
        if r: assert abs(c["r"] - r) < 1e-6 and S["eq"] == round(500 + 150 * 10 * c["r"], 2)
        if how == "stop": assert c["r"] < -.06 and c["out"] > 106                        # a jump through the stop is filled at the jump, not at the stop
        if how == "12 hours": assert c["exit"] == T + 13 * H and -.0035 < c["r"] < -.003
def test_stop_counts_before_target_and_loss_never_exceeds_the_margin():
    w, S = opened(); w.bars = lambda c, g, a, b: [[t, 100., 120., 80., 100.] if t >= T + 2 * H else [t, 100., 100., 100., 100.] for t in range(a, min(b, w.now), 60 if g == "1m" else H)]
    S = w.run(S, T + H + 120); S = w.run(S, T + 3 * H); assert S["closed"][0]["how"] == "stop"
    S = SE.fresh(T); SE.book(S, {"c": "X", "ex": "Upbit", "t0": T, "at": T, "in": 1., "stake": 150.}, -.4, 0., (1.4, T, "stop"), T); assert S["eq"] == 350.0
def test_funding_is_paid_and_a_missing_answer_waits():
    w, S = opened(lambda t: 100. if t < T + 3 * H else 94.); S = w.run(S, T + H + 120)
    def broken(c, a, b): raise OSError
    S = w.run(S, T + 4 * H, broken); assert S["open"] and "SEOUL" in S["errors"]; S = w.run(S, T + 5 * H, lambda c, a, b: -.01); c = S["closed"][0]; assert abs(c["r"] - (.05 - .0012 - .01)) < 1e-6 and c["exit"] == T + 3 * H + 60
def test_seen_after_the_hour_is_filled_after_it_was_seen_or_not_at_all():
    """price falls every minute: a fill from before the decision would show as a better (higher) price"""
    w = World(lambda t: 100. - max(0, t - T - H) / 60 * .1); S = w.run(None, T - H); w.m["Upbit"] += ["NEW"]; w.door[("Upbit", "NEW")] = T + 300
    S = w.run(S, T + H + 600); assert not S["open"] and S["waiting"][0]["plan"] == T + H + 601; S = w.run(S, T + H + 900); p = S["open"][0]
    assert p["at"] == T + H + 660 and abs(p["in"] - (100 - 1.1) * .999) < 1e-9
    w = World(); S = w.run(None, T - H); w.m["Upbit"] += ["NEW"]; w.door[("Upbit", "NEW")] = T + 300; S = w.run(S, T + H + 1000); S = w.run(S, T + H + 1300); assert not S["open"] and S["missed"] == 1 and not S["waiting"]
def test_a_run_that_starts_before_the_hour_but_hears_the_answer_after_it_gets_no_price_of_the_hour():
    w = World(); S = w.run(None, T - H); w.m["Upbit"] += ["NEW"]; w.door[("Upbit", "NEW")] = T + 300; w.now = T + H + 5; S = SE.step(S, Q, T + H - 10, w.get, w.bars, None, None, lambda: w.now); S = w.run(S, T + H + 400); assert S["open"][0]["at"] == T + H + 60
def test_refusals():
    w, S = opened(coin="THIN"); S = w.run(S, T + H + 120); assert not S["open"] and S["skipped"] == 1
    w, S = opened(coin="NOWHERE"); S = w.run(S, T + H + 120); assert not S["open"] and S["skipped"] == 1
    w, S = opened(w=World(age=30)); S = w.run(S, T + H + 120); assert not S["open"] and S["skipped"] == 1
    w, S = opened(coin="MEME"); S = w.run(S, T + H + 120); assert S["open"][0]["c"] == "1000MEME"
    w, S = opened(); S = w.run(S, T + H + 120, shares={"NEW": 1}); assert not S["open"] and S["skipped"] == 1                       # a share with the same ticker
    w = World(); w.won["NEW"] = 45000.; w, S = opened(w=w); S = w.run(S, T + H + 120); assert not S["open"] and "not the same coin" in S["notes"][0]["text"]
    w, S = opened(); S = w.run(S, T + H + 120, Q_={**Q, "NEW": (100., 101., 0., 5e6, 0.)}); assert not S["open"] and "spread" in S["notes"][0]["text"]
def test_a_broken_list_is_never_taken_for_openings():
    w = World(); full = w.m["Upbit"]; w.m["Upbit"] = full[:100]; S = w.run(None, T); assert "Upbit" not in S["known"]
    w.m["Upbit"] = full[:210]; S = w.run(S, T + 300); w.m["Upbit"] = full; S = w.run(S, T + 600); assert not S["waiting"] and len(S["known"]["Upbit"]) == 301
def test_it_keeps_to_its_time_and_questions():
    w = World(); S = w.run(None, T); w.m["Upbit"] = w.m["Upbit"] + [f"N{i}" for i in range(12)]; w.calls = 0; S = w.run(S, T + 300); assert len(S["waiting"]) == 12 and w.calls <= 2 + 8; first = {x["c"] for x in S["waiting"] if x.get("asked")}
    S = w.run(S, T + 600); assert {x["c"] for x in S["waiting"] if x.get("asked") == T + 600} >= {f"N{i}" for i in range(12)} - first        # those not asked yet come first
    tick = [T]
    def slow(url, **q): tick[0] += 6; return w.get(url, **q)
    S = SE.step(S, Q, T + 900, slow, w.bars, None, None, lambda: tick[0]); assert tick[0] - T <= SE.BUDGET + 12 and S["errors"]["SEOUL"] == "out of time"
def test_second_opening_within_48_hours_is_skipped():
    w, S = opened(); S = w.run(S, T + H + 120); w.m["Bithumb"] += ["NEW"]; w.door[("Bithumb", "NEW")] = T + 20 * H + 300; S = w.run(S, T + 20 * H + 600); S = w.run(S, T + 21 * H + 120); assert S["n"] == 1 and not S["open"] and S["skipped"] == 1
def test_an_exchange_that_is_down_is_reported_the_third_time_and_loses_nothing():
    w, S = opened(); w.down = {"Upbit"}; S2 = w.run(S, T + 15 * 60); assert not S2["errors"]; S2 = w.run(w.run(S2, T + 20 * 60), T + 25 * 60); assert "SEOUL Upbit" in S2["errors"] and S2["waiting"] == S["waiting"] and S2["known"] == S["known"]; assert w.run(S2, T + H + 120)["open"]
    w.down = set(); assert not w.run(S2, T + 30 * 60)["errors"]
def test_prices_that_do_not_answer_are_asked_again_and_reported_once_a_run():
    w = World(); S = w.run(None, T - H); w.m["Upbit"] = w.m["Upbit"] + ["NEW", "TWO"]; w.door = {("Upbit", "NEW"): T + 300, ("Upbit", "TWO"): T + 300}; real = w.get; w.get = lambda url, **q: {"error": 1} if q.get("market") == "KRW-BTC" else real(url, **q)
    S = w.run(S, T + 600); S = w.run(S, T + 900); assert not S["errors"] and not any(x.get("t0") for x in S["waiting"]) and len(S["waiting"]) == 2
    S = w.run(S, T + 1200); assert "3 runs in a row" in S["errors"]["SEOUL Upbit prices"]; w.get = real; S = w.run(S, T + 1500); assert not S["errors"] and all(x["t0"] == T + 300 for x in S["waiting"]); assert len(w.run(S, T + H + 120)["open"]) == 1
def test_exam():
    def rec(r, n, gap=2):
        S = SE.fresh(T)
        for i in range(n): SE.book(S, {"c": "X", "ex": "Upbit", "t0": T, "at": T + i * gap * 86400, "in": 1., "stake": 1.}, r + (.03 if i % 2 else -.03), 0., (1., T, "target"), T)
        return S
    assert rec(.02, 60)["status"] == "passed" and rec(-.02, 40)["status"] == "retired" and rec(.02, 39)["status"] == "running" and rec(.02, 40, 1)["status"] == "running"      # good, bad, not a look, too few weeks
def test_a_fault_never_touches_the_other_ideas(monkeypatch):
    monkeypatch.setattr(SE, "step", lambda *a, **k: 1 / 0); tick = [{"symbol": f"C{i}USDT", "bidPr": "1", "askPr": "1", "indexPrice": "1", "usdtVolume": "1", "fundingRate": "0"} for i in range(250)]
    S = I.run({"seoul": {"keep": 1}}, T + 1800, lambda p, **q: tick if p == "tickers" else []); assert S["seoul"] == {"keep": 1} and "SEOUL" in S["errors"] and S["ats"]
def test_it_can_touch_nothing_that_trades():
    src = inspect.getsource(SE); assert not any(x in src for x in ("BINANCE", "RM_RELAY", "realcopy", "api_key", "X-MBX", "from .", "place", "order("))
def test_view():
    w, S = opened(); json.dumps(SE.view(S)); assert SE.view(S)["waiting"][0]["c"] == "NEW"
