"""The inventions' paper lane: rules, fills, liquidation, toll, exam, separation from everything that trades. Synthetic data only."""
import inspect, json, math, os, time
import pytest
from rm import inventions as I

H = 3600; MON = 1_798_416_000                                                       # Monday Dec 28 2026, 00:00 UTC
assert time.gmtime(MON).tm_wday == 0 and time.gmtime(MON).tm_hour == 0
q = lambda p, gap=0.0, v=1e7, rate=0.0001, half=0.0001: (p * (1 - half), p * (1 + half), gap, v, rate)
def S0(now, coins=(), interval=8): return I.prepare({"info": {"at": now, "rwa": {c: 0 for c in coins}, "interval": {c: interval for c in coins}}}, now)
flat = lambda names, a, b: {c: [[t, 100., 100., 100., 100.] for t in range(a, b, H)] for c in names}
def world(**p): return {c: q(p.get(c, 100.)) for c in I.KOREA + I.SLEEPERS + I.BITCOINLIKE + ("BTC",)}

# ── when ──
def test_calendar():
    ids = lambda t: {x[0] for x in I.due(t)}
    assert ids(MON + 3 * H + 60) == {"BATON", "FIRE"} and ids(MON + 21 * H) == {"BATON_BACK", "FIRE"} and ids(MON + 8 * H) == {"FIRE"} and ids(MON + 32 * H) == {"THERMO", "FIRE"} and ids(MON + 4 * H) == {"TIDE8", "FIRE"}
    assert not I.due(MON + 3 * H + 601)                                             # more than 10 minutes late: never filled from the past
    fri = MON - 3 * 86400; assert I.date(fri) == "2026-12-25" and "BATON" not in ids(fri + 3 * H) and "THERMO" not in ids(fri + 8 * H)       # Christmas: both closed
    assert "BATON_BACK" not in ids(MON + 2 * 86400 + 21 * H)                         # Dec 30 evening: Seoul stays closed on Dec 31
    assert "BATON" not in ids(MON + 5 * 86400 + 3 * H)                               # Saturday

# ── the relay ideas ──
def test_baton_follows_seoul():
    t = MON + 3 * H; Q = world(SAMSUNG=102., SKHYNIX=102.); legs, _ = I.measure({}, Q, "BATON", t, t, t + 60, flat); assert len(legs) == 15 and all(s == 1 for _, s in legs) and not {c for c, _ in legs} & set(I.KOREA)
    assert I.measure({}, world(SAMSUNG=98., SKHYNIX=98.), "BATON", t, t, t + 60, flat)[0][0][1] == -1
    assert I.measure({}, world(SAMSUNG=100.4, SKHYNIX=100.4), "BATON", t, t, t + 60, flat)[0] == []
    assert I.measure({}, world(**{c: 102. for c in I.KOREA + I.SLEEPERS}), "BATON", t, t, t + 60, flat)[0] == []             # the sleepers already followed
    assert I.measure({}, Q, "BATON", t, t, t + 60, lambda n, a, b: {})[0] is None     # no prices: no trade, tried again
def test_baton_back():
    t = MON + 21 * H; Q = world(**{c: 102. for c in I.CHIPS_US}); assert I.measure({}, Q, "BATON_BACK", t, t, t + 60, flat)[0] == [["SAMSUNG", 1], ["SKHYNIX", 1]]
def bars(names, a, b):
    out = {}
    for c in names:                                                                # shares move twice as much as Bitcoin
        k = 1 if c == "BTC" else 2; p = 0.0; out[c] = []
        for n, t in enumerate(range(a, b, H)): out[c].append([t, 100 * math.exp(k * .01 * math.sin(n * .7)), 0, 0, 0])
    return out
def test_two_thermometers():
    t = MON + 86400 + 8 * H; B = bars(("BTC",) + I.BITCOINLIKE, t - 252 * H, t + H); last = {c: next(x[1] for x in B[c] if x[0] == t - 11 * H) for c in B}
    Q = {c: q(last[c]) for c in B}; Q["BTC"] = q(last["BTC"] * math.exp(.02)); Q["COIN"] = q(last["COIN"] * math.exp(.04)); Q["HOOD"] = q(last["HOOD"] * math.exp(.08))
    legs = dict(I.measure({}, Q, "THERMO", t, t, t + 60, lambda n, a, b: B)[0]); assert legs["MSTR"] == 1 and "COIN" not in legs and legs["HOOD"] == -1       # 2 x 2% expected: followed, overdone

