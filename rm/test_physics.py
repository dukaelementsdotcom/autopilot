"""Tape physics: every trigger on synthetic tape, both sides, and proof that nothing after the bar can change a reading."""
import numpy as np, pandas as pd, pytest
from rm import physics as P, impulse as I, chairs as CH

B = 300; T1 = 1_800_000_000 // 86400 * 86400; NB = 3600                                  # 12.5 days of bars
def world(seed=0, coins=12, n=NB):
    """random tape: klines (last 600 bars), liquidations, minute book, open interest"""
    g = np.random.default_rng(seed); t = T1 + B * np.arange(n); K, lq, dp, oi = {}, [], [], []
    com = .0006 * g.standard_normal(600)
    for i in range(coins):
        c = 100 * np.exp(np.cumsum(com + .001 * g.standard_normal(600))); o = np.r_[c[0], c[:-1]]; v = g.uniform(500, 1500, 600); ret = np.r_[0, np.diff(np.log(c))]; K[f"C{i}"] = {"t": t[-600:], "o": o, "h": np.maximum(o, c) * 1.0004, "l": np.minimum(o, c) * .9996, "c": c, "v": v, "tb": v * np.clip(.5 + 20 * ret + g.uniform(-.1, .1, 600), .05, .95)}
        lq.append(pd.DataFrame({"coin": f"C{i}", "t": t, "liqL": g.exponential(500, n), "liqS": g.exponential(500, n)}))
        dp.append(pd.DataFrame({"c": f"C{i}", "t": t[-1] + 300 - 60 * np.arange(1, 60 * 5), "b1": 1000 + g.uniform(-50, 50, 299), "a1": 1000 + g.uniform(-50, 50, 299)}))
        q = 1e5 * np.exp(np.cumsum(.001 * g.standard_normal(301))); px = np.r_[c[-301], c[-300:]]; oi.append(pd.DataFrame({"coin": f"C{i}", "t": np.r_[t[-300:], t[-1] + B], "oi_okx": q * px, "oi_gate": 2 * q * px}))
    return K, pd.concat(lq), pd.concat(dp), pd.concat(oi), int(t[-1])
def meas(W, upto=None): K, lq, dp, oi, T = W; return P.measure(K, lq, dp, oi, upto or T)
def fired(W, side_names, at=-1): return {(a, c) for a, c, _ in P.fires(meas(W), at) if a in side_names}

# ── zero look-ahead ──
def scramble(W, T, seed=9):
    """everything after bar T replaced by nonsense"""
    K, lq, dp, oi, end = W; g = np.random.default_rng(seed); K2 = {}
    for c, k in K.items():
        k = {q: v.copy() for q, v in k.items()}; m = k["t"] > T
        for q in ("o", "h", "l", "c", "v", "tb"): k[q][m] = g.uniform(1, 1e4, m.sum())
        K2[c] = k
    f = lambda d, col, cut: d.assign(**{q: np.where(d.t > cut, g.uniform(0, 1e9, len(d)), d[q]) for q in d.columns if q not in ("t", "coin", "c")})
    return K2, f(lq, "t", T), f(dp, "t", T + B - 1), f(oi, "t", T + B), end
def same(a, b):
    assert a.keys() == b.keys()
    for k in a:
        if isinstance(a[k], pd.DataFrame): np.testing.assert_array_equal(a[k].to_numpy(), b[k].to_numpy(), err_msg=k)
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_the_future_changes_nothing(seed):
    W = world(seed); T = W[4] - 20 * B; a, b = meas(W, T), meas(scramble(W, T), T); same(a, b); assert P.router(a) == P.router(b)
    for at in (-1, -2, -3): assert P.fires(a, at) == P.fires(b, at)
def test_every_row_is_causal_inside_one_run():
    """also inside the frames: rows up to T are the same whether the run ends at T or 20 bars later with a scrambled tail"""
    W = world(4); T = W[4] - 20 * B; m = meas(scramble(W, T), W[4]); a = meas(W, W[4])
    for k in ("r", "f", "sd", "tb3", "etaS", "lamS", "betaS", "etaL", "lamL", "breedS", "breedL", "b1", "a1", "doi", "oi"): np.testing.assert_array_equal(a[k].iloc[:-20].to_numpy(), m[k].iloc[:-20].to_numpy(), err_msg=k)
    assert P.fires(a, -21) == P.fires(m, -21)

