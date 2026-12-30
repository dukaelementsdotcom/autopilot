"""The Draft, liquid: the floor, the hour, the walked price, places, and that the original is left alone. Synthetic data only"""
import json, os, re, pytest
from rm import draft as DR, liquid as LQ, sheriff as SF
from rm.test_draft import T, N, H, mem, days, rwa, wants
from rm.test_sheriff import Q as Q_, k_, m_, nofund
def B(mid=1., spr=.001, usd=1e6, n=5): h = mid * spr / 2; return [[mid - h - i * mid * .001, usd / mid] for i in range(n)], [[mid + h + i * mid * .001, usd / mid] for i in range(n)]
class World:
    """a clock that jumps when the lane sleeps, a feed that knows only finished hours, Bitget's running minutes"""
    def __init__(s, start=T - 900, slow=0): s.now = start; s.asked = []; s.slow = slow; s.books = {}; s.tags = []
    def clock(s): return s.now
    def sleep(s, x): s.now += x
    def fetch(s, p, **q):
        s.asked.append((p, s.now, q))
        if p == "contracts": return [{"symbol": c + "USDT", "isRwa": "NO"} for c in Q_()]
        if p == "tickers": return [{"symbol": c + "USDT", "bidPr": v[0], "askPr": v[1], "indexPrice": 0, "usdtVolume": v[3], "fundingRate": 0} for c, v in Q_().items()]
        return []
    def get(s, names, stop, clock, tag=0): s.tags.append((tag, s.now)); s.now += s.slow; return {c: {"k": [x for x in k_(T, 1.02, vol=4e6 if c in N else 1e4) if x[0] < T - H], "m": m_(T)} for c in names}
    def book(s, c): s.asked.append(("book", s.now, c)); return s.books.get(c) or B()
    def entry(s, **k): return LQ.entry(T, k.get("memory") or mem(), {"vol": {}, "cold": {}}, s.clock, s.sleep, s.fetch, s.get, days, s.book)
@pytest.fixture
def world(monkeypatch):
    wants(monkeypatch, lambda x: [0, .006, 0, 0, 0, 0]); monkeypatch.setattr(LQ.I, "many", lambda jobs, stop, workers=6: {k: f() for k, f in jobs.items()}); return World()

def test_the_order_goes_out_at_the_hour_and_nothing_later_is_read_before_it(world):
    E = world.entry(); assert E["error"] is None and E["at"] == T and len(E["W"]) == len(N)
    assert world.tags == [(f"{T}-early", T - LQ.READ)]                                                      # the slow reading at :53, under its own name in the relay's cache
    assert max(t for p, t, _ in world.asked) == T and sum(p == "book" and t == T for p, t, _ in world.asked) == len(N)
    assert all(q["endTime"] <= T * 1000 for p, _, q in world.asked if p == "candles")
def test_started_too_late_it_leaves_the_originals_limits_alone(world):
    world.now = T - LQ.SHUT + 1; E = world.entry(); assert "without disturbing" in E["error"] and not world.tags and not E["W"]
def test_coins_that_did_not_answer_are_asked_once_more_but_never_late(world):
    first = world.get
    def patchy(names, stop, clock, tag=0): X = first(names, stop, clock, tag); return {c: v for c, v in X.items() if c not in ("C1", "C2")} if tag.endswith("early") else X
    world.get = patchy; E = world.entry(); assert E["again"] == [2, 2] and {"C1", "C2"} <= {w["c"] for w in E["W"]} and [t for t, _ in world.tags] == [f"{T}-early", f"{T}-early2"]
    late = World(slow=LQ.READ - LQ.SHUT + 5); first = late.get; late.get = patchy; E = late.entry(); assert E["again"] == [2, 0] and len(late.tags) == 1 and E["at"] == T
def test_a_slow_day_is_missed_not_made_up(world):
    world.slow = LQ.READ + 200; E = world.entry(); assert E["error"] and E["at"] is None or E["at"] - T <= LQ.LATEST or "after the hour" in E["error"]
def test_the_floor_is_measured_on_bitget_the_middle_of_five_looks(world):
    world.books = {"C1": B(spr=.0016), "C2": B(spr=.0014)}; seen = []; E0 = world.book
    def flicker(c):
        b = E0(c)
        if c == "C3": seen.append(1); return B(spr=.0030 if len(seen) in (2, 4) else .0010)
        return b
    world.book = flicker; W = {w["c"]: w for w in world.entry()["W"]}
    assert "spread" in W["C1"]["no"] and not W["C2"]["no"] and not W["C3"]["no"] and "in" not in W["C1"]
def test_twenty_five_million_a_day_on_binance(world, monkeypatch):
    monkeypatch.setattr(LQ, "VOLUME", 1e12); assert all("on Binance" in w["no"] for w in world.entry()["W"])
def test_walking_the_book():
    b = ([[99., 10], [98., 100]], [[101., 10], [102., 100]]); assert LQ.walk(b, 1, 1010) == pytest.approx(.01) and LQ.walk(b, -1, 990) == pytest.approx(.01)
    assert LQ.walk(b, 1, 2030) == pytest.approx((1010 * .01 + 1020 * .02) / 2030) and LQ.walk(b, 1, 1e6) is None and LQ.spread(b) == pytest.approx(.02)