# ── the forced-trader ideas ──
def feed(S, coins, t0, hours, gap):
    for n in range(hours * 12):
        t = t0 + n * 300 + 40; I.remember(S, {c: q(100., gap(c, t)) for c in coins}, t)
def test_toll_tide():
    t = MON + 4 * H; C = ["AAA", "BBB", "CCC"]; S = S0(MON, C); feed(S, C, MON, 4, lambda c, _: {"AAA": -.006, "BBB": .005, "CCC": .001}[c]); Q = {c: q(100.) for c in C}
    assert sorted(I.tide(S, Q, t)[0]) == [["AAA", 1], ["BBB", -1]]
    S["info"]["interval"]["AAA"] = 4; assert I.tide(S, Q, t)[0] == [["BBB", -1]]; S["info"]["rwa"]["BBB"] = 1; assert I.tide(S, Q, t)[0] == []
    assert I.tide(S0(MON, C), Q, t)[0] is None                                       # nothing recorded yet
def crash(n_thrown, depth=-.03, n=60):
    C = [f"C{i}" for i in range(n)]; t = MON + 20 * H; S = S0(MON, C); feed(S, C, MON, 20, lambda c, x: depth if int(c[1:]) < n_thrown and t - 1800 < x < t - 1500 else 0.0); return S, {c: q(100.) for c in C}, t
def test_fire_sale():
    S, Q, t = crash(12); legs, _ = I.fire(S, Q, t); assert len(legs) == 12 and all(s == 1 for _, s in legs)
    S, Q, t = crash(11); assert I.fire(S, Q, t)[0] == []                             # 18% of the coins is not the whole market
    S, Q, t = crash(20, -.015); assert I.fire(S, Q, t)[0] == []
    S, Q, t = crash(12); S["fired"] = {f"C{i}": t - 5 * H for i in range(5)}; assert len(I.fire(S, Q, t)[0]) == 7
    S, Q, t = crash(4); assert len(I.fire(S, Q, t, lambda n, h: {f"C{i}": -.05 for i in range(30)})[0]) == 30      # 5-minute readings hint at a crash: the minutes decide
def test_measurements_never_read_the_running_hour():
    S, Q, t = crash(12); I.remember(S, {f"C{i}": q(50., -.5) for i in range(60)}, t + 30); assert len(I.fire(S, Q, t + 60)[0]) == 12

# ── money ──
def one(sd=1, idea="TIDE8", c="AAA", at=MON + 4 * H + 40):
    S = S0(at, [c]); S["open"] = [{"idea": idea, "t": MON + 4 * H, "at": at, "out": MON + 8 * H - 360, "legs": [{"c": c, "sd": sd, "in": 100., "adv": 0., "fund": 0., "rate": -.005}], "why": ""}]; return S
def test_fill_and_costs():
    S = one(); I.leave(S, {"AAA": q(101., half=.0005)}, MON + 8 * H - 300, time.time() + 9, look=lambda *a: [0.0]); x = S["closed"][0]; assert x["r"] == pytest.approx(101 * .9995 / 100 - 1 - .0012, abs=1e-6) and not S["open"]
    assert S["books"]["TIDE8"]["lev"]["20"]["eq"] == pytest.approx(500 * (1 + 6 * x["r"]), abs=.01) and S["books"]["TIDE8"]["lev"]["5"]["eq"] == pytest.approx(500 * (1 + 1.5 * x["r"]), abs=.01)
def test_open_until_its_time():
    S = one(); I.leave(S, {"AAA": q(101.)}, MON + 6 * H, time.time() + 9, look=lambda *a: [0.0]); assert S["open"] and not S["closed"]
