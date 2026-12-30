"""Dec 30 2026: the order-book rules. Readings never see the future, a resting order fills only when traded through, the limits are frozen."""
import hashlib, json, os, re, numpy as np, pandas as pd, pytest
import rm.bookrules as BR
A = BR.START - BR.DAY
def world(n=1500, seed=3, jump=True):
    r = np.random.default_rng(seed); t = A + 60 * np.arange(n); P = []; B = []
    for j, c in enumerate(BR.CO):
        p = 100 * np.exp(np.cumsum(r.normal(0, .0008, n))); o = np.r_[100, p[:-1]]; w = np.abs(r.normal(0, .0005, n)); v = r.uniform(1e5, 1e6, n)
        P.append(pd.DataFrame({"t": t, "c": c, "o": o, "h": np.maximum(o, p) * (1 + w), "l": np.minimum(o, p) * (1 - w), "close": p, "v": v, "tb": v * r.uniform(.1, .9, n)}))
        for x in BR.VEN: B.append(pd.DataFrame({"t": t, "c": c, "venue": x, "mid": (o + p) / 2, "spr": 1.5, **{k: np.exp(r.normal(12, .5, n)) for k in ("b02", "a02", "b1", "a1")}}))
    return pd.concat(B), pd.concat(P)
def test_no_reading_changes_when_the_future_is_removed_or_replaced():
    B, K = world(); a, b = A, A + 1500 * 60; _, F, sd, *_ = BR.grid(B, K, a, b)
    for cut in (700, 1111):
        t = A + 60 * cut; b2, k2 = B.copy(), K.copy(); num = ["mid", "spr", "b02", "a02", "b1", "a1"]; kn = ["o", "h", "l", "close", "v", "tb"]
        b2.loc[b2.t >= t, num] *= 7.7; k2.loc[k2.t >= t, kn] *= 3.3                          # even the book STAMPED t and the bar that starts at t must not matter at decision t
        _, G, sg, *_ = BR.grid(b2, k2, a, b); assert len(F) == 40
        for n in F: pd.testing.assert_frame_equal(F[n].iloc[:cut + 1], G[n].iloc[:cut + 1], check_exact=False, rtol=1e-9, obj=n)
        pd.testing.assert_frame_equal(sd.iloc[:cut + 1], sg.iloc[:cut + 1])
def test_a_trade_starts_after_its_decision_and_uses_only_later_bars():
    B, K = world(); _, F, sd, P, S = BR.grid(B, K, A, A + 1500 * 60); t = 800; f = lambda P: [BR.one(P["o"], P["h"], P["l"], P["c"], 2, t + 1, z, S[t, 2], sd.to_numpy()[t, 2], 60, 2., 0., 0., 0., 60, m) for z in (1., -1.) for m in (0, 1)]
    a = f(P); Q = {k: x.copy() for k, x in P.items()}
    for x in Q.values(): x[:t + 1] = 5.
    assert f(Q) == a
def bars(rows): return [np.array([[r[i]] for r in rows], float) for i in range(4)]
def test_a_resting_order_needs_the_price_to_trade_through_it():
    s = .001; flat = [(100, 100.02, 99.98, 100)] * 12; go = lambda rows, m, z=1., kt=2.: BR.one(*bars(rows), 0, 1, z, s, .001, 8, 5., kt, 0., 0., 1, m)
    assert np.isnan(go(flat, 1)[0]); touch = list(flat); touch[2] = (100, 100, 99.95, 100); assert np.isnan(go(touch, 1)[0])                              # touched at 99.95, not traded through
    thru = list(flat); thru[3] = (100, 100, 99.84, 99.9); r = go(thru, 1); assert r[1] == 2 and abs(r[0] - ((100 / (100 * (1 - s / 2)) - 1) - .0002 - s / 2 - .0006)) < 1e-9     # filled in its third minute at 99.95, sold at the end
    late = list(flat); late[7] = (100, 100, 99, 99); assert np.isnan(go(late, 1)[0])                                                                      # after five minutes the order is gone
    assert abs(go(flat, 0)[0] - (100 / 100.05 - 1 - .0012 - s / 2)) < 1e-9                                                                                # taker pays the spread and both fees
    up = list(flat); up[3] = (100, 100.4, 99.84, 100.3); r = go(up, 1); assert r[2] == 8                                                                  # the target cannot be hit in the minute of the fill
    up[4] = (100.3, 100.6, 100.2, 100.5); r = go(up, 1); assert r[2] == 2 and abs(r[0] - (.002 - .0004)) < 1e-9                                            # next minute: maker in, maker out
