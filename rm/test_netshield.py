"""Dec 31 2026: one shared, matched shield beside the 5x pots. Synthetic data only"""
import json, os, re, pytest
from rm import netshield as N, sheriff as SF, fivex as F
T0 = 1_800_000_000 // 3600 * 3600
def tick(m=1.): return lambda p, **q: [{"symbol": c + "USDT", "bidPr": 10. * m, "askPr": 10. * m, "indexPrice": 0, "usdtVolume": 1, "fundingRate": 0} for c in SF.TEN]
def go(S, t, O, m=1., net=0., h=1., fund=lambda *a: 0.):
    old = N.strength; N.strength = lambda *a: h
    try: return N.run(S, T0 + t, lambda k: {"open": O if k == "fivex" else {}, "net": net}, tick(m), lambda c, now: {}, fund)
    finally: N.strength = old
o = lambda c, s, usd: {"c": c, "s": s, "usd": usd}
def test_long_and_short_cancel_in_the_shared_shield_only():
    S = go(None, 0, {"a": o("A", -1, 1000), "b": o("B", 1, 1000)}); V = N.view(S)["pots"]["fivex"]; assert V["held"] == 0 and V["gross"] == 2000 and V["now"] == pytest.approx(-1.4) and V["one"] == 0
    S = go(S, 300, {"a": o("A", -1, 1000), "b": o("B", 1, 1000)}, 1.1); V = N.view(S)["pots"]["fivex"]; assert V["now"] == pytest.approx(-1.4) and V["one"] == 0
def test_a_short_is_covered_by_buying_the_ten_h_times():
    S = go(None, 0, {"a": o("A", -1, 1000)}, h=1.5); S = go(S, 300, {"a": o("A", -1, 1000)}, 1.1, h=1.5); V = N.view(S)["pots"]["fivex"]; assert V["now"] == pytest.approx(100 - .7) and V["one"] == pytest.approx(150 - 1.05)
    S = go(S, 600, {}, 1.1); p = S["pots"]["fivex"]; assert p["n"] == 1 and not p["T"] and p["now"] == pytest.approx(100 - .7 - .77, abs=.01) and p["one$"] == pytest.approx(150 - 1.05 - 1.155, abs=.01)
    S = go(S, 900, {}, 2.); assert S["pots"]["fivex"]["now"] == p["now"] and S["pots"]["fivex"]["one$"] == p["one$"]                                # nothing left standing
def test_strength_is_correlation_times_swing_ratio_within_limits():
    import math, random; r = random.Random(1); y = [r.gauss(0, .01) for _ in range(720)]; e = [r.gauss(0, .01) for _ in range(720)]
    def px(z): p = 1.; out = {}; [out.__setitem__(i * 3600, p := p * (1 + v)) for i, v in enumerate(z)]; return out
    Y = [px(y)] * 10; assert N.strength(px([1.4 * a + b for a, b in zip(y, e)]), Y) == pytest.approx(1.4, abs=.12) and N.strength(px(e), Y) == .3 and N.strength(px([3 * a for a in y]), Y) == 2. and N.strength({}, Y) == 1.
def test_funding_is_charged_once_an_hour_to_both():
    S = go(None, 0, {"a": o("A", -1, 1000)}); f = lambda c, a, b: .001; S = go(S, 3700, {"a": o("A", -1, 1000)}, fund=f); S = go(S, 4000, {"a": o("A", -1, 1000)}, fund=f); V = N.view(S)["pots"]["fivex"]; assert V["now"] == V["one"] == pytest.approx(-1.7)
def test_a_pot_that_cannot_be_read_changes_nothing():
    S = go(None, 0, {"a": o("A", -1, 1000)})
    def down(k): raise OSError
    X = N.run(S, T0 + 300, down, tick(), lambda c, now: {}, lambda *a: 0.); assert X["errors"] and "a" in X["pots"]["fivex"]["T"]
def test_the_deepest_falls_are_kept_for_both():
    S = go(None, 0, {"a": o("A", -1, 1000)}, net=0); S = go(S, 300, {"a": o("A", -1, 1000)}, .9, net=-100., h=1.); assert S["pots"]["fivex"]["dd"] == [100., 100.]
def test_view_health_and_that_it_stands_beside():
    V = N.view(go(None, 0, {"a": o("A", -1, 1000)})); json.dumps(V); assert N.health({"netshield": V}, V["at"] + 60)[0] and not N.health({"netshield": V}, V["at"] + 9000)[0] and not N.health({})[0]
    X = F.fresh(T0); assert N.pot("fivex", X) == {"open": {}, "net": 0.0}; d = os.path.dirname(os.path.abspath(N.__file__))
    for f in ("fivex", "fivexl", "liquid", "draft", "sheriff", "realcopy"): assert "netshield" not in open(os.path.join(d, f + ".py")).read()
    y = open(os.path.join(os.path.dirname(d), ".github/workflows/fast.yml")).read(); job = re.split(r"\n  [a-z]+:\n", y[y.index("\n  netshield:") + 1:])[0]; assert "secrets" not in job and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {"netshield"}
