"""Dec 22: the Arbiter's book = the study's three arms to the decimal; forward only, isolated, nothing half-booked, one live look at day 30."""
import copy, importlib.util, os, numpy as np, pandas as pd, pytest
from rm import fluid as FL
H = 3600; D0 = 20000; T0 = D0 * 86400
def lib(n):
    p = os.path.join(os.path.dirname(os.path.dirname(__file__)), f"docs_audit/studies/{n}_2026-12-22.py"); s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def world(n=8, days=520, seed=3):
    r = np.random.default_rng(seed); m = days * 24; dr = np.repeat(r.normal(0, .0012, (n, days // 20 + 1)), 480, 1)[:, :m]; C = 100 * np.exp(np.cumsum(r.normal(0, .006, (n, m)) + dr, 1)); O = np.c_[np.full(n, 100.), C[:, :-1]] * (1 + r.normal(0, .0003, (n, m)))
    F = r.normal(1e-4, 1e-4, (n, m)) * ((np.arange(m) % 8) == 0); dv = np.exp(np.cumsum(r.normal(0, .15, (n, days)), 1)) * 1e6; return O, C, F, dv, dv * r.uniform(.4, .6, (n, days))
class J_:
    def __init__(s, W, upto): s.O, s.C, s.u, s.t = W[0], W[1], upto, np.array([upto])
    def _bars(s, c): i = int(c[1:]); T = T0 + np.arange(s.O.shape[1]) * H; m = T <= s.u; return T[m], s.O[i][m], s.O[i][m], s.O[i][m], s.C[i][m]
def vols(W, days=None):
    def f(J, coins, d1):
        a = d1 - FL.KEEP_DAYS - D0; k = np.arange(a, a + FL.KEEP_DAYS + 1); v, b = (np.where((k >= 0) & (k < d1 - D0), x[:, np.clip(k, 0, x.shape[1] - 1)], 0.0) for x in (W[3], W[4])); return v, b
    return f
def funding(W): T = T0 + np.arange(W[0].shape[1]) * H; return {f"c{i}": (T[f != 0], f[f != 0], f[f != 0]) for i, f in enumerate(W[2])}
@pytest.fixture(autouse=True)
def _dec(monkeypatch):
    from rm import challengers as CH
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {}))
def go(R, W, h, vf=None, coins=None): return FL.step(R, J_(W, T0 + h * H), "2026-12-22 00:00", log=lambda *_: None, coins=coins or [f"c{i}" for i in range(len(W[0]))], F=funding(W), vols=vf or vols(W))

def study(W, a, b):
    """the study's own functions, on the same 420-day window the module sees"""
    D, M = lib("dial_lib"), lib("neutral_lib"); op, cl, fd = D.daily(W[0], W[1], W[2]); out = np.zeros_like(op); K = FL.KEEP_DAYS
    for d in range(a, b + 1):
        c, f, v, y = (x[:, d - K:d + 1].copy() for x in (cl, fd, W[3], W[4])); G = D.signals(c, f); live = np.isfinite(G["trend"]) & np.isfinite(G["vol"]); N = np.maximum(live.sum(0), 1); z = G["fund"]; cz = np.where(live, z, np.nan); cz = np.clip(np.nan_to_num(-(cz - np.nanmean(cz, 0)) / (np.nanstd(cz, 0) + 1e-9)), -2, 2) / 2
        L = np.where(live, .40 / 365 ** .5 / G["vol"] / N ** .5 * np.clip(.035 / G["vol"], 0, 1.5) * np.maximum(G["trend"] + .5 * cz, 0), 0.0); out[:, d] = (L + 2 * M.weights(M.parts(G, v, y, live), G["vol"], live))[:, -1]
    return D, op, fd, out

@pytest.mark.filterwarnings("ignore")
def test_book_equals_the_study_in_any_run_rhythm():
    W = world(); a, b = 440, 500; D, op, fd, w = study(W, a, b); r = D.port(op, fd, w, band=FL.BAND)[0]; want = 500 * np.cumprod(1 + r[a:b])[-1]
    def run(step):
        R = {"chal": {"blitz": 1}, "real": {}}
        for h in [(a - 1) * 24 + 5, *range(a * 24, b * 24, step), b * 24]: go(R, W, h)
        return R
    x, y = run(3), run(31); X, Y = x["fluid"], y["fluid"]; assert X["day"] == D0 + b and X["days"][0][0] == D0 + a and set(x) == {"chal", "real", "fluid", "fluidPending"}
    assert abs(X["cash"] / (1 - X["traded"] * FL.COST) / want - 1) < 1e-3 and abs(X["cash"] / Y["cash"] - 1) < 1e-9 and any(v < 0 for v in X["hold"].values()) and any(v > 0 for v in X["hold"].values()) and X["ordersADay"] > 0

def test_day_d_never_sees_day_d_and_pairs_are_balanced():
    W = world(); D = lib("dial_lib"); op, cl, fd = D.daily(*W[:3]); A, L, P = FL.book(cl, fd, W[3], W[4]); c2, v2, b2, f2 = cl.copy(), W[3].copy(), W[4].copy(), fd.copy(); c2[:, 300:] *= 2; v2[:, 300:] *= 9; b2[:, 300:] = 0; f2[:, 300:] = 1; B = FL.book(c2, f2, v2, b2)[0]
    assert np.allclose(A[:, :301], B[:, :301]) and not np.allclose(A[:, 302], B[:, 302]) and (L >= 0).all() and np.abs(P[:, 100:].sum(0)).max() < 1e-9

def test_universe_is_the_30_days_before():
    v = np.ones((30, 80)) * np.arange(1, 31)[:, None]; v[0, 60:] = 1e9; u = FL.universe(v); assert u[:, 60].sum() == 24 and not u[0, 60] and u[0, 61] and not u[1, 61]

def test_volume_rows_belong_to_the_day_before():
    d1 = D0 + 430; P = pd.DataFrame([dict(coin="c0", t=(d1 - k) * 86400, _qv24=100. + k, timb24=.2) for k in range(3)] + [dict(coin="c0", t=d1 * 86400 - H, _qv24=7., timb24=0.)]); v, b = FL.volumes(type("J", (), {"P": P})(), ["c0"], d1)
    assert v[0, -1] == 0 and v[0, -2] == 100 and v[0, -3] == 101 and abs(b[0, -2] - 60) < 1e-9

def test_shorts_join_and_one_look_at_day_30():
    from rm import report as RP, truth as TR
    W = world(); R = {}; S = go(R, W, 440 * 24); t = T0 + 441 * 86400
    R["calmTrend"] = {"closed": [{"side": "SHORT", "t": t, "ret": .10}, {"side": "LONG", "t": t, "ret": .5}, {"side": "SHORT", "t": t - 9 * 86400, "ret": .5}], "open": []}; S = go(R, W, 441 * 24 + 7); assert S["shortUsd"] == 25.0 and abs(S["equity"] - 525 - S["bookUsd"]) < .02
    for h in range(442, 471): go(R, W, h * 24)
    S = R["fluid"]; assert len(S["days"]) == 30 and S["day30"] == S["exam"]["ret"]; S["day30"] = 5.0; go(R, W, 471 * 24); assert S["day30"] == 5.0
    assert [x["key"] for x in RP.needs(R)] == ["fluid:account"] == TR.expected({"referee": R})["needs"]

def test_approve_and_decline(monkeypatch):
    from rm import challengers as CH, report as RP
    import time
    W = world(); R = {}; go(R, W, 440 * 24); R["fluid"]["day30"] = 3.0; at = lambda h: time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + h * H)); dec = [({}, {})]; monkeypatch.setattr(CH, "_owner_decisions", lambda: dec[0]); f = lambda: go(R, W, 440 * 24 + 1) and R["fluidPending"]
    assert f(); dec[0] = ({}, {"fluid:account": at(-1)}); assert not f(); dec[0] = ({"fluid:account": at(0)}, {"fluid:account": at(-1)}); assert f()["account"]["approved"] and not RP.needs(R); dec[0] = ({"fluid:account": at(-3)}, {"fluid:account": at(-1)}); assert not f()