# ── building blocks ──
def test_hurst_tells_random_trending_and_fading_apart():
    g = np.random.default_rng(0); e = g.standard_normal((576, 200)); up, dn = e.copy(), e.copy()
    for i in range(1, 576): up[i] += .3 * up[i - 1]; dn[i] -= .3 * dn[i - 1]
    H = lambda x: np.mean(P.hurst(pd.DataFrame(x), 575)); assert abs(H(e) - .5) < .03 and H(up) > .55 and H(dn) < .45 and np.isnan(P.hurst(pd.DataFrame(e[:200]), 199)).all()
def test_entropy_order_and_disorder():
    g = np.random.default_rng(0); r = pd.DataFrame(g.standard_normal((80, 2))); d = r.copy(); d[1] = g.standard_normal(80); a = P.entropy4(d, r, 79); assert a[0] < .6 and a[1] > .9
def test_hawkes_branching_rises_when_liquidations_breed():
    g = np.random.default_rng(1); quiet = g.exponential(1000, (NB, 20)); wild = quiet.copy(); e = np.zeros(20)
    for i in range(NB - 80, NB): lam = 1 + .95 * e; y = lam * g.exponential(1, 20); wild[i] = 1000 * y; e = .6 * e + .4 * y
    f = lambda x: P.hawkes(pd.DataFrame(x))["eta"].iloc[-1].mean(); assert f(quiet) < .3 < .5 < f(wild)
def test_information_measures():
    g = np.random.default_rng(0); x = g.standard_normal(4000); y = .7 * x + np.sqrt(1 - .49) * g.standard_normal(4000); z = x ** 2 + .1 * g.standard_normal(4000)
    assert abs(CH.info_corr(x, y) - .7) < .08 and abs(CH.spearman(x, z)) < .1 and CH.info_corr(x, z) > .7 and CH.info_corr(x, g.standard_normal(4000)) < .12 and CH.dependence(x, z) > .7
    a = g.standard_normal(3000); b = np.r_[0, a[:-1]] + .3 * g.standard_normal(3000); assert CH.transfer(a[:-1], b[:-1], b[1:]) > 5 * abs(CH.transfer(b[:-1], a[:-1], a[1:]))

# ── the triggers, both sides ──
def shape(W, moves, tb=None, coin="C0"):
    """sets the last bars' log moves and taker share of one coin"""
    k = W[0][coin]; n = len(moves); c = k["c"][-n - 1] * np.exp(np.cumsum(moves)); k["c"][-n:] = c; k["o"][-n:] = np.r_[k["c"][-n - 1], c[:-1]]; k["h"][-n:] = np.maximum(k["o"][-n:], c) * 1.0001; k["l"][-n:] = np.minimum(k["o"][-n:], c) * .9999
    if tb is not None: k["tb"][-n:] = k["v"][-n:] * np.asarray(tb, float)
def oi_with_price(W, coin="C0"):
    """rewrites the coin's open interest in dollars after its price was changed (the contracts stay as they are)"""
    K, lq, dp, oi, T = W; m = oi.coin == coin; q = 1e5 * np.ones(m.sum()); return m, q, np.r_[K[coin]["c"][-301], K[coin]["c"][-300:]]
def liqs(W, side, last, coin="C0"):
    d = W[1]; m = ((d.coin == coin) & (d.t > W[4] - len(last) * B)).to_numpy(); d.loc[m, "liqS" if side > 0 else "liqL"] = np.array(last, float); d.loc[m, "liqL" if side > 0 else "liqS"] = 100.0
@pytest.mark.parametrize("side", [1, -1])
def test_hawkes_ride(side):
    W = world(); liqs(W, side, 3000 * 1.45 ** np.arange(12)); shape(W, [side * .002] * 4); name = "HAWKES_LONG" if side > 0 else "HAWKES_SHORT"
    assert fired(W, ("HAWKES_LONG", "HAWKES_SHORT")) == {(name, "C0")}; shape(W, [-side * .002] * 4); assert not fired(W, (name,))
@pytest.mark.parametrize("side", [1, -1])
def test_hawkes_cool_down(side):
    W = world(); g = np.random.default_rng(5); burst = 3000 * 1.45 ** np.arange(12); liqs(W, side, np.r_[burst, g.exponential(300, 6)]); x = .5 + side * .1
    shape(W, np.r_[[side * .003] * 12, np.zeros(6)], np.r_[[x] * 12, [1 - x] * 6]); name = "COOL_SHORT" if side > 0 else "COOL_LONG"; assert (name, "C0") in fired(W, (name,)) and not fired(W, ("HAWKES_LONG", "HAWKES_SHORT"))
