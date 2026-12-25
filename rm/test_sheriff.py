"""Surest First: what it reads, what it takes, how it fills, what it pays. Synthetic data only"""
import inspect, json, math, os
import pytest
from rm import sheriff as SF, inventions as I
H = 3600; T = 1_798_416_000; h0 = T // H
def Q(**kw):
    q = {f"C{i}": (1., 1.0004, 0., 5e6, 0.) for i in range(260)}; q.update({c: (100., 100.02, 0., 1e8, 0.) for c in SF.TEN}); q["BTC"] = (50000., 50001., 0., 1e9, 0.); q.update(kw); return q
def k_(hour, last=1.25, n=95, vol=4e6, before=1.): return [[hour - (n - a) * H, before, before * 1.001, before * .999, before if a < n - 1 else last, vol, vol / 2] for a in range(n)]
def m_(hour, crowd=.5): return [[t, 1e7, crowd, crowd, 1.0, 1.1] for t in range(hour - 83 * H, hour + 1, 300)]
def W(**kw): return {"c7": lambda c: .1, "high": 0, "btc24": 0., "btc7": 0., "mid24": .01, "mid7": .02, "ups24": 1, "ups72": 2, "downs24": 0, "downs72": 1, **kw}
nofund = lambda c, a, b: 0.0
def wish(c="C1", s=-1, sure=.015, kind="sheriff", x=(.10, .08, 24)): return {"c": c, "s": s, "x": list(x), "sure": sure, "kind": kind, "why": "test"}
def bars(path): return lambda c, g, a, b: [[t, *([path(t)] * 4 if not isinstance(path(t), tuple) else path(t))] for t in range((int(a) + 59) // 60 * 60, int(b), 60)]

def test_the_learner_answers_as_in_the_study():
    C = json.load(open(os.path.join(os.path.dirname(os.path.abspath(SF.__file__)), "sheriff_check.json"))); assert max(abs(a - b) for x, y in zip(C["x"], C["y"]) for a, b in zip(SF.predict(x), y)) < 1e-6 and len(SF.model()["columns"]) == 37
def test_a_step_counts_only_the_first_time_in_48_hours_and_only_when_large():
    assert SF.events(k_(T), T) == (.20, pytest.approx(.25)); assert SF.events(k_(T, .69), T)[0] == -.30; assert SF.events(k_(T, 1.05), T) is None and SF.events(k_(T, vol=1e5), T) is None and SF.events(k_(T), T + H) is None
    K = k_(T); K[-10][4] = 1.22; assert SF.events(K, T) is None; K[-10][4] = 1.16; assert SF.events(K, T)[0] == .20 and SF.events(k_(T, n=60), T) is None
def test_nothing_newer_than_five_minutes_before_the_hour_is_read():
    r = SF.readings(k_(T), m_(T), T, .20, W()); assert abs(r["crowd"] - math.log(.5)) < 1e-9 and r["move"] == pytest.approx(.25)
    M = m_(T); M[-1][2] = 9.; assert SF.readings(k_(T), M, T, .20, W())["crowd"] == r["crowd"]; M[-2][2] = 9.; assert SF.readings(k_(T), M, T, .20, W())["crowd"] != r["crowd"]
    r["midcrowd"] = r["relcrowd"] = None; assert set(SF.model()["columns"]) <= set(r)
def test_missing_positions_leave_the_coin_out():
    r = SF.readings(k_(T), [], T, .20, W()); assert r["crowd"] is None and r["oi24"] is None and r["taker3"] is None
def test_surest_first_four_places_three_a_side_one_a_coin():
    S = SF.fresh(T); SF.enter(S, Q(), T + 130, [wish("C1", sure=.011), wish("C2", sure=.03), wish("C3", sure=.012), wish("C4", sure=.02, kind="birth"), wish("C5", 1, .0101), wish("C2", sure=.029), wish("C6", 1, .0100)])
    assert [p["c"] for p in S["open"]] == ["C2", "C4", "C3", "C5"] and S["open"][0]["stake"] == 37.5 and S["open"][0]["in"] == round(1. * .9995, 12) and S["open"][3]["in"] == round(1.0004 * 1.0005, 12) and S["open"][0]["out"] == T + 24 * H
def test_refusals():
    for q, c in ((Q(C1=(1., 1.01, 0., 5e6, 0.)), "C1"), (Q(C1=(1., 1.0004, 0., 1e5, 0.)), "C1"), (Q(), "NOWHERE")): S = SF.fresh(T); SF.enter(S, q, T, [wish(c)]); assert not S["open"] and S["notes"]
def start(s=-1, x=(.10, .08, 24)): S = SF.fresh(T); SF.enter(S, Q(C1=(1., 1., 0., 5e6, 0.)), T + 120, [wish(s=s, x=x)]); return S
def test_stop_target_time_and_costs():
    q = Q(C1=(1., 1., 0., 5e6, 0.)); fee = 4 * SF.FEE + .0002; i = .9995
    S = start(); SF.follow(S, q, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else .85), nofund); c = S["closed"][0]; assert c["how"] == "target" and c["r"] == pytest.approx(.10 - fee, abs=1e-6) and S["eq"] == round(500 + 37.5 * 5 * c["r"], 2)
    S = start(); SF.follow(S, q, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else 1.2), nofund); c = S["closed"][0]; assert c["how"] == "stop" and c["r"] == pytest.approx(-(1.2 * 1.001 / i - 1) - fee, abs=1e-6) and S["eq"] == 462.5                     # filled at the jump; never more than its margin
    S = start(); SF.follow(S, q, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else (1., 1.3, .5, 1.)), nofund); assert S["closed"][0]["how"] == "stop"
    S = start(1); SF.follow(S, q, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else .5), nofund); assert S["closed"][0]["how"] == "stop" and S["closed"][0]["r"] < -.49
    S = start(); SF.follow(S, q, T + 24 * H, bars(lambda t: 1.), nofund); assert S["open"]; SF.follow(S, q, T + 24 * H + 120, bars(lambda t: 1.), nofund); c = S["closed"][0]; assert c["how"] == "time" and c["exit"] == T + 24 * H and c["r"] == pytest.approx(-(1.0005 / i - 1) - fee, abs=1e-6)