def test_toll_is_booked_only_when_the_gate_was_passed():
    S = one(); I.leave(S, {"AAA": q(100., rate=.0001)}, MON + 8 * H + 60, time.time() + 9, look=lambda *a: [0.0]); assert S["closed"][0]["r"] == pytest.approx(-.0001 - .0012 + .005, abs=1e-6)       # long while shorts pay 0.5%: received, at the rate shown before the gate
    S = one(-1); I.leave(S, {"AAA": q(100., rate=.0001)}, MON + 8 * H + 60, time.time() + 9, look=lambda *a: [0.0]); assert S["closed"][0]["r"] == pytest.approx(-.0001 - .0012 - .005, abs=1e-6)
def test_liquidation():
    S = one(); I.leave(S, {"AAA": q(103.)}, MON + 8 * H - 300, time.time() + 9, look=lambda *a: [.05]); L = S["books"]["TIDE8"]["lev"]
    assert L["20"]["eq"] == 350.0 and L["20"]["liq"] == 1 and L["15"]["eq"] > 500 and L["5"]["eq"] > 500 and L["20"]["dd"] == .3                  # 5% against us: only the 20x margin is gone (30% of the account)

# ── the whole run ──
def test_run_from_signal_to_booking(tmp_path, monkeypatch):
    names = [f"X{i}" for i in range(300)]; px = {c: 100. for c in names + list(I.KOREA + I.SLEEPERS)}; px.update(SAMSUNG=103., SKHYNIX=103.)
    def fetch(path, **k):
        if path == "contracts": return [{"symbol": c + "USDT", "isRwa": "NO" if c in names else "YES", "fundInterval": "8"} for c in px]
        if path == "tickers": return [{"symbol": c + "USDT", "bidPr": p, "askPr": p, "indexPrice": p, "usdtVolume": 1e7, "fundingRate": 0} for c, p in px.items()]
        s = {"1H": H, "5m": 300}[k["granularity"]]; return [[t * 1000, 100, 100, 100, 100, 0, 0] for t in range(k["startTime"] // 1000 // s * s + s, k["endTime"] // 1000, s)]
    monkeypatch.setattr(I, "get", fetch); monkeypatch.setattr(I.candles, "__defaults__", (fetch, "candles")); t = MON + 3 * H + 45
    S = I.run({}, t, fetch); assert [p["idea"] for p in S["open"]] == ["BATON"] and len(S["open"][0]["legs"]) == 15; S = I.run(S, t + 300, fetch); assert len(S["open"]) == 1           # not entered twice
    for c in I.SLEEPERS: px[c] = 102.
    I.save(S, str(tmp_path)); S = I.run(I.load(str(tmp_path)), MON + 15 * H + 40, fetch); b = S["books"]["BATON"]; assert not S["open"] and b["n"] == 1 and b["sum"] == pytest.approx(.02 - .0012)
    I.save(S, str(tmp_path)); V = json.load(open(tmp_path / "live.json")); assert V["rows"][0]["n"] == 1 and V["rows"][0]["r"] == pytest.approx(1.88)
def test_fill_uses_the_price_after_the_measurement():
    S, Q, t = crash(12); I.enter(S, Q, t + 40, time.time() + 9, fresh=lambda: {f"C{i}": q(104.) for i in range(60)}); assert S["open"][0]["idea"] == "FIRE" and S["open"][0]["legs"][0]["in"] == pytest.approx(104 * 1.0001)
    S, Q, t = crash(12); I.enter(S, Q, t + 40, time.time() + 9, fresh=lambda: 1 / 0); assert not S["open"] and S["done"]["FIRE"] < t          # no fresh price: no fill, tried again
def test_missed_decisions_are_written_down():
    S = S0(MON); I.enter(S, {}, MON + 5 * H + 1200, time.time() + 9); assert S["books"]["BATON"]["missed"] == 1 and S["books"]["TIDE8"]["missed"] == 1 and S["books"]["FIRE"]["missed"] == 5 and not S["open"]; I.enter(S, {}, MON + 5 * H + 1500, time.time() + 9); assert S["books"]["BATON"]["missed"] == 1

# ── the exam ──
def fill(S, idea, xs, per_day=1):
    for n, r in enumerate(xs): I.book(S, {"idea": idea, "t": MON + n // per_day * 86400, "at": 0, "out": 0, "why": "", "legs": [{"c": "A", "sd": 1, "in": 1., "r": r, "adv": 0.}]}, 0)
def test_t_distribution():
    from scipy.stats import t
    assert all(abs(t.sf(x, d) - I.t_sf(x, d)) < 1e-9 for x in (-4, -1, 0, .3, 1.7, 3, 8) for d in (2, 7, 30, 200))
def test_exam_passes_a_real_edge_and_stops_a_loser():
    S = S0(0); fill(S, "BATON", [.01, .02, .015, -.004] * 15); B = S["books"]["BATON"]; assert B["status"] == "passed" and B["looks"][0]["n"] == 20
    S = S0(0); fill(S, "BATON", [-.01, -.02, -.015, .004] * 10); assert S["books"]["BATON"]["status"] == "retired"
def test_exam_never_looks_in_between_and_needs_weeks():
    S = S0(0); fill(S, "FIRE", [.02, .021] * 9 + [.02]); assert not S["books"]["FIRE"]["looks"]
    S = S0(0); fill(S, "TIDE8", [.02, .021, .019] * 10, per_day=3); assert S["books"]["TIDE8"]["status"] == "running" and len(S["books"]["TIDE8"]["weeks"]) == 2             # brilliant, but only two weeks
def test_worthless_ideas_rarely_pass():
    import random; R = random.Random(7); hit = 0
    for _ in range(150):
        S = S0(0)
        for i in I.IDEAS: fill(S, i, [R.gauss(0, .02) for _ in range(100)])
        hit += any(b["status"] == "passed" for b in S["books"].values())
    assert hit <= 14                                                                 # 5% promised; 14 of 150 is far outside what 5% can give by luck
def test_a_retired_idea_opens_nothing():
    S, Q, t = crash(12); S["books"]["FIRE"]["status"] = "retired"; I.enter(S, Q, t + 40, time.time() + 9); assert not S["open"]

# ── separation ──
def test_it_can_touch_nothing_that_trades():
    src = inspect.getsource(I); assert not any(w in src for w in ("BINANCE", "RM_RELAY_KEY", "RM_OWN_RELAY", "realcopy", "import shorts", "from .", "X-MBX", "api_key"))
    y = open(os.path.join(os.path.dirname(os.path.dirname(I.__file__)), ".github/workflows/fast.yml")).read(); job = y[y.index("\n  inventions:"):y.index("\n  sheriff:")]
    assert not any(w in job for w in ("BINANCE", "RM_RELAY", "secrets.", "origin/state", "heads/state", "impulse")) and "refs/heads/inventions" in job and "continue-on-error: true" in job
    for f in ("realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast"): assert "inventions" not in open(os.path.join(os.path.dirname(I.__file__), f + ".py")).read()
def test_health():
    assert not I.health({})[0]; V = I.view(S0(1000)); assert I.health({"inventions": V}, 1000 + 600)[0] and not I.health({"inventions": V}, 1000 + 7200)[0]

# ── the jammed door ──
def test_door_reading():
    import numpy as np, pandas as pd; from rm import door as D
    n = D.LOOK; px = np.full(n, 100.); px[1::2] = 100.4; oc = np.full(n, 1e6); de = 2e7 * (1 + .1 * np.sin(np.arange(n)))
    assert D.score(oc * px, oc, de) is None                                                                                      # nobody opened anything
    oc[-60:-30] = 1e6 * np.linspace(1, 1.3, 30); oc[-30:] = 1.3e6; px[-10:] = 104.; de[-2:] = 8e6; s, lose, nar = D.score(oc * px, oc, de); assert lose > 1 and nar > 2 and s == pytest.approx(lose * nar, abs=.01)
    px2 = px.copy(); px2[-10:] = 96.; assert D.score(oc * px2, oc, de)[0] < -2                                                    # the longs are losing
    de2 = de.copy(); de2[-2:] = 6e7; assert D.score(oc * px, oc, de2)[0] == 0                                                     # wide door: nothing, whoever loses
    t = MON; g = np.arange(t - (n - 1) * H, t + H, H); ox = pd.DataFrame({"coin": "SOL", "t": g, "oi_usd": oc * px, "oi_ccy": oc}); dp = pd.DataFrame({"coin": "SOL", "t": g - H, "b2": de / 2, "a2": de / 2}); r = D.read(t, dp, ox); assert r["SOL"][0] == pytest.approx(s, abs=.05)
    late = pd.concat([dp, pd.DataFrame({"coin": ["SOL"], "t": [t], "b2": [1.], "a2": [1.]})]); lox = pd.concat([ox, pd.DataFrame({"coin": ["SOL"], "t": [t + H], "oi_usd": [1.], "oi_ccy": [9e9]})]); assert D.read(t, late, lox) == r        # the running hour changes nothing
def doc(t, **s): return lambda: {"t": t, "scores": {**{f"Z{i}": [0, 0, 0] for i in range(20)}, **{c: [v, 1, v] for c, v in s.items()}}}
def test_jam_enters_holds_and_leaves():
    t = MON + 8 * H; S = S0(MON, ["AAA", "BBB"]); Q = {"AAA": q(100.), "BBB": q(50.)}
    I.jam(S, Q, t + 300, doc(t, AAA=3.)); assert not S["open"]                                                                   # too early
    I.jam(S, Q, t + 1200, doc(t - 8 * H, AAA=3.)); assert not S["open"] and S["done"].get("JAM") != t                            # an old reading is never used
    I.jam(S, Q, t + 1500, doc(t, AAA=3., BBB=1.9)); assert [p["legs"][0]["c"] for p in S["open"]] == ["AAA"]; I.jam(S, Q, t + 1800, doc(t, AAA=3.)); assert len(S["open"]) == 1
    I.jam(S, Q, t + 8 * H + 1500, doc(t + 8 * H, AAA=1.2)); I.leave(S, Q, t + 8 * H + 1500, time.time() + 9, look=lambda *a: [0.0]); assert len(S["open"]) == 1       # still above 1: stays
    Q["AAA"] = q(110.); I.jam(S, Q, t + 16 * H + 1500, doc(t + 16 * H, AAA=.8)); I.leave(S, Q, t + 16 * H + 1500, time.time() + 9, look=lambda *a: [0.0]); x = S["closed"][0]; assert not S["open"] and x["r"] == pytest.approx(.1 - .0012 - .0002, abs=5e-4)
    assert S["books"]["JAM"]["lev"]["20"]["eq"] == pytest.approx(500 * (1 + .3 * .2 * 20 * x["r"]), abs=.01)
def test_jam_leaves_after_three_days_and_writes_down_misses():
    t = MON + 8 * H; S = S0(MON, ["AAA"]); Q = {"AAA": q(100.)}; I.jam(S, Q, t + 1500, doc(t, AAA=3.)); I.jam(S, Q, t + 72 * H + 1500, doc(t + 72 * H, AAA=9.)); I.leave(S, Q, t + 72 * H + 1500, time.time() + 9, look=lambda *a: [0.0]); assert not S["open"] and len(S["closed"]) == 1
    S = S0(MON); I.jam(S, Q, t + 4600, doc(t, AAA=3.)); I.jam(S, Q, t + 4900, doc(t, AAA=3.)); assert S["books"]["JAM"]["missed"] == 1 and not S["open"]
    S = S0(t + 60); I.jam(S, Q, t + 1500, doc(t, AAA=3.)); assert not S["open"]                                                  # a reading from before its birth is not traded
def test_jam_has_its_own_exam():
    S = S0(0); fill(S, "JAM", [.02, -.01, .015] * 19); assert not S["books"]["JAM"]["looks"]; fill(S, "JAM", [.02] * 3); assert S["books"]["JAM"]["looks"][0]["n"] == 60 and S["books"]["BATON"]["pCorr"] == 1.0
def test_only_the_paper_lane_reads_the_door():
    d = os.path.dirname(I.__file__); hit = {f for f in os.listdir(d) if f.endswith(".py") and "door.json" in open(os.path.join(d, f)).read()}; assert hit <= {"door.py", "inventions.py", "run.py", "test_inventions.py"}