@pytest.mark.parametrize("side", [1, -1])
def test_kyle(side):
    W = world(); g = np.random.default_rng(3); s = np.r_[g.choice([-1, 1], 11), 1] * side; shape(W, s * .004, .5 + s * .02); d = W[2]; new = (d.c == "C0") & (d.t >= W[4])
    ahead, behind = ("a1", "b1") if side > 0 else ("b1", "a1"); d.loc[new, ahead] = 400.0; name = "KYLE_LONG" if side > 0 else "KYLE_SHORT"; assert (name, "C0") in fired(W, (name,)); d.loc[new, ahead] = 900.0; assert ("C0" not in {c for _, c in fired(W, (name,))})
@pytest.mark.parametrize("side", [1, -1])
def test_fuel(side):
    """shorts opened 100 bars ago at a price whose 50x liquidation level sits just ahead of today's price"""
    W = world(); mv = np.zeros(299); mv[-60:-50] = side * .0009; mv[-3:] = side * .0012; tb = np.full(299, .5); tb[150:200] = .5 - side * .4; tb[-3:] = .5 + side * .1; shape(W, mv, tb)
    m, q, px = oi_with_price(W); q[150:200] = 1e5 * (1 + .002 * np.arange(1, 51)); q[200:] = q[199]; W[3].loc[m, "oi_okx"] = q * px; W[3].loc[m, "oi_gate"] = 2 * q * px
    name = "FUEL_LONG" if side > 0 else "FUEL_SHORT"; assert {(a, c) for a, c in fired(W, ("FUEL_LONG", "FUEL_SHORT")) if c == "C0"} == {(name, "C0")}
@pytest.mark.parametrize("side", [1, -1])
def test_spring(side):
    W = world(); base = .5 - side * .4; shape(W, np.r_[np.full(12, -side * .00005), [side * .0008]], np.r_[np.full(12, base), [.5 + side * .1]]); name = "SPRING_LONG" if side > 0 else "SPRING_SHORT"; assert (name, "C0") in fired(W, (name,)); shape(W, [0.0], [base]); assert (name, "C0") not in fired(W, (name,))
@pytest.mark.parametrize("side", [1, -1])
def test_ising_picks_the_laggard(side):
    W = world(); g = np.random.default_rng(2); crowd = np.cumsum(g.standard_normal(600)) * 0 + g.standard_normal(600)
    for c, k in W[0].items(): k["tb"][:] = k["v"] * np.clip(.5 + .05 * crowd + .03 * g.standard_normal(600), .05, .95)
    for c in W[0]: shape(W, [0.0] * 8 + [side * (.0002 if c == "C3" else .004)] * 4, [.5 - side * .1] * 8 + [.5 + side * .3] * 4, c)
    got = fired(W, ("ISING_LONG", "ISING_SHORT")); assert got == {("ISING_LONG" if side > 0 else "ISING_SHORT", "C3")}

# ── orders ──
def test_orders_fresh_once_and_cooldown():
    W = world(); liqs(W, 1, 3000 * 1.45 ** np.arange(12)); shape(W, [.002] * 4); M = meas(W); T = W[4]; S = {}; now = T + B + 40; hk = lambda o: [x for x in o if x["trigger"] == "HAWKES_LONG"]
    a = hk(P.orders(M, S, 0, now)); assert len(a) == 1 and a[0]["te"] <= T + B and now - a[0]["te"] <= 600 and not hk(P.orders(M, S, 0, now)) and not P.orders(M, {}, T + B, now) and not P.orders(M, {}, 0, now + 1200)
def test_missing_inputs_never_fire_or_raise():
    K, lq, dp, oi, T = world(); M = P.measure(K, lq.iloc[:0], dp.iloc[:0], oi.iloc[:0], T); assert not {a for a, *_ in P.fires(M)} & {"KYLE_LONG", "FUEL_LONG", "HAWKES_LONG"}; h = P.router(M); assert P.route_ok("HTREND", h["C0"]) is None and P.route_ok("HFADE", h["C0"]) in (True, False) and P.route_ok("HFADE", None) is None
def test_every_physics_trigger_has_arms_on_both_sides():
    sides = {t.rsplit("_", 1)[0]: set() for t in I.PHYSICS}; [sides[t.rsplit("_", 1)[0]].add(v) for t, v in I.PHYSICS.items()]; assert all(v == {1, -1} for v in sides.values()); assert all(sum(a["trigger"] == t and not a["combo"] for a in I.ARMS.values()) == 3 for t in I.PHYSICS)
