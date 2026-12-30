"""Squeeze engine: signals, live paper fills, judge, hand-over. Synthetic data only."""
import json, os, re, time
import numpy as np, pandas as pd, pytest
from rm import impulse as I, impulse_live as L, impulse_auto as A, config as C

T0 = 1_800_000_000 // 86400 * 86400
B = 300; N = 4 * 288; E = 3 * 288
QUIET = dict(log=lambda *a: None)

def market(side=1, tb=0.60, imb=0.3, liq=60_000.0, other=0.0, move=0.006, exhaust=False, n=N):
    """one coin; a liquidation burst in the 6 bars ending at E. side +1 = shorts liquidated (price up), -1 = longs liquidated"""
    t = T0 + B * np.arange(n); ret = np.where(np.arange(n) % 2 == 0, 0.0002, -0.0002); ret[E - 5:E + 1] = side * move
    c = 100 * np.cumprod(1 + ret); o = np.r_[100, c[:-1]]; v = np.full(n, 100.0); tbv = np.full(n, 50.0); tbv[E - 5:E + 1] = 100 * (tb if side > 0 else 1 - tb)
    book = np.zeros(n); book[E - 2:E + 1] = side * imb; big = np.zeros(n); big[E - 5:E + 1] = liq; small = np.zeros(n); small[E - 5:E + 1] = other
    if exhaust: tbv[E + 1:E + 13] = 100 * (0.40 if side > 0 else 0.60); book[E + 1:E + 13] = -side * 0.3
    K = {"AAA": {"t": t, "o": o, "h": np.maximum(o, c), "l": np.minimum(o, c), "c": c, "v": v, "tb": tbv}}
    lq = pd.DataFrame({"coin": "AAA", "t": t, "liqL": small if side > 0 else big, "liqS": big if side > 0 else small})
    return K, lq, pd.DataFrame({"coin": "AAA", "t": t, "imb": book})

def fire(variant="BASE", born=E - 100, upto=E + 60, cut=None, **kw):
    K, lq, bk = market(**kw); lq = lq if cut is None else lq[lq.t >= T0 + B * cut]; v = I.VARIANTS[variant]
    return I.scan(I.features(K, lq, bk, T0 + B * upto, v["n"]), K, {}, T0 + B * born, xmin=v["xmin"])
names = lambda out: {o["trigger"] for o in out}

# ── signals ──
def test_registered_arms():
    tiers = [a["tier"] for a in I.ARMS.values()]; assert [tiers.count(k) for k in ("base", "challenger", "physics", "gen2")] == [12, 78, 46, 16] and sum(A.SHARE.values()) == pytest.approx(.45) and I.MARGIN == .30 and I.LEVS == (20, 15)
    assert all(re.fullmatch(r"[A-Za-z0-9_.:\-]{1,60}", "impulse:" + A.card(a)) for a in I.ARMS)          # the Approve button's recorder accepts every name
@pytest.mark.parametrize("side,name", [(1, "SQZ_LONG"), (-1, "FLUSH_SHORT")])
def test_ride_fires_at_the_bar_close(side, name):
    out = fire(side=side); assert names(out) == {name} and len(out) == 1 and out[0]["te"] % B == 0 and out[0]["te"] <= T0 + B * (E + 1)
@pytest.mark.parametrize("kw", [dict(liq=10_000.0), dict(other=20_000.0), dict(tb=0.50), dict(imb=-0.3), dict(move=-0.002)])
def test_ride_does_not_fire(kw): assert "SQZ_LONG" not in names(fire(**kw))
@pytest.mark.parametrize("side,name", [(1, "SNAP_SHORT"), (-1, "BOUNCE_LONG")])
def test_exhaustion_once(side, name): assert [o["trigger"] for o in fire(side=side, exhaust=True)].count(name) == 1
def test_exhaustion_needs_two_percent(): assert "SNAP_SHORT" not in names(fire(move=0.002, exhaust=True))
def test_needs_48h(): assert not fire(cut=E - 400, born=0)
def test_nothing_before_born(): assert not fire(born=E + 20)
def test_no_look_ahead():
    a = fire(upto=E); b = fire(upto=E + 60); assert a and a == [o for o in b if o["te"] <= T0 + B * (E + 1)]