def test_the_stop_counts_first_and_a_gap_costs_the_gap():
    s = .001; rows = [(100, 100, 100, 100)] * 3 + [(100, 101, 99, 100)] + [(100, 100, 100, 100)] * 8; r = BR.one(*bars(rows), 0, 1, 1., s, .001, 8, 5., 2., 0., 0., 1, 0); assert abs(r[0] - (-.005 - .0006 - s / 2 - .0008)) < 1e-9
    rows[3] = (97, 97, 96, 97); r = BR.one(*bars(rows), 0, 1, 1., s, .001, 8, 5., 2., 0., 0., 1, 0); assert r[0] < -.029
def test_the_rules_are_frozen():
    assert hashlib.sha256(json.dumps([BR.RULES, BR.SHAPES, BR.START, BR.DAYS, BR.WAIT, BR.LAG, BR.PLACES], sort_keys=True).encode()).hexdigest()[:16] == "bc5ed67de06821ff"
    B, K = world(1500); _, F, *_ = BR.grid(B, K, A, A + 1500 * 60); assert all(k in F for r in BR.RULES.values() for k, _, _ in r[2]) and len(BR.RULES) == 8
def test_a_day_is_judged_once_in_order_and_never_early():
    B, K = world(1440 * 2 + 300); out, tr = BR.judge_day(B, K, BR.START); assert set(out) == {f"{n}|{h}" for n in BR.RULES for h in BR.HOW} and all(BR.START < x[1] for x in tr)
    S = BR.add(BR.fresh(), BR.START, out, tr); R = BR.score(S); assert len(R) == 16 and all(e["verdict"] is None for e in R)
    with pytest.raises(AssertionError): BR.add(S, BR.START, out, tr)
    calls = []; T = BR.run({}, BR.START + 1.9 * BR.DAY, get=lambda u: calls.append(u)); assert not calls and not T["days"]
    def none(u): raise BR.NotYet(u)
    assert not BR.run({}, BR.START + 3 * BR.DAY, get=none)["errors"] and BR.run({}, BR.START + 7 * BR.DAY, get=none)["errors"]
def test_the_account_has_three_places_one_a_coin_and_isolated_margin():
    A_ = {"eq": 500., "low": 500., "open": [], "n": 0, "won": 0}; BR.account(A_, [("x", 0, 50, "BTC", .01), ("x", 1, 50, "BTC", .01), ("x", 2, 50, "ETH", -.9), ("x", 3, 50, "SOL", 0.), ("x", 4, 50, "XRP", .5), ("x", 60, 70, "ADA", 0.)])
    assert A_["n"] == 4 and abs(A_["eq"] - (500 + 30 - 150)) < 1e-9
def test_it_cannot_trade_and_health_reads():
    src = open(BR.__file__).read(); assert not any(w in src for w in ("BINANCE_", "RM_RELAY", "realcopy", "api_key", "/real/", "fapi"))
    assert BR.health({}, BR.START)[0] and not BR.health({}, BR.START + 9 * BR.DAY)[0]; V = BR.view(BR.run({}, BR.START)); json.dumps(V); assert BR.health({"bookrules": V}, BR.START + 60)[0]
def test_the_hourly_run_can_look_without_the_speed_library():
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import sys; sys.modules['numba'] = None\nimport rm.bookrules as B; print(B.health({}, B.START)[0])"], capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(BR.__file__))); assert r.stdout.strip() == "True", r.stderr
