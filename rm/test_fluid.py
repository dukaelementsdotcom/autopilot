"""Dec 22: the fluid paper account = the study's long arm to the decimal + the calm-trend shorts; forward only, isolated, one live look at day 30."""
import importlib.util, os, numpy as np, pandas as pd, pytest
from rm import fluid as FL
H = 3600; D0 = 20000
def lib():
    p = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs_audit/studies/dial_lib_2026-12-22.py"); s = importlib.util.spec_from_file_location("dl", p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def world(n=6, days=520, seed=3):
    r = np.random.default_rng(seed); m = days * 24; dr = np.repeat(r.normal(0, .0012, (n, days // 20 + 1)), 480, 1)[:, :m]; C = 100 * np.exp(np.cumsum(r.normal(0, .006, (n, m)) + dr, 1)); O = np.c_[np.full(n, 100.), C[:, :-1]] * (1 + r.normal(0, .0003, (n, m))); return O, C, r.normal(1e-4, 1e-4, (n, m)) * ((np.arange(m) % 8) == 0)
class J_:
    def __init__(s, O, C, upto): s.O, s.C, s.u, s.t = O, C, upto, np.array([upto])
    def _bars(s, c):
        i = int(c[1:]); T = D0 * 86400 + np.arange(s.O.shape[1]) * H; m = T <= s.u; return T[m], s.O[i][m], s.O[i][m], s.O[i][m], s.C[i][m]

def test_long_arm_equals_the_study_in_any_run_rhythm(monkeypatch):
    from rm import challengers as CH
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {})); O, C, F = world(); n = len(O); coins = [f"c{i}" for i in range(n)]; T = D0 * 86400 + np.arange(O.shape[1]) * H; Fd = {c: (T[F[i] != 0], F[i][F[i] != 0], F[i][F[i] != 0]) for i, c in enumerate(coins)}
    L = lib(); op, cl, fd = L.daily(O, C, F); a, b = 440, 510; f0 = op.copy(); op[:, :], cl2, fd2 = f0, cl.copy(), fd.copy()
    W = np.zeros_like(op)
    for d in range(a, b + 1):                                                                    # the module sees KEEP_DAYS of history: the study on the same window
        g = L.signals(cl2[:, d - FL.KEEP_DAYS:d + 1], fd2[:, d - FL.KEEP_DAYS:d + 1]); W[:, d] = FL.weights(g["trend"][:, -1], g["vol"][:, -1], g["fund"][:, -1], np.ones(n, bool))[0]
    r, tv, net, gr = L.port(op, fd, W, band=FL.BAND); want = 500 * np.cumprod(1 + r[a:b])[-1]
    def go(step, first=5):
        R = {"chal": {"blitz": 1}}
        for h in [(a - 1) * 24 + first, *range(a * 24 + first + step, b * 24, step), b * 24]: FL.step(R, J_(O, C, int(T[h])), "2026-12-22 00:00", log=lambda *_: None, coins=coins, F=Fd, uni=lambda J, c, d: np.ones(len(c), bool))
        return R
    x, y = go(1), go(31); X, Y = x["fluid"], y["fluid"]; assert X["day"] == D0 + b and X["days"][0][0] == D0 + a and sum(v[2] > 0 for v in X["days"]) > 10
    assert abs(X["cash"] / (1 - X["traded"] * FL.COST) / want - 1) < 2e-3 and abs(X["cash"] / Y["cash"] - 1) < 1e-9 and set(x) == {"chal", "fluid", "fluidPending"}

def test_study_weights_formula_is_the_same():
    O, C, F = world(8, 300); L = lib(); op, cl, fd = L.daily(O, C, F); g = L.signals(cl, fd); T, v, f = FL.signals(cl, fd); assert np.allclose(T, g["trend"], equal_nan=True) and np.allclose(v, g["vol"], equal_nan=True) and np.allclose(f, g["fund"], equal_nan=True)
    c2 = cl.copy(); c2[:, 250:] *= 3; assert np.allclose(FL.signals(c2, fd)[0][:, :251], T[:, :251], equal_nan=True)        # day d never sees day d
    w, lean = FL.weights(T[:, 250], v[:, 250], f[:, 250], np.ones(8, bool)); assert (w >= 0).all() and (w[lean <= 0] == 0).all() and (w[lean > 0] > 0).all()

def test_shorts_come_from_calm_trend_and_day30_look(monkeypatch):
    from rm import challengers as CH, report as RP, truth as TR
    dec = [({}, {})]; monkeypatch.setattr(CH, "_owner_decisions", lambda: dec[0]); O, C, F = world(); T = D0 * 86400 + np.arange(O.shape[1]) * H; coins = [f"c{i}" for i in range(6)]; none = lambda J, c, d: np.zeros(len(c), bool)
    R = {}; go = lambda h: FL.step(R, J_(O, C, int(T[h])), "2026-12-22 00:00", log=lambda *_: None, coins=coins, F={}, uni=none); S = go(440 * 24); t = int(T[441 * 24])
    R["calmTrend"] = {"closed": [{"side": "SHORT", "t": t, "ret": .10}, {"side": "LONG", "t": t, "ret": .5}, {"side": "SHORT", "t": t - 9 * 86400, "ret": .5}], "open": []}; S = go(442 * 24); assert S["shortUsd"] == 25.0 and S["equity"] == 525.0 and not R["fluidPending"]
    [go(h * 24) for h in range(443, 472)]; S = R["fluid"]; assert S["day30"] == 5.0 and [x["key"] for x in RP.needs(R)] == ["fluid:account"] == TR.expected({"referee": R})["needs"]
    R["calmTrend"]["closed"][0]["ret"] = -.6; go(480 * 24); assert R["fluid"]["day30"] == 5.0 and R["fluidPending"]                      # one look only
    dec[0] = ({"fluid:account": "2027-01-01 00:00"}, {}); go(481 * 24); assert R["fluidPending"]["account"]["approved"] and not RP.needs(R)

def test_universe_is_the_30_days_before():
    P = pd.DataFrame([dict(coin=c, t=(D0 + k) * 86400, _qv24=q if k <= 30 else 1e12 * (c == "C")) for c, q in (("A", 3.), ("B", 2.), ("C", 1.)) for k in range(1, 40)]); J = type("J", (), {"P": P})(); assert FL.universe(J, ["A", "B", "C"], D0 + 30, 2).tolist() == [True, True, False]

def test_failure_half_way_books_nothing_and_missing_prices_do_not_sell(monkeypatch):
    from rm import challengers as CH
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {})); O, C, F = world(seed=5); T = D0 * 86400 + np.arange(O.shape[1]) * H; coins = [f"c{i}" for i in range(6)]; ok = lambda J, c, d: np.ones(len(c), bool)
    def bad(J, c, d): raise RuntimeError("no volume")
    import copy
    R = {}; go = lambda h, u=ok, o=O, c=C: FL.step(R, J_(o, c, int(T[h])), "x", log=lambda *_: None, coins=coins, F={}, uni=u); h = 440
    go(h * 24)
    while len(R.get("fluid", {}).get("hold", {})) < 2: h += 1; go(h * 24)
    S0 = copy.deepcopy(R["fluid"]); q = (h + 1) * 24
    for k in range(3):
        with pytest.raises(RuntimeError): go(q + k, bad)
        assert R["fluid"]["cash"] == S0["cash"] and R["fluid"]["day"] == S0["day"]                 # nothing booked, nothing compounded
    C2 = C.copy(); C2[:, q - 1] = np.nan; go(q, ok, O, C2); assert R["fluid"]["day"] == S0["day"]      # yesterday's last hour missing everywhere: wait
    c = next(iter(S0["hold"])); O3, C3 = O.copy(), C.copy(); O3[int(c[1:]), q:] = np.nan; C3[int(c[1:]), q - 30:] = np.nan
    go(q + 7, ok, O3, C3); assert R["fluid"]["day"] == S0["day"] + 1 and R["fluid"]["hold"][c] == S0["hold"][c]        # one unreadable coin is held, not sold

def test_no_prices_never_passes(monkeypatch):
    from rm import challengers as CH
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {})); O, C, F = world(); O = O * np.nan; T = D0 * 86400 + np.arange(O.shape[1]) * H; R = {}
    for h in range(440, 500): FL.step(R, J_(O, C, int(T[h * 24])), "x", log=lambda *_: None, coins=["c0", "c1"], F={}, uni=lambda J, c, d: np.ones(2, bool))
    assert not R["fluid"]["exam"]["pass"] and R["fluid"].get("day30") is None and not R["fluidPending"]