def test_variants(): assert names(fire("W15")) == {"SQZ_LONG"} and names(fire("X6")) == {"SQZ_LONG"}

# ── live fills ──
NOW = T0 + 40 * 86400 + 45
class Ctx:
    def __init__(s, v=None): s.v = v
    def check(s, k, c): return s.v
def st(): return L.prepare({}, NOW - 9999)
def order(tr="SQZ_LONG", coin="AAA", late=45, variant="BASE"): return {"trigger": tr, "variant": variant, "coin": coin, "te": NOW - late, "m": {"x": 12.0}}
def put(S, o=None, ctx=None, q=(100.0, 0.0003, False, "X"), sig=0.004, now=NOW): return L.handle(S, [o or order()], now, {"AAA": q, "BBB": q, "CCC": q, "DDD": q}, ctx or Ctx(), lambda c: sig, "up-calm")
def bars(rows, start=None):
    s = int(NOW // 60 + 1) * 60 if start is None else start; return np.array([[s + 60 * i, o, h, l, c, 1, 1] for i, (o, h, l, c) in enumerate(rows)], float)
only = lambda S, a: next(p for p in S["open"] if p["arm"] == a)

def test_enters_at_the_live_price_with_spread():
    S = st(); assert put(S) == 6                                                    # MICRO, MID, RUNNER + MICRO04, MICRO10, RUNFIX; combos lack inputs
    p = only(S, "SQZ_LONG|BASE|MICRO"); assert p["entry"] == pytest.approx(100 * 1.0005) and p["t"] == NOW and p["next"] > NOW and p["margin"] == {"20": 150.0, "15": 150.0}
    assert S["arms"]["SQZ_LONG|CBGAP|MID"]["noInput"] == 1 and S["signals"][0]["lag"] == 45
    S = st(); put(S, order("FLUSH_SHORT")); assert only(S, "FLUSH_SHORT|BASE|MID")["entry"] == pytest.approx(100 * 0.9995)
@pytest.mark.parametrize("kw,why", [(dict(o=order(late=900)), "missed"), (dict(q=(100, .0003, True, "X")), "spread"), (dict(sig=None), "history"), (dict(o=order(coin="ZZZ")), "no live price")])
def test_no_entry(kw, why):
    S = st(); assert put(S, **kw) == 0 and why in S["signals"][0]["why"] and not S["open"]
def test_combo_and_variant_routing():
    S = st(); assert put(S, ctx=Ctx(True)) == 17 and put(st(), ctx=Ctx(False)) == 6; S = st(); put(S, order(variant="X6")); assert {p["arm"].split("|")[1] for p in S["open"]} == {"X6"}
def test_three_open_and_one_per_coin():
    S = st(); [put(S, order(coin=c)) for c in ("AAA", "AAA", "BBB", "CCC", "DDD")]; a = "SQZ_LONG|BASE|MID"
    assert sorted(p["coin"] for p in S["open"] if p["arm"] == a) == ["AAA", "BBB", "CCC"] and S["arms"][a]["skipped"] == 1
def test_stop_wins_the_tie_and_the_money():
    S = st(); put(S); a = "SQZ_LONG|BASE|MICRO"; p = only(S, a); assert p["stop"] == pytest.approx(.006)
    px, t, how = L.walk(p, bars([(100, 101, 99, 100)])); assert how == "stop" and px == pytest.approx(p["entry"] * .994)
    L.close(S, p, px, t, how, 0.0); r = -.006 - C.FEE_TAKER * 2 - .0003 - L.DELAY; x = S["arms"][a]
    assert S["closed"][-1]["r"] == pytest.approx(r, abs=1e-6) and x["lev"]["20"]["eq"] == pytest.approx(500 + 150 * 20 * r) and x["lev"]["15"]["eq"] == pytest.approx(500 + 150 * 15 * r)
def test_target_and_gap_stop():
    S = st(); put(S); p = only(S, "SQZ_LONG|BASE|MICRO"); px, _, how = L.walk(p, bars([(100, 100.7, 99.9, 100.5)])); assert how == "target" and px == pytest.approx(p["entry"] * 1.006)
    p = only(S, "SQZ_LONG|BASE|MID"); px, _, how = L.walk(p, bars([(95, 95.2, 94, 95)])); assert how == "stop" and px == 95
def test_ratchet_and_fixed_twin():
    S = st(); put(S); up = [(100, 102.1, 99.9, 102)] * 5 + [(102, 102.1, 101.9, 102)] * 5 + [(102, 102, 100.5, 100.6)]; s = (NOW // 300 + 1) * 300
    p = only(S, "SQZ_LONG|BASE|RUNNER"); p["next"] = s; px, _, how = L.walk(p, bars(up, s)); assert how == "ratchet" and px == pytest.approx(p["entry"] * (1 + .5 * p["best"]))
    q = only(S, "SQZ_LONG|BASE|RUNFIX"); q["next"] = s; assert L.walk(q, bars(up, s)) is None
def test_time_limit_and_replay_once():
    S = st(); put(S); p = only(S, "SQZ_LONG|BASE|MICRO"); M = bars([(100, 100.1, 99.9, 100)] * 200); x = L.walk(p, M); assert x[2] == "time" and 0 <= x[1] - p["end"] < 60
    p = only(S, "SQZ_LONG|BASE|MID"); L.walk(p, M); n = p["next"]; assert L.walk(p, M) is None and p["next"] == n
def test_no_price_before_entry_is_used():
    S = st(); put(S); p = only(S, "SQZ_LONG|BASE|MICRO"); early = bars([(100, 120, 50, 100)], start=int(NOW // 60) * 60); assert L.walk(p, early) is None
def test_marked_fall():
    S = st(); put(S); only(S, "SQZ_LONG|BASE|MID")["mark"] = 99.0; L.mark(S); x = S["arms"]["SQZ_LONG|BASE|MID"]["lev"]["20"]; assert x["eq"] == 500 and x["mtm"] < 480 and x["dd"] > .04

# ── context ──
def test_context_open_interest_and_basis():
    rows = [{"t": NOW - 3600, "coin": "AAA", "oi_okx": 100., "oi_gate": 100., "oi_hl": np.nan, "bs_okx": .001, "bs_gate": .001, "bs_hl": np.nan}, {"t": NOW - 30, "coin": "AAA", "oi_okx": 97., "oi_gate": 97., "oi_hl": 900., "bs_okx": -.001, "bs_gate": -.002, "bs_hl": np.nan}]
    X = L.Context(NOW, pd.DataFrame(rows)); assert X.oi_change("AAA") == pytest.approx(-.03) and X.check("OIOUT_S", "AAA") is True and X.check("PERPLOW", "AAA") is True and X.check("PERPHIGH", "AAA") is False
    assert X.check("OIOUT_L", "BBB") is None and L.Context(NOW, pd.DataFrame()).check("PERPLOW", "AAA") is None
def test_context_tables(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); (tmp_path / "collect").mkdir(); X = L.Context(NOW, pd.DataFrame()); assert X.check("SKEWUP", "AAA") is None and X.gap_wider("AAA") is None
    pd.DataFrame({"t": [NOW - 25 * 3600, NOW - 3600], "cur": "BTC", "rr25_7": [-.1, -.05]}).to_parquet(tmp_path / "collect/deribit_opt.parquet"); pd.DataFrame({"t": [NOW - 7 * 3600, NOW - 3600], "coin": "AAA", "disp": [1., 2.]}).to_parquet(tmp_path / "collect/fund_disp.parquet")
    X = L.Context(NOW, pd.DataFrame()); assert X.check("SKEWUP", "AAA") is True and X.gap_wider("AAA") is True and X.gap_wider("BBB") is None

# ── referee ──
def fill(S, a, rs, days=30, how="target"):
    x = S["arms"][a]
    for i, r in enumerate(rs):
        t = T0 + int(i * days * 86400 / len(rs)); p = {"arm": a, "coin": "AAA", "sd": 1, "sid": i, "t": t, "entry": 100.0, "half": 0.0, "stop": .006, "mae": -.002, "mfe": .004, "tMae": t + 60, "regime": "up-calm", "margin": {L_: .3 * v["eq"] for L_, v in x["lev"].items()}}
        S["open"].append(p); cost = C.FEE_TAKER * 2 + L.DELAY; L.close(S, p, 100 * (1 + r + cost), t + 600, "stop" if r < 0 else "time", 0.0)
def test_three_lucky_weeks_do_not_pass():
    assert A.block_p({"1": [.01, 10], "2": [.02, 10], "3": [.012, 10]}) > .005                                     # the first draft would have said p = 0
def test_pass_makes_a_card(tmp_path, monkeypatch):
    S = st(); a = "SQZ_LONG|BASE|MICRO"; g = np.random.default_rng(1); fill(S, a, .004 + .003 * g.standard_normal(60)); A.referee(S, NOW, **QUIET); x = S["arms"][a]
    assert x["status"] == "passed" and x["looks"][-1]["pCorr"] >= x["looks"][-1]["pLook"] * 12 and x["passed"]["weeks"] >= 3
    from rm import challengers as CH, report as RP, truth as TR, decisions as D
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path / "s")); L.save_state({**S, "at": NOW}, str(tmp_path)); dec = [({}, {})]; monkeypatch.setattr(CH, "_owner_decisions", lambda: dec[0]); R = {"impulse": {"born": 1, "accounts": {}}}
    go = lambda: A.hourly(R, "2026-12-23 00:00", d=str(tmp_path), **QUIET); go(); key = "impulse:SQZ_LONG.BASE.MICRO"
    assert [c["key"] for c in RP.needs(R)] == [key] == TR.expected({"referee": R})["needs"] and D.READERS["impulse"] == "impulsePending" and R["impulse"]["archived"] == 60; go(); assert R["impulse"]["archived"] == 60
    at = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); dec[0] = ({key: at}, {}); go(); assert not RP.needs(R) and R["approvalLog"][-1]["outcome"].startswith("approved, waiting") and "chal" not in R and "real" not in R
    dec[0] = ({}, {key: at}); go(); assert not R["impulsePending"]
def test_no_edge_does_not_pass():
    g = np.random.default_rng(3); hits = 0
    for k in range(20):
        S = st(); fill(S, "SQZ_LONG|BASE|MICRO", .003 * g.standard_normal(90)); A.referee(S, NOW, **QUIET); hits += S["arms"]["SQZ_LONG|BASE|MICRO"]["status"] == "passed"
    assert hits == 0
def test_loser_retires_with_reason_and_stops():
    S = st(); a = "SQZ_LONG|BASE|MICRO"; fill(S, a, -.003 + .002 * np.random.default_rng(2).standard_normal(30)); A.referee(S, NOW, **QUIET); x = S["arms"][a]
    assert x["status"] == "retired" and "after costs" in x["retired"]["why"] and "worst market" in x["retired"]["why"]; put(S); assert a not in {p["arm"] for p in S["open"]}
def test_judged_only_every_30():
    S = st(); fill(S, "SQZ_LONG|BASE|MID", [.001] * 29); assert A.referee(S, NOW, **QUIET) == []; fill(S, "SQZ_LONG|BASE|MID", [.002]); assert A.referee(S, NOW, **QUIET) and A.referee(S, NOW, **QUIET) == []

# ── glue ──
def test_state_round_trip_and_broken_file(tmp_path):
    S = st(); put(S); L.save_state(S, str(tmp_path)); assert L.load_state(str(tmp_path)) == json.loads(json.dumps(S)); (tmp_path / "state.json.gz").write_bytes(b"x")
    with pytest.raises(Exception): L.load_state(str(tmp_path))
def test_hand_over_view_page_health(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); A.hand_over({"regimeNow": "up-calm"}, [{"coin": "AAA", "side": "long", "t": 1}], now=5); assert json.load(open(tmp_path / "collect/impulse_in.json"))["regime"] == "up-calm"
    S = st(); put(S); S.update(at=NOW, lastBar=NOW - 400); v = json.loads(json.dumps(A.view(S))); assert v["openN"] == 6 and len([r for r in v["rows"] if r["tier"] != "gen2"]) == 6 and len(v["rows"]) == 22 and v["signals"][0]["entered"] == 6
    R = {"impulse": {"v": 2, "view": v}}; assert A.health(R, NOW + 60)[0] and not A.health(R, NOW + 7200)[0] and not A.health({}, NOW)[0]; p = A.page(R); json.dumps(p); assert not any(f["ok"] for f in p["feeds"])
def test_lane_is_isolated_from_real_money():
    src = open(L.__file__).read() + open(A.__file__).read(); assert "realcopy" not in src and "BINANCE" not in src and "memory.json" not in src
    y = open(os.path.join(os.path.dirname(os.path.dirname(L.__file__)), ".github/workflows/fast.yml")).read(); job = y[y.index("\n  impulse:"):]; job = job[:job.index("\n  inventions:")] if "\n  inventions:" in job else job; assert "BINANCE" not in job and "origin/state" not in job and "heads/state" not in job

# ── Dec 23: growth speed and first passage ──
def test_growth_per_hour():
    S = st(); a = "SQZ_LONG|BASE|MICRO"; fill(S, a, [.01, -.005]); x = S["arms"][a]; x["born"] = NOW - 36000; g = A.speed(x, NOW)
    for lev in (20, 15): assert g[str(lev)] == pytest.approx(100 * (np.log(1 + .3 * lev * .01) + np.log(1 - .3 * lev * .005)) / 10, abs=1e-3)
def test_first_passage_counts_an_entry_once_and_has_the_right_break_even():
    S = st(); put(S); hs = (0.6, 0.9)
    for a in ("SQZ_LONG|BASE|MICRO", "SQZ_LONG|BASE|RUNNER"):
        p = only(S, a); p["hs"] = list(hs); L.close(S, p, p["entry"] * 1.006, NOW + 600, "target", 0.0)
        L.passage(S, p, a.split("|")[2], NOW + 600, "target")                      # the same entry again, as another arm would report it
    assert list(S["fpt"]) == ["MICRO|LONG|trending"]; x = A.passage_table(S)[0]; loss, win = .006 + 2 * C.FEE_TAKER + .0003 + L.DELAY, .006 - C.FEE_TAKER - C.FEE_MAKER
    assert x["n"] == 1 and x["hit"] == 100 and x["walk"] == 50 and x["be"] == pytest.approx(100 * loss / (loss + win), abs=.1) and x["min"] == 10
    be = loss / (loss + win); assert be * win - (1 - be) * loss == pytest.approx(0)
def test_router_opens_the_right_exits():
    class T(Ctx):
        tape = {"AAA": (0.62, 0.9)}
        def check(s, k, c): return L.Context.check(s, k, c) if k in I.ROUTES else None
    S = st(); put(S, ctx=T()); got = {p["arm"] for p in S["open"]}; assert {"SQZ_LONG|HTREND|MID", "SQZ_LONG|HTREND|RUNNER"} <= got and only(S, "SQZ_LONG|HTREND|MID")["hs"] == [.62, .9]
    S = st(); put(S, order("BOUNCE_LONG"), ctx=T()); assert not any("HFADE" in p["arm"] for p in S["open"])

def test_full_accounts_say_so_and_slots_have_no_alphabet():
    coins = ["AAA", "BBB", "CCC", "DDD"]; q = {c: (100.0, .0003, False, "X") for c in coins}; first = set()
    for k in range(12):
        S = st(); L.handle(S, [{"trigger": "COOL_LONG", "variant": "BASE", "coin": c, "te": NOW - 45 - k, "m": {}} for c in coins], NOW, q, Ctx(), lambda c: .004, "up-calm"); left = [s for s in S["signals"] if not s["entered"]]
        assert len(left) == 1 and "no room" in left[0]["why"]; first.add(left[0]["coin"])
    assert len(first) > 1