def test_the_shield_and_every_toll_count_the_right_way():
    up = Q(C1=(1., 1., 0., 5e6, 0.), **{c: (110., 110.022, 0., 1e8, 0.) for c in SF.TEN}); S = start(); SF.follow(S, up, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else 1.09), lambda c, a, b: .01 if c == "C1" else .001); c = S["closed"][0]
    assert c["shield"] == pytest.approx(.10 - .001 - 2 * SF.FEE - .0002, abs=1e-6) and c["coin"] == pytest.approx(-(1.09 * 1.001 / .9995 - 1) + .01 - 2 * SF.FEE, abs=1e-6)                          # a short with a long shield: the market's rise is given back; the short receives the toll, the shield pays
def test_missing_tolls_wait_and_a_vanished_contract_frees_its_place():
    def no(*a): raise OSError
    S = start(); q = Q(); SF.follow(S, q, T + 4 * H, bars(lambda t: .8), no); assert S["open"] and "tolls" in S["errors"]; SF.follow(S, q, T + 4 * H + 300, bars(lambda t: .8), nofund); assert S["closed"][0]["exit"] < T + 200
    S = start(); q = Q(); del q["C1"]; SF.follow(S, q, T + 26 * H, lambda *a: [], no); assert S["open"]; SF.follow(S, q, T + 49 * H, lambda *a: [], no); assert not S["open"]
def prices(up=()): return {**{f"C{i}": {str(h0 - n): 1. for n in range(1, 171)} for i in range(260)}, "BTC": {str(h0 - n): 5e4 for n in range(1, 171)}, **{c: {**{str(h0 - n): 1. for n in range(2, 171)}, str(h0 - 1): 1.25} for c in up}}
def test_a_round_asks_only_for_moving_coins_and_finds_wishes(monkeypatch):
    S = SF.fresh(T - 80 * H); asked = []; get = lambda L, stop, clock=None, tag=0: asked.extend(L) or {c: {"k": k_(T), "m": m_(T)} for c in L}; monkeypatch.setattr(SF, "predict", lambda x: [0, .02, 0, .01, 0, 0])
    w = SF.wishes(S, prices(("C1", "C2")), Q(), T + 130, T, {f"C{i}": 0 for i in range(260)}, 9e18, get, lambda c: [[0, 0, 1.3]]); assert sorted(asked) == ["C1", "C2"] and len(w) == 2 and w[0]["s"] == -1 and w[0]["x"] == [.10, .08, 24] and S["read"][1:] == [2, 2, 2] and len(S["log"]) == 2
    asked.clear(); SF.wishes(S, prices(("C1", "C2")), Q(), T + 400, T, {f"C{i}": 0 for i in range(260)}, 9e18, get, lambda c: []); assert not asked                                        # the same step is not asked again for two days
    S = SF.fresh(T)
    with pytest.raises(RuntimeError): SF.wishes(S, prices([f"C{i}" for i in range(9)]), Q(), T, T, {f"C{i}": 0 for i in range(260)}, 9e18, lambda *a, **k: {}, lambda c: [])
    assert not S["log"]
