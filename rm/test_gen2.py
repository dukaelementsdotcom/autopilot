"""Generation 2: what fires, what it may see, the two new exits, what was closed after week 1. Synthetic data only"""
import json, os
import numpy as np, pandas as pd, pytest
from rm import impulse as I, impulse_live as L, impulse_auto as A, impulse_fast as F, gen2 as G
from rm.test_impulse import T0, B, E, NOW, market, bars, Ctx
def world(days=4, drift=0.0, **kw):
    """the burst coin and 11 quiet ones"""
    K, lq, bk = market(**kw); t = K["AAA"]["t"]; n = len(t)
    for j in range(11): c = 50 * np.cumprod(1 + np.where((np.arange(n) + j) % 2 == 0, .0002, -.0002) + drift); K[f"Q{j}"] = {"t": t, "o": c, "h": c, "l": c, "c": c, "v": np.full(n, 100.), "tb": np.full(n, 50.)}
    return K, lq, bk
def fire(upto=E + 60, crowd=None, S=None, born=E - 100, w=None, **kw): K, lq, bk = w or world(**kw); u = T0 + B * upto; return G.orders(K, lq[lq.t <= u], bk[bk.t <= u], u, {} if S is None else S, T0 + B * born, crowd=crowd or (lambda c, t: None))
names = lambda o: {x["trigger"] for x in o}
def test_births_fire_with_book_and_flow():
    o = fire(liq=200_000.); assert {"SQZ5_LONG", "SQZ10_LONG"} <= names(o) and all(x["te"] <= T0 + B * (E + 1) for x in o if x["trigger"] in ("SQZ5_LONG", "SQZ10_LONG")) and len([x for x in o if x["trigger"] == "SQZ5_LONG"]) == 1
def test_five_minutes_see_it_before_thirty():
    K, lq, bk = world(liq=200_000.); te = min(x["te"] for x in fire(w=(K, lq, bk)) if x["trigger"] == "SQZ5_LONG"); old = [x["te"] for x in I.scan(I.features(K, lq, bk, T0 + B * (E + 60)), K, {}, T0 + B * (E - 100)) if x["trigger"] == "SQZ_LONG"]; assert te <= old[0]
@pytest.mark.parametrize("change", ["book flat", "book was already there", "no flow", "no book"])
def test_each_confirmation_is_needed(change):
    K, lq, bk = world(liq=200_000.); bk = bk.copy()
    if change == "book flat": bk["imb"] = bk.imb * .05
    if change == "book was already there": bk.loc[bk.t <= T0 + B * E, "imb"] = .3
    if change == "no flow": K["AAA"]["tb"][E - 5:E + 1] = 52.
    if change == "no book": bk = bk[bk.t < T0 + B * (E - 200)]
    assert not names(fire(w=(K, lq, bk))) & {"SQZ5_LONG", "SQZ10_LONG"}
def test_snap_needs_the_same_on_the_other_side(): assert names(fire(liq=200_000., exhaust=True)) >= {"SNAP5_SHORT", "SNAP10_SHORT"} and "SNAP5_SHORT" not in names(fire(liq=200_000., exhaust=True, move=.002))
def test_dip_squeeze_only_after_a_red_day(): assert "DIPSQZ_LONG" in names(fire(liq=200_000., drift=-.00006)) and "DIPSQZ_LONG" not in names(fire(liq=200_000.)) and "DIPSQZ_LONG" not in names(fire(liq=200_000., drift=.00006))
def test_crowded_flush_needs_the_premium(): f = lambda p: names(fire(side=-1, liq=200_000., crowd=lambda c, t: p)); assert "CROWDFLUSH_SHORT" in f(.0003) and "CROWDFLUSH_SHORT" not in f(.0001) and "CROWDFLUSH_SHORT" not in f(None)
def test_premium_uses_its_own_day_and_nothing_later():
    t = np.arange(NOW - 86000, NOW + 3000, 300); v = pd.DataFrame({"coin": "AAA", "t": t, "bs_okx": -.001, "bs_hl": -.001, "bs_gate": np.nan}); v.loc[v.t > NOW - 600, ["bs_okx", "bs_hl"]] = 0.; assert G.premium(v, "AAA", NOW) == pytest.approx(.001, abs=2e-5)
    v.loc[v.t > NOW, ["bs_okx", "bs_hl"]] = 9.; assert G.premium(v, "AAA", NOW) == pytest.approx(.001, abs=2e-5) and G.premium(v[v.t < NOW - 2000], "AAA", NOW) is None and G.premium(v.assign(bs_hl=np.nan), "AAA", NOW) is None and G.premium(pd.DataFrame(), "AAA", NOW) is None
