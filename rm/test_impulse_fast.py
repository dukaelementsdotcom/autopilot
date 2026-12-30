"""The fast reader: its 5% guarantee, its independence from the accounts, and its road to a card."""
import copy, json, time
import numpy as np, pytest
from rm import impulse as I, impulse_live as L, impulse_auto as A, impulse_fast as F, config as C

T0 = 1_800_000_000 // 86400 * 86400; COINS = [f"C{i}" for i in range(14)]; QUIET = dict(log=lambda *a: None)
Q = lambda px=100.0: {c: (px, .0002, False, "X") for c in COINS}
class Ctx:
    tape = {}
    def check(s, *a): return None
def order(coin="C0", tr="COOL_LONG", te=T0, variant="BASE"): return {"trigger": tr, "variant": variant, "coin": coin, "te": te, "m": {}}
def handle(S, orders, now=T0 + 40, q=None): return L.handle(S, orders, now, q or Q(), Ctx(), lambda c: .004, "x")
def step(S, now, px):
    """one 5-minute run: px = {coin: (open, close)} of the bar that just ended"""
    M = {c: np.array([[now - 60, o, max(o, c_), min(o, c_), c_]]) for c, (o, c_) in px.items()}; F.replay(S, M, now, L.walk); L.settle(S, M, {}, now); L.mark(S); return F.update(S, now, **QUIET)

# ── the guarantee ──
def test_one_budget_of_five_percent():
    assert 2 * F.ALPHA + A.ALPHA * sum(A.SHARE.values()) + .00233 < .05 and F.NEED == pytest.approx(560) and F.NEED2 == pytest.approx(80) and len(F.FAMILIES) == 7 and F.need("Gen2") == F.NEED2 and F.need("Cool") == F.NEED
def test_families_hold_every_base_arm_once_and_nothing_else():
    got = [a for v in F.CORE_ARMS.values() for a in v]; assert [len(F.CORE_ARMS[f]) for f in F.FAMILIES] == [12] + [6] * 6 and len(F.CORE_ARMS["Gen2"]) == 12 and len(set(got)) == len(got) == 60
    assert not any(I.ARMS[a]["combo"] or I.ARMS[a]["variant"] != "BASE" or I.ARMS[a]["trigger"].startswith("CHAIR") for a in got)
@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_a_bettor_without_an_edge_rarely_gets_rich_at_any_moment(sign):
    g = np.random.default_rng(1); N = 1500; hit = {5: 0, 20: 0}
    for _ in range(N):
        x = np.clip(g.standard_t(3, 500) * .12, -1, 1); w = np.cumprod(1 + sign * np.array(F.STAKES)[None] * x[:, None], 0).mean(1).max()
        for k in hit: hit[k] += w >= k
    assert hit[5] / N <= 1 / 5 and hit[20] / N <= 1 / 20
def test_bet_is_never_below_zero_and_pays_when_right():
    w = [1.0] * 5; assert min(F.bet(w, -1.0)) > 0 and F.evidence(F.bet(w, .5)) > 1 > F.evidence(F.bet(w, -.5)) and F.evidence(F.bet(w, -.5, -1.0)) > 1 and min(F.bet(w, -9.0)) == 0
def test_closed_testing():
    assert F.closed({"a": 600, "b": 0, "c": 0}, "a") == 200 and F.closed({"a": 600, "b": 600, "c": 600}, "a") == 600 and F.closed({"a": 5, "b": 900, "c": 900}, "a") == 5
    e = {"a": 900, "b": 1, "c": 1}; assert F.closed(e, "a") <= np.mean(list(e.values()))              # never passes when its family as a whole does not

# ── step 1 ──
def test_a_market_that_simply_moves_is_no_skill():
    S = L.prepare({}, T0); handle(S, [order(), order("C5", "COOL_SHORT")]); F.update(S, T0 + 40, **QUIET); p = 100.0
    for i in range(1, 40): step(S, T0 + 300 * i, {c: (p, p * 1.001) for c in COINS}); p *= 1.001
    assert F.evidence(S["fast"]["fam"]["Cool"]["w"]) == pytest.approx(1.0, abs=1e-6) and S["fast"]["fam"]["Cool"]["done"] == 2