def test_three_days_of_looking_first(monkeypatch):
    monkeypatch.setattr(SF, "predict", lambda x: [0, .02, 0, .01, 0, 0]); S = SF.fresh(T - 60 * H); w = SF.wishes(S, prices(("C1",)), Q(), T + 130, T, {f"C{i}": 0 for i in range(260)}, 9e18, lambda L, *a, **k: {c: {"k": k_(T), "m": m_(T)} for c in L}, lambda c: []); assert w == [] and "would have shorted C1" in S["notes"][0]["text"] and S["log"]
def test_an_error_after_the_answers_can_be_tried_again(monkeypatch):
    monkeypatch.setattr(SF, "predict", lambda x: 1 / 0); S = SF.fresh(T - 80 * H)
    with pytest.raises(ZeroDivisionError): SF.wishes(S, prices(("C1",)), Q(), T, T, {f"C{i}": 0 for i in range(260)}, 9e18, lambda L, *a, **k: {c: {"k": k_(T), "m": m_(T)} for c in L}, lambda c: [])
    assert not S["log"] and not S["on"]
def test_a_share_is_not_a_birth():
    S = SF.fresh(T); S["births"] = {"TSLA": T - 24 * H}; S["names"] = ["TSLA"]; q = Q(TSLA=(2., 2.001, 0., 5e6, 0.)); S["bitget"] = sorted(q); a = dict(get=lambda *x, **k: {}, ask=lambda *x: ""); assert SF.births(S, T, T, q, 9e18, **a, rwa={"TSLA": 0}) and not SF.births(S, T, T, q, 9e18, **a, rwa={"TSLA": 1})
def test_after_a_silent_spell_the_shield_leaves_with_the_coin():
    up = Q(C1=(1., 1., 0., 5e6, 0.), **{c: (150., 150.03, 0., 1e8, 0.) for c in SF.TEN}); S = start(); SF.follow(S, up, T + 9 * H, lambda c, g, a, b: bars(lambda t: 100.01 if c in SF.TEN else (1. if t < T + 2 * H else .85))(c, g, a, b), nofund); assert S["closed"][0]["shield"] == pytest.approx(-2 * SF.FEE - .0002, abs=1e-6)
def test_births():
    S = SF.fresh(T); xml = lambda L: "".join(f"<Prefix>data/futures/um/daily/klines/{c}USDT/</Prefix>" for c in L); L = [f"C{i}" for i in range(500)]; S["bitget"] = sorted([*Q(), "NEW"]); get = lambda N, stop, clock=None, tag=0: {c: {"k": k_(T, n=20), "m": []} for c in N if c == "NEW"}
    ask = lambda u, w=0, r=False: xml(L); assert SF.births(S, T, T, Q(), 9e18, get, ask=ask) == [] and not S["births"]; L.append("NEW"); q = Q(NEW=(2., 2.001, 0., 5e6, 0.)); hour = T + 3 * H; assert SF.births(S, hour, hour, q, 9e18, get, ask=ask) == [] and S["births"] == {"NEW": T - 20 * H}
    w = SF.births(S, T + 4 * H, T + 4 * H, q, 9e18, get, ask=ask); assert [x["c"] for x in w] == ["NEW"] and w[0]["s"] == -1; assert not SF.births(S, T + 5 * H, T + 5 * H, q, 9e18, get, ask=ask)
def test_doors_are_taken_once_and_only_fresh():
    V = {"seoul": {"open": [{"c": "C1", "ex": "Upbit", "at": T}]}}; S = SF.fresh(T); assert len(SF.doors(S, T + 300, lambda *a: V)) == 1 and not SF.doors(S, T + 600, lambda *a: V) and not SF.doors(SF.fresh(T), T + 1300, lambda *a: V)