@pytest.mark.parametrize("kw", [dict(liq=200_000.), dict(liq=200_000., exhaust=True), dict(side=-1, liq=200_000.), dict(liq=200_000., drift=-.00006)])
def test_no_look_ahead_even_when_the_future_is_scrambled(kw):
    cr = lambda c, t: .001; K, lq, bk = world(**kw); full = fire(w=(K, lq, bk), crowd=cr); assert full; rng = np.random.default_rng(1)
    for cut in sorted({(x["te"] - T0) // B - 1 for x in full} | {E - 3}):
        K2 = {c: {q: v.copy() for q, v in k.items()} for c, k in K.items()}; late = T0 + B * cut
        for k in K2.values():
            m = k["t"] > late
            for q in ("o", "h", "l", "c", "v", "tb"): k[q][m] = rng.uniform(1, 500, m.sum())
        l2, b2 = lq.copy(), bk.copy(); l2.loc[l2.t > late, ["liqL", "liqS"]] = rng.uniform(0, 1e7, (int((l2.t > late).sum()), 2)); b2.loc[b2.t > late, "imb"] = rng.uniform(-1, 1, int((b2.t > late).sum()))
        assert G.orders(K2, l2, b2, late, {}, T0 + B * (E - 100), crowd=cr) == [x for x in full if x["te"] <= late + B]
def test_step_by_step_equals_all_at_once():
    w = world(liq=200_000., exhaust=True); S = {}; out = []
    for u in range(E - 8, E + 30): out += fire(upto=u, S=S, w=w)
    assert sorted((x["trigger"], x["te"]) for x in out) == sorted((x["trigger"], x["te"]) for x in fire(upto=E + 29, w=w))
# ── exits ──
def trade(shape, sig=.004, sd=1): S = L.prepare({}, NOW - 9999); tr = "SQZ5_LONG" if sd > 0 else "SNAP5_SHORT"; L.handle(S, [{"trigger": tr, "variant": "BASE", "coin": "AAA", "te": NOW - 45, "m": {}}], NOW, {"AAA": (100., .0003, False, "X")}, Ctx(), lambda c: sig, "up-calm"); return S, next(p for p in S["open"] if p["arm"].endswith(shape))
def up(p, gains): e = p["entry"]; return bars([(e * (1 + a), e * (1 + max(a, b) + 1e-6), e * (1 + min(a, b) - 1e-6), e * (1 + b)) for a, b in zip([0] + gains[:-1], gains)], start=(NOW // 300 + 1) * 300)
def test_only_the_two_new_exits_trade_generation_two(): S, _ = trade("LOCK"); assert {p["arm"] for p in S["open"]} == {"SQZ5_LONG|BASE|LOCK", "SQZ5_LONG|BASE|TRAIL"} and all(p["stop"] == .012 for p in S["open"])
def test_lock_arms_at_one_point_two_and_keeps_eighty_percent():
    S, p = trade("LOCK"); p["next"] = 0; assert L.walk(p, up(p, [.011] * 5)) is None and not p["armed"]; S, p = trade("LOCK"); p["next"] = 0; assert L.walk(p, up(p, [.0121] * 5)) is None and p["armed"] and p["lock"] == .003
    S, p = trade("LOCK"); p["next"] = 0; px, _, how = L.walk(p, up(p, [.02] * 10 + [.0165, .0155])); assert how == "ratchet" and px / p["entry"] - 1 == pytest.approx(.016, abs=1e-5)
def test_trail_breathes_with_the_coin():
    for sig in (.003, .006):
        S, p = trade("TRAIL", sig); p["next"] = 0; assert L.walk(p, up(p, [2 * sig - .0002] * 5)) is None and not p["armed"]; S, p = trade("TRAIL", sig); p["next"] = 0; px, _, how = L.walk(p, up(p, [.03] * 10 + [.03 - 2 * sig + .001, .03 - 2 * sig - .001])); assert how == "ratchet" and px / p["entry"] - 1 == pytest.approx(.03 - 2 * sig, abs=1e-5)
def test_the_old_runner_is_unchanged(): s = I.SHAPES["RUNNER"]; assert "arm" not in s and "keep" not in s and (I.ARM, I.FIRST_LOCK, I.KEEP_FRAC) == (.015, .003, .5)
# ── what was closed ──
def test_closed_accounts_open_nothing_but_finish_their_trades():
    S = L.prepare({}, NOW - 9999); o = lambda tr, c: {"trigger": tr, "variant": "BASE", "coin": c, "te": NOW - 45, "m": {}}; q = {c: (100., .0003, False, "X") for c in ("AAA", "BBB")}
    L.handle(S, [o("FUEL_LONG", "AAA")], NOW, q, Ctx(), lambda c: .004, "x"); assert len(S["open"]) == 3; L.close_dead(S, NOW); n = {a for a, x in S["arms"].items() if x["status"] == "archived"}
    assert n == {a for a in I.ARMS if I.archived(a)} and not any(I.ARMS[a]["tier"] == "gen2" for a in n) and all(I.ARMS[a]["shape"].startswith("MICRO") or I.ARMS[a]["trigger"] in I.DEAD_TRIGGERS for a in n)
    L.handle(S, [o("FUEL_LONG", "BBB"), o("SQZ_LONG", "BBB")], NOW, q, Ctx(), lambda c: .004, "x"); assert {p["arm"] for p in S["open"] if p["coin"] == "BBB"} == {f"SQZ_LONG|BASE|{s}" for s in ("MID", "RUNNER", "RUNFIX")} and "written down only" in S["signals"][-1 if S["signals"][-1]["trigger"] == "FUEL_LONG" else -2]["why"]
    p = next(p for p in S["open"] if p["arm"] == "FUEL_LONG|BASE|MICRO"); L.close(S, p, *L.walk(p, bars([(100, 101, 100, 101)])), 0.); assert S["arms"][p["arm"]]["n"] == 1; L.close_dead(S, NOW + 9); assert S["arms"][p["arm"]]["archived"]["at"] == NOW
def test_a_retired_account_keeps_its_own_reason(): S = L.prepare({}, NOW); S["arms"]["FUEL_LONG|BASE|MICRO"].update(status="retired", retired={"why": "lost"}); L.close_dead(S, NOW); assert S["arms"]["FUEL_LONG|BASE|MICRO"]["status"] == "retired"
def test_closed_accounts_are_never_judged_again():
    S = L.prepare({}, NOW); x = S["arms"]["FUEL_LONG|BASE|MID"]; x.update(n=30, sumR=-.3, blocks={str(i): [-.1, 10] for i in range(3)}); L.close_dead(S, NOW); A.referee(S, NOW, log=lambda *a: None); assert x["status"] == "archived" and not x["looks"]
def test_the_fast_reader_follows_generation_two_as_one_family():
    q = {f"C{i}": (100., .0003, False, f"C{i}USDT") for i in range(20)}; S = L.prepare({}, NOW); o = lambda tr: {"trigger": tr, "variant": "BASE", "coin": "C1", "te": NOW - 45, "sid": 1, "m": {}}; assert F.follow(S, o("SQZ5_LONG"), NOW, q, lambda c: .004) and S["fast"]["fam"]["Gen2"]["n"] == 1 and not F.follow(S, o("FUEL_LONG"), NOW, q, lambda c: .004)
    F.update(S, NOW, log=lambda *a: None); V = F.view(S); assert V["rows"][0]["family"] == "Gen2" and V["rows"][0]["need"] == 80 and {r["family"] for r in V["rows"] if r["closed"]} == {"Fuel", "Spring"}; json.dumps(A.view(S))
