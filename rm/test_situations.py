"""The learning record: nothing from the future, nothing guessed, nothing lost, nothing found in noise. Synthetic data only"""
import gzip, json, math, os, random, re, subprocess
import pytest
from rm import situations as Z
M, H, DAY = 60, 3600, 86400; T = 1_798_416_300; h0, d0 = T // H * H, T // DAY * DAY
def walk(a, n, step, p=100., seed=1, sd=.002):
    r = random.Random(seed); out = []
    for i in range(n): o = p; p *= math.exp(r.gauss(0, sd)); out.append([a + i * step, o, max(o, p) * 1.0005, min(o, p) * .9995, p, 10., 10. * p])
    return out
m1, h1, d1 = walk(T - 250 * M, 300, M), walk(h0 - 180 * H, 182, H, seed=2), walk(d0 - 61 * DAY, 62, DAY, seed=3)
K = [[x[0], x[1], x[2], x[3], x[4], 1000., 600.] for x in walk(h0 - 96 * H, 98, H, seed=4)]; P5 = [[t, 1e6 + i, 1.5, 1.2, 2.0, 1.1] for i, t in enumerate(range(T - 83 * H, T + 1200, 300))]
SP = [[h0 + (i - 26) * H, 100., 40.] for i in range(28)]; S1 = [[T - 1800 + i * M, 10., 7.] for i in range(60)]

def test_every_condition_has_a_plain_name_once_and_is_shown():
    assert len(Z.NAMES) == len(set(Z.NAMES)) == len(Z.PLAIN) == 119 and set(Z.NAMES) == set(Z.PLAIN) and len(set(Z.PLAIN.values())) == 119
def test_nothing_after_the_signal_changes_a_reading():
    a = Z.from_price(m1, h1, d1, T); spoil = lambda B, s: [b if b[0] + s <= T else [b[0], 9e9, 9e9, 1e-9, 9e9, 9e9, 9e9] for b in B]; assert a == Z.from_price(spoil(m1, M), spoil(h1, H), spoil(d1, DAY), T) and a[0] == [b for b in m1 if b[0] + M <= T][-1][4]
    f = Z.from_flow(K, P5, SP, T, 100., S1); assert Z.from_flow(K, [p if p[0] < T else [*p[:5], 9.] for p in P5], SP, T, 100.)["taker30"] == f["taker30"]; assert f == Z.from_flow(spoil(K, H), [p if p[0] <= T else [p[0], 9e9, 9., 9., 9., 9.] for p in P5], [s if s[0] + H <= T else [s[0], 9e9, 0.] for s in SP], T, 100., [s if s[0] < T else [s[0], 9e9, 0.] for s in S1])
    n = {k for k in a[1]} | set(f); assert not n - set(Z.NAMES) and {"rsi", "macd", "bbz", "adx", "ema", "tr50", "don20", "high30", "r168", "streak", "wild_ratio"} <= {k for k, v in a[1].items() if Z.ok(v)}
    assert f["take24"] == pytest.approx(.6) and f["spot_take24"] == pytest.approx(.4) and f["spot_take30"] == pytest.approx(.7) and f["crowd"] == pytest.approx(math.log(1.5)) and f["crowd24"] == 0 and f["big_crowd"] == pytest.approx(math.log(2 / 1.5)) and f["taker3"] == pytest.approx(math.log(1.1))
def test_known_values():
    up = [[i * H, 100 + i, 101 + i, 99.5 + i, 101 + i, 1, 1] for i in range(80)]; assert Z.rsi([b[4] for b in up]) == 100 and Z.adx(up) > 90 and Z.rsi([100.] * 80) == 50
    alt = [100. + (i % 2) for i in range(200)]; assert abs(Z.rsi(alt) - 50) < 5
    px, R = Z.from_price([[T - M * (250 - i), 1, 1, 1, 100. if i < 249 else 110., 1, 1] for i in range(250)], h1, d1, T); assert px == 110 and R["r5"] == R["r60"] == pytest.approx(.1)