class World:
    """everything outside, answering quickly"""
    def __init__(s): s.now = T + 130; s.calls = []; s.down = False
    def fetch(s, p, **q): return [{"symbol": f"{c}USDT", "isRwa": "NO"} for c in Q()] if p == "contracts" else [{"symbol": f"{c}USDT", "bidPr": str(v[0]), "askPr": str(v[1]), "indexPrice": str(v[0]), "usdtVolume": str(v[3]), "fundingRate": "0"} for c, v in Q().items()]
    def get(s, L, stop, clock=None, tag=0): s.calls.append(list(L)); return {} if s.down else {c: {"k": k_(T), "m": m_(T)} for c in L}
    def ask(s, u, w=20, r=False): return "" if r else {}
    def run(s, S, P): return SF.run(S, P, s.now, s.fetch, s.get, lambda c, g, a, b: [], nofund, s.ask, lambda c: [], lambda: s.now)
def test_a_whole_run_reads_once_an_hour_and_counts_what_it_missed():
    w = World(); P = prices(("C1",)); S, ch = w.run(None, P); assert ch and S["hour"] == T and S["read"][1] == 0 or S["read"]; n = len(w.calls); w.now += 300; S, ch = w.run(S, P); assert not ch and len(w.calls) == n
    w.now = T + 5 * H + 40 * 60; S, ch = w.run(S, P); assert not ch and S["hour"] == T + 5 * H and S["missed"] == 1; json.dumps(SF.view(S))
def test_a_silent_feed_is_reported_the_third_time_and_nothing_is_lost():
    w = World(); w.down = True; P = prices([f"C{i}" for i in range(9)]); orig = SF.keep_prices; S = SF.fresh(T); S["log"] = [[T, "X", .1]]
    try:
        SF.keep_prices = lambda *a: None
        for i in range(3): w.now = T + 130 + 300 * i; S, _ = w.run(S, P); assert bool(S["errors"]) == (i == 2) and S["hour"] == 0
    finally: SF.keep_prices = orig
def test_the_twin_at_20x_takes_the_same_trades():
    q = Q(C1=(1., 1., 0., 5e6, 0.)); S = start(); SF.follow(S, q, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else .85), nofund); r = S["closed"][0]["r"]; assert S["eq20"] == round(500 + 37.5 * 10 * r, 2) and S["eq"] == round(500 + 37.5 * 5 * r, 2)
    S = start(); SF.follow(S, q, T + 2 * H + 300, bars(lambda t: 1. if t < T + 2 * H else 1.2), nofund); assert S["eq20"] == 462.5
    S = start(); [S.pop(k) for k in ("eq20", "peak20", "dd20")]; [p.pop("stake20") for p in S["open"]]; SF.follow(S, q, T + 2 * H, bars(lambda t: 1.), nofund); assert S["eq20"] == 500 and SF.view(S)["eq20"] == 500          # a record from before the twin
def test_blitz_pulse_only_reports():
    from rm import health as HL
    D = 86400; R = {"chal": {"blitz": {"acct": {"equity": 700, "curve": [[T - 40 * D, 500], [T - 16 * D, 2900], [T - 1, 700]], "closed": [{"t": T - 8 * D}], "open": []}}}}; ok, d = HL.blitz_pulse(R, T); assert not ok and "76% below" in d and "no new trade for 8 days" in d and "+40%" in d
    R["chal"]["blitz"]["acct"].update(equity=2900, open=[{"t": T - D}]); assert HL.blitz_pulse(R, T)[0] and HL.blitz_pulse({}, T)[0]
def test_exam():
    def rec(r, n, per=9):
        S = SF.fresh(T)
        for i in range(n): SF.book(S, {"c": "X", "s": 1, "kind": "sheriff", "sure": .01, "at": T + i * 7 * 86400 // per, "in": 1., "stake": 1.}, r + (.02 if i % 2 else -.02), 0., (1., T, "target"), T)
        return S
    assert rec(.01, 120)["status"] == "passed" and rec(-.01, 120)["status"] == "retired" and rec(.01, 59)["status"] == "running" and rec(.01, 60, 30)["status"] == "running"
def test_it_can_touch_nothing_that_trades():
    src = inspect.getsource(SF); assert not any(x in src for x in ("BINANCE", "RM_RELAY", "RM_OWN", "realcopy", "api_key", "X-MBX", "from .", "place_order", "origin/state", "/state/"))
def test_view_and_health():
    S = start(); S["ats"] = [T]; V = SF.view(S); json.dumps(V); assert V["open"][0]["c"] == "C1" and SF.health({"sheriff": V}, T + 60)[0] and not SF.health({"sheriff": V}, T + 9000)[0] and not SF.health({})[0]