@pytest.mark.parametrize("tr,move", [("COOL_LONG", 1.001), ("COOL_SHORT", .999)])
def test_skill_shows_on_both_sides_and_counts_once(tr, move):
    S = L.prepare({}, T0); handle(S, [order(tr=tr)]); F.update(S, T0 + 40, **QUIET); p = 100.0; assert len(S["fast"]["probes"]) == 4 and S["fast"]["fam"]["Cool"]["n"] == 1          # not 3 exits, not 2 leverages
    for i in range(1, 60): step(S, T0 + 300 * i, {c: (p, p * move) if c == "C0" else (100.0, 100.0) for c in COINS}); p *= move
    X = S["fast"]["fam"]["Cool"]; assert F.evidence(X["w"]) > 1.05 and X["done"] == 1 and X["score"] == pytest.approx(.008, abs=2e-4) and not S["fast"]["groups"] and not S["fast"]["probes"]
def test_the_lot_never_sees_a_price():
    a, b = L.prepare({}, T0), L.prepare({}, T0); handle(a, [order()], q=Q(100.0)); handle(b, [order()], q={c: (50.0 + i, .0002, False, "X") for i, c in enumerate(COINS)})
    drawn = lambda S: [p["coin"] for p in S["fast"]["probes"]]; assert drawn(a) == drawn(b) and len(set(drawn(a))) == 4 and drawn(a)[0] == "C0"
def test_only_base_signals_are_followed():
    S = L.prepare({}, T0); handle(S, [order("C1", "SQZ_LONG", variant="X6"), order("C2", "CHAIR_LONG")]); assert not (S.get("fast") or {}).get("probes"); handle(S, [order("C1", "SQZ_LONG")]); assert S["fast"]["fam"]["Impulse"]["n"] == 1

# ── step 2 ──
def test_the_stake_is_fixed_before_the_step():
    S = L.prepare({}, T0); handle(S, [order()]); F.update(S, T0 + 40, **QUIET); up, dn = copy.deepcopy(S), copy.deepcopy(S); D = S["fast"]["arms"]["COOL_LONG|BASE|MID"]["D"]; assert D >= 1
    w0 = S["fast"]["arms"]["COOL_LONG|BASE|MID"]["w"]; r = {}
    for k, m in (("up", 1.002), ("dn", .998)):
        X = up if k == "up" else dn; step(X, T0 + 300, {c: (100.0, 100.0 * m) for c in COINS}); r[k] = [(a / b - 1) / s for a, b, s in zip(X["fast"]["arms"]["COOL_LONG|BASE|MID"]["w"], w0, F.STAKES)]; assert np.ptp(r[k]) < 1e-9
    assert r["up"][0] == pytest.approx(-r["dn"][0], rel=.01)                                       # the same size either way
def test_every_cent_of_a_trade_reaches_both_ledgers():
    S = L.prepare({}, T0); handle(S, [order()]); a = "COOL_LONG|BASE|MICRO"; F.update(S, T0 + 40, **QUIET); p = next(q for q in S["open"] if q["arm"] == a); fv, fl, fb = p["fv"], p["fl"], p["fb"]; got = [fv, fl]
    real = F._accounts
    for i, (o, c) in enumerate(((100, 100.2), (100.2, 100.1), (100.1, 99.0)), 1):
        now = T0 + 300 * i; M = {k: np.array([[now - 60, o, max(o, c), min(o, c), c]], float) for k in COINS}; L.settle(S, M, {}, now); L.mark(S)
        for arm, x, xl in S["fast"].get("buf", []):
            if arm == a: got[0] += x * fb; got[1] += xl * fb
        q = next((q for q in S["open"] if q["arm"] == a), None); before = (q["fv"], q["fl"]) if q else None; F.update(S, now, **QUIET)
        if q: got[0] += q["fv"] - before[0]; got[1] += q["fl"] - before[1]
    c = next(c for c in S["closed"] if c["arm"] == a); assert got == pytest.approx([c["r"], c["r"]], abs=2e-6) and c["how"] == "stop"
    assert min(S["fast"]["arms"][a]["w"]) > 0                                                      # a full stop never costs more than the stake

