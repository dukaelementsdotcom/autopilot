"""The 5x Run, liquid: the Vault, the price of its size, and the same size rule as the original"""
import json, pytest
from rm import fivex as F, fivexl as X, liquid as LQ
B0 = 1_800_000_000; D = 86400; TI = lambda c: [[5000, 20, .02], [50000, 10, .02], [1e7, 5, .05]]; thin = [[u, w] for u, w in zip(LQ.SIZES, (.0005, .0008, .002, .006, None))]
def lane(open_=(), closed=(), walk=None):
    o = [{"c": c, "s": -1, "at": B0 + a, "sure": .01, "kind": "sheriff", "now": n} for c, a, n in open_]; z = [{"c": c, "s": -1, "at": B0 + a, "exit": B0 + e, "sure": .01, "kind": "sheriff", "r": r} for c, a, e, r in closed]
    return {"open": o, "closed": z, "curves": {f"{p['c']}|{p['at']}": walk or [[u, .0005] for u in LQ.SIZES] for p in o + z}}
book = lambda c: ([[.9995, 1e9]], [[1.0005, 1e9]])
def go(S, t, liq=None, sh=None, ask=TI, bk=book): return X.run(S or X.fresh(B0), B0 + t, lambda: sh or lane(), lambda: liq or lane(), ask, bk)
def test_the_first_sprint_sizes_exactly_like_the_original():
    for v, u, l in ((500, 0, 1.), (900, 20, .5), (2300, 0, .2)): assert X.size(v, 500., u, l, TI("A")) == pytest.approx(F.size(v, u, l, TI("A")))
def test_the_ladder_goes_up_by_500_and_the_rest_is_taken_out():
    S = go(None, 100, lane([("A", 50, 0.)])); usd = S["open"][f"liquid|A|{B0+50}"]["usd"]; S = go(S, 400, lane(closed=[("A", 50, 390, 2100 / usd)])); r = S["runs"][0]
    assert r["how"] == "goal" and S["start"] == S["cash"] == 1000 and S["vault"] == pytest.approx(r["end"] - 1000) and S["vault"] >= 1500 and S["paid"] == 500 and X.view(S)["goal"] == 5000
    for step, out in ((1000, 3500), (1500, 5500), (2000, 7500)): S["vault"] = 0.; S["t0"] = B0; S["cash"] = 5. * step; assert S["start"] == step; X.check(S, B0 + 500); assert S["start"] == step + 500 and S["vault"] == out
def test_a_bust_starts_again_at_500_from_the_money_taken_out_then_from_new_money():
    S = {**X.fresh(B0), "start": 1500., "cash": 1., "vault": 700., "t0": B0}; X.check(S, B0 + 10); assert S["runs"][0]["how"] == "gone" and S["start"] == S["cash"] == 500 and S["vault"] == 200 and S["paid"] == 500
    S.update(cash=1., t0=B0); X.check(S, B0 + 20); assert S["vault"] == 0 and S["paid"] == 800 and S["start"] == 500 and X.view(S)["net"] == -300
def test_thirty_days_over_goes_back_to_500():
    S = {**X.fresh(B0), "start": 1000., "cash": 1300., "vault": 50., "t0": B0}; X.check(S, B0 + 31 * D); assert S["start"] == S["cash"] == 500 and S["vault"] == 850 and S["paid"] == 500 and S["runs"][0]["how"] == "time"
    S.update(cash=400., vault=0., t0=B0); X.check(S, B0 + 31 * D); assert S["start"] == 500 and S["vault"] == 0 and S["paid"] == 600
def test_money_is_never_made_or_lost_by_the_bookkeeping():
    import random; r = random.Random(1); S = X.fresh(B0); pl = 0.
    for i in range(300):
        S["t0"] = B0; a = X.view(S)["net"]; how = r.choice(("goal", "gone", "time")); v = S["cash"]; S["cash"] = {"goal": S["start"] * 5 + r.random() * 9, "gone": 0., "time": v * r.uniform(.1, 3)}[how]
        if S["start"] > 1e7: S["start"] = S["cash"] = 500.; continue
        b = X.view(S)["net"]; X.end(S, B0 + i, how); assert X.view(S)["net"] == pytest.approx(b, abs=.02) and S["vault"] >= 0 and S["start"] >= 500
def test_every_order_pays_for_its_size_and_never_moves_the_price_too_far():
    assert X.cost(thin, 100) == .0005 and X.cost(thin, 2000) == pytest.approx(.0014) and X.cost(thin, 20000) is None and X.most(thin) == 8200
    S = go(None, 100, lane([("A", 50, 0.)], walk=[[200, .001], [1000, .004], [3000, .009], [10000, None], [30000, None]])); p = list(S["open"].values())[0]; assert p["usd"] == 1400 or p["usd"] < 1400; assert p["slip"] == pytest.approx(2 * (X.cost([[200, .001], [1000, .004], [3000, .009]], p["usd"]) - .001), abs=1e-6) and p["r"] < -p["slip"]
def test_the_drafts_count_from_the_hour_the_violent_moves_from_when_seen():
    S = go(None, 200, lane([("A", 0, .03)]), lane([("B", 0, .03)])); q = {p["c"]: p for p in S["open"].values()}; assert q["A"]["base"] == 0 and q["A"]["r"] == pytest.approx(.03 - F.OPENCOST) and q["B"]["base"] == .03 and q["B"]["r"] == pytest.approx(-F.OPENCOST)
def test_no_book_or_no_limits_no_trade():
    def bad(c): raise OSError
    assert not go(None, 200, None, lane([("B", 0, 0.)]), bk=bad)["open"] and not go(None, 200, lane([("B", 0, 0.)]), ask=bad)["open"]
def test_page_and_health():
    V = X.view(go(None, 200, lane([("A", 0, .03)]))); json.dumps(V); assert V["margin"] <= 90 and X.health({"fivexl": V}, V["at"] + 60)[0] and not X.health({"fivexl": V}, V["at"] + 9000)[0] and not X.health({})[0]

def test_violent_moves_are_joined_at_the_price_of_that_moment():
    from rm import fivex as F
    t = {"c": "JTO", "s": -1, "at": B0 + 300, "now": 0.0, "kind": "sheriff", "in": 2.0, "ten": [10.0] * 10}; Q = {**{c: (10., 10.) for c in F.TEN}, "JTO": (1.9, 1.9)}
    f = lambda q: X.run(X.fresh(B0), B0 + 600, lambda: {"closed": [], "open": [t]}, lambda: lane(), TI, book, q); p = list(f(lambda: Q)["open"].values())[0]; assert abs(p["base"] - .05) < 1e-9
    S = f(lambda: {}); assert not S["open"] and not S["done"] and "prices" in S["errors"]