def test_a_day_ago_is_exactly_a_day_ago():
    five = [[T // 300 * 300 - i * 300, 1, 1, 1, 80. if (i - 1) * 300 == DAY else 90., 1, 1] for i in range(1, 300)]; px, R = Z.from_price(m1, h1, d1, T // 300 * 300, five); assert R["r24"] == pytest.approx(px / 80 - 1)
def test_missing_or_old_is_null_never_zero():
    px, R = Z.from_price(m1, [], [], T); assert px and "rsi" not in R and R["r168"] is None and "tr50" not in R; assert Z.from_price([b for b in m1 if b[0] < T - 20 * M], h1, d1, T)[0] is None
    f = Z.from_flow([], [], None, T, 100.); assert all(v is None for v in f.values()); old = [p for p in P5 if p[0] < T - 30 * M]; assert Z.from_flow(K, old, SP, T, 100.)["crowd"] is None
    assert "take24" not in Z.from_flow([k for k in K if k[0] < h0 - 5 * H], P5, SP, T, 100.) and Z.from_flow(K, P5, SP[:-6], T, 100.).get("spot_share") is None
def test_order_book_only_as_far_as_it_reaches():
    fine = {"bids": [[99.95 - .01 * i, 10] for i in range(30)], "asks": [[100.05 + .01 * i, 10] for i in range(30)]}; wide = {"bids": [[99.9 - .1 * i, 30] for i in range(40)], "asks": [[100.1 + .1 * i, 10] for i in range(40)]}
    a = Z.from_book(fine); assert a["spread"] == pytest.approx(.001) and abs(a["book02"]) < .01 and "book1" not in a; assert "spread" not in Z.from_book(None, wide); b = Z.from_book(fine, None, wide); assert b["book1"] == pytest.approx(.5, abs=.02) and b["book02"] == a["book02"] and b["depth1"] > 0; assert Z.from_book({}, None) == {}

class Tab(Z.Slow):
    def __init__(self, **k):
        import pandas as pd
        super().__init__("none"); self.c.update({n: pd.DataFrame(v) for n, v in k.items()})
def slow():
    return Tab(stables_mints=dict(t=[h0 - 5 * H, h0 - H, h0], coin=["usdt"] * 3, chain=["tron"] * 3, minted_usd=[1e9, 5e8, 7e9], burned_usd=[0., 1e8, 0.], net_usd=[1e9, 4e8, 7e9]), stables_daily=dict(t=[d0 - k * DAY for k in range(40)], usdt_all=[100. - k for k in range(40)], usdc_all=[50.] * 40, tot_all=[200.] * 40),
        deribit_opt=dict(t=[h0 - k * H for k in range(40)], cur=["BTC"] * 40, atm7=[.5] * 40, rr25_7=[.01 * k for k in range(40)], pcoi=[.8] * 40, gex=[1.] * 40), macro5=dict(t=[T - 60 * H], coin=["DXY"], c=[106.]), hl_whales=dict(t=[h0 - H], coin=["kPEPE"], wLong=[3e6], wShort=[1e6]), events=dict(t=[T + 5 * H, T - 7 * H, T + H], kind=["cpi", "fomc", "claims"]), rec_liq=dict(t=[h0 - k * H for k in range(1, 170)], coin=["A"] * 169, liqL=[2400.] * 169, liqS=[0.] * 169))
def test_slow_tables_known_only_once_published():
    W = slow(); W.c["covered"] = {"usdt_eth": T - 600, "usdt_tron": T - 600}; W.c["regime"] = (T - H, "down-calm"); W.c["weather"] = {"at": T - H, "coins": {"1000PEPE": [3.1, .7]}}; R, A = Z.from_slow(W, "1000PEPE", T)
    assert R["usdt_mint24"] == 1.5e9 and R["usdt_burn24"] == 1e8                                     # the running hour (7 billion) is not finished
    assert R["whale_long"] == .75 and R["dollar1"] is None and R["big_news_in"] == 5 and R["big_news_ago"] == 7 and (R["calm"], R["falling"]) == (1., 1.) and R["forecast"] == 3.1 and R["usdc_net24"] is None and R["cb_prem"] is None
    k = 0 if T >= d0 + 12 * H else 1; assert R["usdt_sup7"] == pytest.approx((100 - k) / (100 - k - 7) - 1); assert R["opt_skew"] == pytest.approx(.01 if T - h0 < Z.SNAP else 0.) and R["opt_skew_chg"] == pytest.approx(-.24)
    W.c["covered"] = {"usdt_eth": T - 9 * H, "usdt_tron": T}; assert Z.from_slow(W, "X", T)[0]["usdt_mint24"] is None and Z.from_slow(Z.Slow("nowhere"), "BTC", T)[0]["usdt_px"] is None
def test_bursts_against_their_normal():
    W = slow(); lv = Z.live_from(W, T); assert lv == min((T - 100 * M) // H * H, h0 - H); t5 = T // 300 * 300; rows = [{"t": t5 - M * k, "c": c, "long": a, "short": b} for k in range(1, 25) for c, a, b in (("A", 9000., 10.), ("NEW", 0., 6000.), ("SMALL", 900., 0.))]
    L = Z.liquidations(W, rows, t5, h0 - 2 * H); assert L["enough"] and L["normal"]["A"] == (1200., 0.); S = Z.fresh(T); Z.from_bursts(S, L["live"], L["normal"], t5, lambda c: True); assert {q["c"]: q["m"]["BURST"]["flushed"] for q in S["queue"].values()} == {"A": -1, "NEW": 1}
    S["queue"] = {}; Z.from_bursts(S, L["live"], L["normal"], t5 + 300, lambda c: True); assert not S["queue"]; Z.from_bursts(Z.fresh(T), L["live"], L["normal"], t5, lambda c: False)
def test_no_signal_of_the_lab_is_missed_or_taken_twice():
    S = Z.fresh(T); x = lambda i, c="OP", tr="FUEL_LONG", v="BASE", age=60: {"sid": i, "coin": c, "t": T - age, "trigger": tr, "variant": v, "m": {"above": 1., "why": "x"}, "entered": 1}
    Z.from_lab(S, [x(7), x(8, tr="SQZ_LONG"), x(9, "BNB", "FUEL_SHORT"), x(10, "BNB")], T); assert len(S["queue"]) == 2 and S["sid"] == 10 and S["lost"] == 0; q = S["queue"][f"OP|{T - 60}"]; assert q["side"] == 1 and q["sids"] == [7, 8] and q["m"]["FUEL_LONG"] == {"above": 1.} and q["taken"] == 2; assert S["queue"][f"BNB|{T - 60}"]["side"] == 0
    S["queue"] = {}; Z.from_lab(S, [x(10, "BNB"), x(11)], T); assert len(S["queue"]) == 1; Z.from_lab(S, [x(15)], T); assert S["lost"] == 3
def test_jumps_once_and_lot_ten_an_hour():
    S = Z.fresh(T); log = [[T - 300, "PIXEL", .1], [T - 9 * H, "OLD", .2]]; [Z.from_jumps(S, log, T, lambda c: True) for _ in range(2)]; assert [q["c"] for q in S["queue"].values()] == ["PIXEL"] and len(S["seen"]) == 1
    tk = [{"symbol": f"C{i}USDT", "usdtVolume": "2000000", "change24h": ".01"} for i in range(50)] + [{"symbol": "TSLAUSDT", "usdtVolume": "9e9"}]; S = Z.fresh(T); rwa = {f"C{i}": 0 for i in range(50)} | {"TSLA": 1}; [Z.from_lot(S, tk, rwa, T, h0) for _ in range(2)]; assert len(S["queue"]) == 10 and "TSLA" not in str(S["queue"])

def test_what_happened_next():
    five = [[T + i * 300, 100, 100 + (5 if i == 3 else 1), 100 - (7 if i == 100 else 1), 100 + (i + 1) / 288, 1, 1] for i in range(288)]; hrs = [[T // H * H + DAY + i * H, 101, 103 if i == 20 else 101, 101, 102, 1, 1] for i in range(49)]
    r = Z.path(100., T, five, hrs); assert r["r5"] == pytest.approx(1 / 288 / 100, rel=1e-3) and r["r1440"] == pytest.approx(.01) and r["up1"] == .05 and r["dn4"] == -.01 and r["dn24"] == -.07 and r["r4320"] == .02 and r["up72"] == .05 and r["dn72"] == -.07
    assert "r1440" not in Z.path(100., T, five[:200]) and Z.path(100., T, []) == {}
def test_results_come_in_three_visits_and_a_silent_exchange_is_asked_again():
    S = Z.fresh(T); S["ten"] = [[T + i * 300] + [100. * (1 + .001 * i)] * 10 for i in range(0, 900)]; S["wait"] = [{"id": f"OP|{T}", "b": "OP", "t": T, "px": 100., "n": 0, "r": {}}]
    ask = lambda b, g, a, e: [[u, 100, 101, 99, 100.5, 1, 1] for u in range(int(a) // Z.STEP[g] * Z.STEP[g] + (0 if g == "1H" else a % 300), int(e), Z.STEP[g])]
    assert Z.settle(S, T + 3 * H, 9e18, ask) == [] and Z.settle(S, T + 4 * H + 400, 9e18, lambda *a: []) == [] and S["wait"][0]["miss"] == 1 and Z.settle(S, T + 4 * H + 500, 9e18, ask) == []
    a = Z.settle(S, T + 5 * H, 9e18, ask); assert a[0]["n"] == 1 and a[0]["r"]["r240"] == .005 and a[0]["r"]["b240"] == pytest.approx(.048, rel=1e-3) and "r1440" not in a[0]["r"]; b = Z.settle(S, T + DAY + H, 9e18, ask); assert b[0]["n"] == 2 and "r1440" in b[0]["r"]
    c = Z.settle(S, T + 3 * DAY + H, 9e18, ask); assert c[0]["n"] == 3 and "r4320" in c[0]["r"] and S["wait"] == []; assert Z.basket(S["ten"], T - 5 * DAY, T) is None
def test_a_coin_that_never_answers_is_given_up_after_six_tries():
    S = Z.fresh(T); S["wait"] = [{"id": f"X|{T}", "b": "X", "t": T, "px": 1., "n": 0, "r": {}}]; now = T + 5 * H
    for _ in range(40): Z.settle(S, now, 9e18, lambda *a: []); now += 3 * H
    assert S["wait"] == []

def world(tmp, monkeypatch, n=260):
    names = ["BTC", "ETH", *Z.TEN, "OP", "PEPE"] + [f"C{i}" for i in range(n)]; tk = [{"symbol": f"{c}USDT", "bidPr": "100", "askPr": "100.02", "usdtVolume": "5e6", "fundingRate": "0.0001", "indexPrice": "100", "markPrice": "100.1", "change24h": ".02"} for c in dict.fromkeys(names)]
    def fetch(path, **q):
        if path == "contracts": return [{"symbol": x["symbol"], "isRwa": "NO", "fundInterval": "8"} for x in tk]
        if path == "tickers": return tk
        if path == "merge-depth": return {"bids": [[99.9 - .1 * i, 5] for i in range(60)], "asks": [[100.1 + .1 * i, 5] for i in range(60)]}
        if path == "history-fund-rate": return [{"fundingTime": str((T - 7 * H) * 1000), "fundingRate": ".0002"}]
    ask = lambda b, g, a, e: [x for x in {"1m": m1, "1H": h1, "1Dutc": d1, "5m": []}[g] if a <= x[0] < e]
    go = lambda S, now, lab=lambda: [], rec=lambda s: [{"t": T - M * k, "c": "BTC", "long": 1., "short": 1.} for k in range(1, 9)], **k: Z.run(S, now, str(tmp), k.pop("slow", slow()), lab, lambda: [], rec, 9e18, fetch, k.pop("feed", lambda c, *a: {x: {"k": K, "m": P5} for x in c}), lambda: now, ask, lambda c, t, g="1h": SP if g == "1h" else S1, lambda: [(d0 - 7 * DAY, 30.), (d0, 20.)])
    return go
SIG = lambda: [{"sid": 1, "coin": "1000PEPE", "t": T, "trigger": "SQZ_LONG", "variant": "BASE", "m": {"x": 12.}, "entered": 0}]
def test_one_full_round(tmp_path, monkeypatch):
    go = world(tmp_path, monkeypatch); S, new, done = go({}, T + 90, SIG); r = next(x for x in new if x["c"] == "1000PEPE"); assert len(new) == 11 and r["b"] == "PEPE" and r["f"]["side"] == 1 and r["late"] == 90 and set(r["f"]) == set(Z.NAMES) and not S["errors"].get("squeeze lab") and S["n"] == 11 and not S["queue"]
    empty = {n for n in Z.NAMES if r["f"][n] is None}; assert empty <= {"share30", "dollar1", "dollar24", "fund_gap", "fund_lead", "usdt_px", "cb_prem", "cb_prem_chg", "btc_dom", "btc_dom_chg", "eth_dom", "mcap24", "forecast", "forecast_ratio", "calm", "falling", "whale_long", "whale_usd", "usdt_mint24", "usdt_burn24", "usdt_net7", "usdc_net24", "usdc_net7", "x"}, empty
    assert r["f"]["fund24"] == .0002 and r["f"]["next_fund"] == pytest.approx((8 * H - T % (8 * H)) / 60) and r["f"]["fear7"] == -10 and r["f"]["basis"] == pytest.approx(.001) and r["f"]["mid24"] == pytest.approx(.02); V = Z.view(S); json.dumps(V); assert V["n"] == 11 and sum(len(g) for g in V["groups"].values()) == 119
    f = os.path.join(tmp_path, f"rows-{Z.day(T)}.jsonl.gz"); assert len(Z.read(f)) == 11; S, new, _ = go(S, T + 390, SIG); assert not new and len(Z.read(f)) == 11 and len(S["wait"]) == 11
def test_a_thousand_coins_in_one_contract_and_no_mood_from_later(tmp_path, monkeypatch):
    k = [[*[v * 1000 for v in x[:0]], x[0], *[v * 1000 for v in x[1:5]], *x[5:]] for x in walk(h0 - 96 * H, 98, H, p=100., seed=4, sd=1e-6)]; flat = [[t, 1e6, 1.5, 1.2, 2., 1.1] for t in range(T - 83 * H, T + 1200, 300)]; W = slow(); W.c["regime"] = (T + 60, "down-calm")
    S, new, _ = world(tmp_path, monkeypatch)({}, T + 90, SIG, feed=lambda c, *a: {x: {"k": k, "m": flat} for x in c}, slow=W); r = next(x for x in new if x["c"] == "1000PEPE")["f"]; assert abs(r["oi1"]) < .5 and abs(r["oi24"]) < .5 and r["calm"] is None
def test_a_dead_recorder_gives_null_not_zero(tmp_path, monkeypatch):
    go = world(tmp_path, monkeypatch)
    def dead(s): raise RuntimeError("no")
    for rec in (dead, lambda s: []): S, new, _ = go({}, T + 90, SIG, rec); assert S["errors"]["recorder"] and all(r["f"][n] is None for r in new for n in ("liqL30", "liqS24", "mkt_liqL1", "usd30", "x"))
def test_one_dead_source_does_not_stop_the_others(tmp_path, monkeypatch):
    go = world(tmp_path, monkeypatch)
    def boom(*a, **k): raise RuntimeError("no")
    S, new, _ = go({}, T + 90, SIG, feed=boom, slow=Z.Slow("nowhere")); r = new[0]["f"]; assert S["errors"]["positions"] and S["errors"]["tables"] and r["crowd"] is None and r["rsi"] is not None and r["book1"] is not None; S, new, _ = go({}, T + 90, boom); assert S["errors"]["squeeze lab"] and len(new) == 10
def test_late_signals_get_no_order_book(tmp_path, monkeypatch):
    S, new, _ = world(tmp_path, monkeypatch)({}, T + 20 * M, SIG); r = next(x for x in new if x["c"] == "1000PEPE"); assert r["f"]["book1"] is None and r["f"]["fund"] is None and r["f"]["ups"] is None and r["f"]["rsi"] is not None

def rows(days, effect, seed=0, per=20, start=20000, name="crowd"):
    r = random.Random(seed); out = []
    for d in range(start, start + days):
        for i in range(per): x = r.random(); f = {n: r.random() for n in ("rsi", "surge", "oi24", "book1")}; f.update({name: x, "side": 1.}); out.append({"t": d * DAY + i * 600, "kinds": ["SQZ_LONG|BASE"], "f": f, "r": {f"r{h}": r.gauss(effect(d) * (x - .5), .02) for h in (240, 1440)} | {"b240": 0., "b1440": 0.}})
    return out
def through(Zs, a, b, K=None):
    K, seen = K or {}, {}
    for d in range(a, b): K = Z.learn(K, Zs, d); [seen.setdefault((q, k["s"]), d) for q, k in K.items() if k["s"] != "watching"]
    return K, seen
def test_a_lasting_effect_becomes_real_and_only_on_new_days():
    Zs = rows(45, lambda d: .03); K, seen = through(Zs, 20014, 20047); s, r = seen[("ALL|crowd|240", "suspect")], seen[("ALL|crowd|240", "real")]; assert s == 20016 and r >= s + 10 and K["ALL|crowd|240"]["s"] == "real" and K["WIN|crowd|240"]["s"] == "real" and K["ALL|crowd|240"]["sg"] == 1
def test_an_effect_that_dies_never_becomes_real():
    K, seen = through(rows(60, lambda d: .03 if d < 20015 else 0.), 20014, 20061); assert ("ALL|crowd|240", "suspect") in seen and ("ALL|crowd|240", "real") not in seen and K["ALL|crowd|240"]["s"] == "watching"
def test_noise_gives_nothing_real():
    n = 0
    for seed in range(4): n += sum(k[1] == "real" for k in through(rows(50, lambda d: 0., seed), 20014, 20051)[1])
    assert n == 0
def test_yes_no_conditions_are_tested_too_and_found_ones_stay_on_the_page():
    Zs = rows(45, lambda d: 0.)
    for i, z in enumerate(Zs): z["f"]["calm"] = float(i % 4 == 0); z["r"]["r240"] += .03 * z["f"]["calm"]
    K = {}; on = False
    for d in range(20014, 20047):
        K = Z.learn(K, Zs, d); S = Z.fresh(T); S["know"] = K; on = on or K["ALL|calm|240"]["s"] != "watching"; V = Z.view(S)
        if on: assert any(x[0] == "ALL" and x[1] == Z.PLAIN["calm"] and x[2] == 4 and x[3] != "watching" and x[6] is not None for x in V["top"])
    assert on and K["ALL|calm|240"]["s"] == "real"; assert Z.learn(K, Zs, 20047, stop=1) == K
def test_the_record_is_saved_before_the_learning_starts(tmp_path, monkeypatch):
    d, a = tmp_path / "s", tmp_path / "a"; d.mkdir(); a.mkdir(); monkeypatch.setenv("RM_SITUATIONS_STATE", str(d)); monkeypatch.setenv("RM_SITUATIONS_ARCHIVE", str(a)); monkeypatch.setattr("sys.argv", ["x"]); monkeypatch.setattr(Z, "run", lambda S, *x: ({**S, "n": 7}, [], []))
    def killed(*x, **k): raise KeyboardInterrupt
    monkeypatch.setattr(Z, "learn", killed)
    with pytest.raises(KeyboardInterrupt): Z.main()
    S = json.load(gzip.open(d / "state.json.gz", "rt")); assert S["n"] == 7 and S["learnt"] > 0 and not Z.due(str(d), S["learnt"] + 60)
def test_one_wild_day_counts_as_one_day():
    P = [(1, 1., .3)] * 500 + [(1, 0., -.3)] * 500 + [(d, x, 0.) for d in range(2, 20) for x in (0., 1.)]; v = Z.compare(P, 0., 1.); assert v["p"] > .1 and v["days"] == 19; assert Z.compare([(d, 5., .1) for d in range(30)], 5., 5.)["d"] is None

def test_files_grow_by_pieces_and_finished_days_move_only_after_the_archive_has_them(tmp_path):
    a, b = str(tmp_path / "s"), str(tmp_path / "arch"); os.makedirs(b); old, new = Z.day(T - 9 * DAY), Z.day(T); Z.append(a, f"rows-{old}.jsonl.gz", [{"id": "A|1", "t": 1}]); Z.append(a, f"rows-{old}.jsonl.gz", [{"id": "B|1", "t": 1}]); Z.append(a, f"rows-{new}.jsonl.gz", [{"id": "C|1", "t": 1}]); Z.append(a, f"results-{old}.jsonl.gz", [{"id": "A|1", "n": 1, "r": {"r5": 1}}, {"id": "A|1", "n": 2, "r": {"r5": 2}}])
    Z.moved(a, b, T); assert len(os.listdir(a)) == 3; [Z.move(a, b, T) for _ in range(2)]; assert len(Z.read(f"{b}/rows-{old}.jsonl.gz")) == 2; Z.moved(a, b, T); assert os.listdir(a) == [f"rows-{new}.jsonl.gz"]; g = Z.gather(b, a); assert [(z["id"], z["r"]) for z in g] == [("A|1", {"r5": 2})]
    Z.append(a, f"results-{old}.jsonl.gz", [{"id": "B|1", "n": 3, "r": {"r5": 3}}]); Z.move(a, b, T); Z.moved(a, b, T); assert len(Z.gather(b)) == 2
def test_health_says_what_is_wrong():
    S = Z.fresh(T); S["ats"] = [T]; S["n"] = 500; S["filled"] = {n: [400, 500] for n in Z.NAMES}; V = Z.view(S); assert Z.health({"situations": V}, T + 60)[0] and not Z.health({"situations": V}, T + 9000)[0] and not Z.health({}, T)[0]
    S["filled"]["rsi"] = [0, 500]; ok, why = Z.health({"situations": Z.view(S)}, T + 60); assert not ok and "RSI" in why; S["filled"]["rsi"] = [1, 500]; S["lost"] = 40; assert not Z.health({"situations": Z.view(S)}, T + 60)[0]
def test_its_job_can_only_write_its_own_two_branches():
    y = open(os.path.join(os.path.dirname(os.path.dirname(Z.__file__)), ".github/workflows/fast.yml")).read(); job = y[y.index("\n  situations:"):]; job = job[:job.index("\n  situations:") + 1] + re.split(r"\n  [a-z]+:\n", job[1:])[0]; assert "BINANCE" not in job and "timeout-minutes: 4" in job and "continue-on-error: true" in job
    assert set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {"situations", "situations-archive"} and "needs:" not in job
def test_nothing_that_trades_reads_the_record():
    d = os.path.dirname(Z.__file__)
    for f in os.listdir(d):
        if f.endswith(".py") and not f.startswith("test_") and f not in ("situations.py", "run.py", "health.py", "report.py"): x = open(os.path.join(d, f)).read(); assert not re.search(r"""import situations|rm\.situations|\[["']situations["']\]|get\(["']situations""", x), f