# ── beside the accounts, never in them ──
def test_the_accounts_do_not_notice_the_reader(monkeypatch):
    def play(on):
        S = L.prepare({}, T0); g = np.random.default_rng(0); p = {c: 100.0 for c in COINS}
        for i in range(1, 80):
            now = T0 + 300 * i; new = {c: v * np.exp(.003 * g.standard_normal()) for c, v in p.items()}; bars = {c: (p[c], new[c]) for c in COINS}; p = new
            step(S, now, bars) if on else (L.settle(S, {c: np.array([[now - 60, o, max(o, k), min(o, k), k]]) for c, (o, k) in bars.items()}, {}, now), L.mark(S))
            if i % 5 == 0: L.handle(S, [order(COINS[i % 14], ("COOL_LONG", "SQZ_LONG", "KYLE_SHORT")[i % 3], now)], now, {c: (v, .0002, False, "X") for c, v in p.items()}, Ctx(), lambda c: .01, "x")
        return S
    a = play(True); monkeypatch.setattr(F, "follow", lambda *k: False); b = play(False); strip = lambda S: ([{k: v for k, v in p.items() if k not in ("fv", "fl", "fb")} for p in S["open"]], S["closed"], S["arms"])
    assert len(a["closed"]) > 20 and json.dumps(strip(a), default=float) == json.dumps(strip(b), default=float)
def ready(S, fam="Cool", arm="COOL_LONG|BASE|MICRO"):
    Z = F.prepare(S, T0); X = Z["fam"][fam]; X.update(n=40, days=[1, 2, 3, 4, 5], top=600.0); Z["arms"][arm]["w"] = [6 * 600.0] * 5; x = S["arms"][arm]; x.update(n=12, wins=9, sumR=.05, weeks=[1]); [v.update(logg=.2) for v in x["lev"].values()]; return Z, X, arm
def test_pass_needs_both_steps_and_the_floors():
    S = L.prepare({}, T0); Z, X, a = ready(S); assert F.update(S, T0, **QUIET) == [a] and Z["passed"][a]["p"] <= .025 and F.update(S, T0, **QUIET) == []
    for spoil in (dict(top=559.0), dict(n=29), dict(days=[1, 2, 3, 4])): S = L.prepare({}, T0); Z, X, a = ready(S); X.update(spoil); assert F.update(S, T0, **QUIET) == []
    S = L.prepare({}, T0); Z, X, a = ready(S); Z["arms"][a]["w"] = [5 * 600.0] * 5; assert F.update(S, T0, **QUIET) == []                                                             # one of six accounts must carry the whole family
    S = L.prepare({}, T0); Z, X, a = ready(S); S["arms"][a]["n"] = 9; assert F.update(S, T0, **QUIET) == []
def test_a_fast_pass_reaches_needs_you_and_keeps_trading(tmp_path, monkeypatch):
    from rm import challengers as CH, report as RP, truth as TR
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path / "s")); monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {})); S = L.prepare({}, T0); Z, X, a = ready(S); F.update(S, T0, **QUIET); S["at"] = T0; L.save_state(S, str(tmp_path)); R = {}; A.hourly(R, "2026-12-23 00:00", d=str(tmp_path), **QUIET)
    c = RP.needs(R); assert [k["key"] for k in c] == ["impulse:" + A.card(a)] == TR.expected({"referee": R})["needs"] and "fast reader" in c[0]["text"]
    assert S["arms"][a]["status"] == "running" and handle(S, [order()]) == 3; S["arms"][a]["status"] = "passed"; assert L.enter(S, a, {"coin": "C9", "sid": 9}, T0, Q()["C9"], .004, "x")
def test_losing_is_only_a_mark():
    S = L.prepare({}, T0); a = "SQZ_LONG|X6|MID"; F.prepare(S, T0)["arms"][a]["lo"] = [25.0] * 5; S["arms"][a].update(n=12, sumR=-.05); assert F.update(S, T0, **QUIET) == [a] and S["arms"][a]["status"] == "running" and a in F.view(S)["losing"]
def test_view_and_save(tmp_path):
    S = L.prepare({}, T0); handle(S, [order()]); F.update(S, T0, **QUIET); S["at"] = T0; L.save_state(S, str(tmp_path)); T = L.load_state(str(tmp_path)); step(T, T0 + 300, {c: (100.0, 100.1) for c in COINS}); v = json.loads(json.dumps(A.view(T)))["fast"]; assert len(v["rows"]) == 8 and v["need"] == 560 and v["rows"][3]["n"] == 1