def test_failure_half_way_and_missing_prices():
    W = world(seed=5); R = {}; go(R, W, 440 * 24)
    for h in range(441, 446): go(R, W, h * 24)
    S0 = copy.deepcopy(R["fluid"]); q = 446 * 24; assert len(S0["hold"]) > 3
    def bad(J, c, d): raise RuntimeError("no volume")
    for k in range(3):
        with pytest.raises(RuntimeError): go(R, W, q + k, bad)
        assert R["fluid"]["cash"] == S0["cash"] and R["fluid"]["day"] == S0["day"]
    C2 = W[1].copy(); C2[:, q - 1] = np.nan; go(R, (W[0], C2, *W[2:]), q); assert R["fluid"]["day"] == S0["day"]          # yesterday's last hour missing: wait
    nov = lambda J, c, d: tuple(np.where(np.arange(FL.KEEP_DAYS + 1) == FL.KEEP_DAYS - 1, 0, x) for x in vols(W)(J, c, d)); go(R, W, q, nov); assert R["fluid"]["day"] == S0["day"]      # yesterday's volume missing: wait
    c = next(iter(S0["hold"])); i = int(c[1:]); O3, C3 = W[0].copy(), W[1].copy(); O3[i, q:] = np.nan; C3[i, q - 30:] = np.nan; go(R, (O3, C3, *W[2:]), q + 7); assert R["fluid"]["day"] == S0["day"] + 1 and R["fluid"]["hold"][c] == S0["hold"][c]
    S1 = copy.deepcopy(R["fluid"]); go(R, W, q + 24 + 7, lambda J, c, d: tuple(np.where(np.arange(FL.KEEP_DAYS + 1) == FL.KEEP_DAYS - 1, 0, x) for x in vols(W)(J, c, d))); assert R["fluid"]["day"] == S1["day"] + 1 and R["fluid"]["hold"] == S1["hold"]      # still missing after 6 h: the book stays as it is

def test_no_prices_never_passes():
    W = world(); W = (W[0] * np.nan, *W[1:]); R = {}
    for h in range(440, 500): go(R, W, h * 24)
    assert not R["fluid"]["exam"]["pass"] and R["fluid"].get("day30") is None and not R["fluidPending"]

@pytest.mark.filterwarnings("ignore")
def test_an_old_day_without_prices_is_stepped_over():
    W = world(); hole = [w.copy() for w in W]; k = 471 * 24; hole[0][:, k] = np.nan; R = {}; go(R, W, 469 * 24 + 5); go(R, hole, 470 * 24); go(R, hole, 473 * 24 + 7); days = [x[0] - D0 for x in R["fluid"]["days"]]; assert R["fluid"]["day"] == D0 + 473 and 471 not in days and days[-2:] == [472, 473]