def test_the_running_hour_is_built_from_bitgets_minutes_in_binances_units():
    t0 = T - 26 * H; k = [[t0 + i * H, 10., 10., 10., 10., 100., 60.] for i in range(25)]; h1 = [[(t0 + i * H) * 1000, 0, 0, 0, 5., 10.] for i in range(25)]; M = [[(T - H + 60 * i) * 1000, 5 + .01 * i, 5.6 if i == 9 else 5 + .01 * i, 4.9 if i == 3 else 5 + .01 * i, 5 + .01 * i, .5] for i in range(58)]
    o, hi, lo, c, v, buy = LQ.last_bar(k, [[T - 1800, 1, 1, 1, 1, 3.]], T, M, h1, 5.5)[1:]; assert (o, hi, lo, c) == pytest.approx((10., 11.2, 9.8, 11.)) and v == pytest.approx(.5 * 60 * 10) and buy / v == pytest.approx(.75)
    x = LQ.last_bar(k, [], T, [], [], 11.); assert x[0] == T - H and x[1:5] == [10., 11., 10., 11.] and x[5:] == [100., 60.]
def E_(n=3, hour=T, at=None, **k): return {"hour": hour, "at": at or hour + .3, "read": [1, 2, 3, n], "error": None, "ten": [1.] * 10, "W": [{"c": f"C{i}", "s": -1, "x": [.1, .08, 24], "sure": .01 - i * .001, "kind": "sure", "vol": 5e7, "spr": .001, "no": None, "in": .999, "mid": 1., "walk": [[u, .001] for u in LQ.SIZES], **k} for i in range(n)]}
tick = lambda p, **q: [{"symbol": c + "USDT", "bidPr": v[0], "askPr": v[1], "indexPrice": 0, "usdtVolume": v[3], "fundingRate": 0} for c, v in Q_().items()]
def go(S, now, L, bars=lambda *a: []): return LQ.run(S, now, lambda: L, tick, bars, nofund)
def test_eight_places_the_surest_first_and_each_entry_once():
    S = go(LQ.fresh(T - 60), T - 60, []); assert S["hour"] == T - LQ.EVERY and not S["missed"]
    S = go(S, T + 200, [E_(10)]); assert [p["c"] for p in S["open"]] == [f"C{i}" for i in range(8)] and S["open"][0]["in"] == .999 and S["open"][0]["seen"] == T and S["drafts"] == 1
    S = go(S, T + 500, [E_(10)]); assert len(S["open"]) == 8 and S["drafts"] == 1
def test_the_first_minute_counts():
    S = go({**LQ.fresh(T - 60), "hour": T - LQ.EVERY}, T + 200, [E_(1)]); S = go(S, T + 400, [], lambda c, g, a, b: [[T, 1., 1., .85, .9]] if c == "C0" else [[a, 1., 1., 1., 1.]]); assert S["closed"][0]["how"] == "target" and S["n"] == 1
def test_refused_missed_and_silent_drafts():
    S = {**LQ.fresh(T - 60), "hour": T - LQ.EVERY}; A = go(S, T + 200, [E_(2, no="its spread on Bitget is 0.18%")]); assert not A["open"] and A["floor"] == 2
    assert go(S, T + 200, [{**E_(0), "error": "x", "at": None}])["missed"] == 1 and go(S, T + 600, [])["missed"] == 0 and go(S, T + DR.LATE + 60, [])["missed"] == 1
    def down(): raise OSError
    X = LQ.run(S, T + DR.LATE + 60, down, tick, lambda *a: [], nofund); assert X["errors"] and not X["missed"]                                    # GitHub silent: not called a miss
def test_page_and_health():
    V = LQ.view(go(LQ.fresh(T), T + 60, [])); json.dumps(V); assert LQ.health({"liquid": V}, V["at"] + 60)[0] and not LQ.health({"liquid": V}, V["at"] + 9000)[0] and not LQ.health({})[0]
def test_its_jobs_and_the_untouched_original():
    d = os.path.dirname(os.path.abspath(LQ.__file__)); w = os.path.join(os.path.dirname(d), ".github/workflows/"); y = open(w + "fast.yml").read()
    for n in ("liquid", "fivexl"): job = re.split(r"\n  [a-z]+:\n", y[y.index(f"\n  {n}:") + 1:])[0]; assert "secrets" not in job and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {n} and f"rm.{n}\n" in job and "continue-on-error: true" in job
    z = open(w + "liquid.yml").read(); assert "secrets" not in z and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", z)) == {"liquidin"}
    for f in ("liquid", "fivexl"): assert not any(x in open(os.path.join(d, f + ".py")).read() for x in ("BINANCE", "RM_RELAY", "realcopy", "push"))
    for f in ("draft", "fivex", "sheriff", "realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast"): assert not re.search(r"rm\.liquid|import liquid|fivexl", open(os.path.join(d, f + ".py")).read())
