"""The Draft: what it reads, whom it takes, when it is held. Synthetic data only"""
import json, os, re
import pytest
from rm import draft as DR, sheriff as SF
from rm.test_sheriff import Q, k_, m_, nofund, H
T = 1_798_416_000; h0 = T // H; N = [f"C{i}" for i in range(60)]                            # a full hour that is also a draft hour
def mem(born=T - 90 * H, log=(), gap=0): return lambda: ({"born": born, "log": [list(x) for x in log], "crowds": [[T - 5 * H, .1]] * 6}, {**{f"C{i}": {str(h0 - n): 1. for n in range(2, 171)} for i in range(260)}, "BTC": {str(h0 - n): 5e4 for n in range(2, 171 - gap)}})
def feed(names, stop=0, clock=None, tag=0, vol=4e6): return {c: {"k": k_(T, 1.02, vol=vol if c in N else 1e4), "m": m_(T)} for c in names}
days = lambda c: [[0, 0, 1.3]]; rwa = {f"C{i}": 0 for i in range(260)}
def wants(monkeypatch, f): monkeypatch.setattr(DR, "model", lambda: {"columns": SF.model()["columns"], "actions": SF.model()["actions"]}); monkeypatch.setattr(DR, "predict", f)
def held(monkeypatch, S=None, f=lambda x: [0, .006, 0, 0, 0, 0], **k): wants(monkeypatch, f); S = S or DR.fresh(T); return S, DR.draft(S, k.get("q") or Q(), T + 60, T, rwa, k.get("mem") or mem(), 9e18, k.get("get") or feed, days)

def test_a_draft_hour(): assert T % DR.EVERY == 0
def test_the_learner_answers_as_in_the_study():
    C = json.load(open(os.path.join(os.path.dirname(os.path.abspath(DR.__file__)), "draft_check.json"))); assert max(abs(a - b) for x, y in zip(C["x"], C["y"]) for a, b in zip(DR.predict(x), y)) < 1e-6 and len(DR.model()["columns"]) == 37 and {len(A) for A in DR.model()["trees"]} == {5} and DR.model()["actions"] == SF.model()["actions"]
def test_it_reads_every_large_coin_without_any_jump(monkeypatch):
    S, W = held(monkeypatch); assert sorted(w["c"] for w in W) == sorted(N) and all(w["s"] == -1 and w["x"] == [.10, .08, 24] and w["kind"] == "usual" for w in W) and S["read"][1:] == [DR.ASK, 60, 60] and S["vol"]["C1"] > 2e7 > S["vol"]["C99"]
    assert {w["kind"] for w in held(monkeypatch, f=lambda x: [0, .012, 0, 0, 0, 0])[1]} == {"sure"} and held(monkeypatch, f=lambda x: [.0049] * 6)[1] == []
def test_the_quirk_of_the_study_is_kept(monkeypatch):
    seen = []; col = SF.model()["columns"]; held(monkeypatch, f=lambda x: seen.append(dict(zip(col, x))) or [0] * 6); r = seen[0]; assert r["move"] == 0 and r["step"] == 0 and r["rel24"] == -r["mid24"] and r["last1"] == pytest.approx(.02) and r["midcrowd"] == .1 and r["relcrowd"] == pytest.approx(r["crowd"] - .1)
def test_jumps_of_this_hour_are_counted_once(monkeypatch):
    seen = []; col = SF.model()["columns"]; get = lambda n, *a, **k: {c: {"k": k_(T, 1.25 if c == "C3" else 1.02, vol=4e6 if c in N else 1e4), "m": m_(T)} for c in n}
    for log in ((), [(T, "C3", .2)]): held(monkeypatch, f=lambda x: seen.append(dict(zip(col, x))) or [0] * 6, get=get, mem=mem(log=log)); assert seen[-1]["ups24"] == 1
def test_too_little_answered_means_no_draft(monkeypatch):
    for k in (dict(get=lambda n, *a, **k: {c: v for c, v in feed(n).items() if c in N[:30]}), dict(mem=mem(gap=30)), dict(get=lambda n, *a, **k: {c: {**v, "m": []} for c, v in feed(n).items()})):
        with pytest.raises(RuntimeError): held(monkeypatch, **k)
def test_three_days_of_looking_first(monkeypatch): S, W = held(monkeypatch, mem=mem(born=T - 60 * H)); assert W == [] and len(S["notes"]) == 8 and "would have shorted" in S["notes"][0]["text"]
def test_eight_places_the_surest_first_one_a_coin():
    S = DR.fresh(T); W = [{"c": f"C{i}", "s": -1, "x": [.10, .08, 24], "sure": .005 + i / 1e4, "kind": "usual", "why": ""} for i in range(10)]; DR.enter(S, Q(), T + 200, W + [dict(W[9])], T, lambda *a: [[T, 1.001, 1, 1, 1]])
    assert [p["c"] for p in S["open"]] == [f"C{i}" for i in range(9, 1, -1)] and S["open"][0]["stake"] == 18.75 and S["open"][0]["out"] == T + 24 * H and S["fills"][0][3] == pytest.approx(-(.9995 / 1.001 - 1), abs=1e-6) and S["fills"][0][3] > 0
class World:
    def __init__(s): s.now = T + 60; s.n = 0; s.down = False; s.q = Q()
    def fetch(s, p, **q): return [{"symbol": f"{c}USDT", "isRwa": "NO"} for c in s.q] if p == "contracts" else [{"symbol": f"{c}USDT", "bidPr": str(v[0]), "askPr": str(v[1]), "indexPrice": str(v[0]), "usdtVolume": str(v[3]), "fundingRate": "0"} for c, v in s.q.items()]
    def get(s, n, *a, **k): s.n += 1; return {} if s.down else feed(n)
    def run(s, S): return DR.run(S, s.now, mem(), s.fetch, s.get, lambda c, g, a, b: [], nofund, days, lambda: s.now)
def test_held_twice_a_day_tried_again_and_missed_when_late(monkeypatch):
    wants(monkeypatch, lambda x: [0, .006, 0, 0, 0, 0]); w = World(); w.down = True; S = w.run(None); assert "draft" in S["errors"] and S["hour"] < T; w.down = False; w.now += 300; S = w.run(S); assert S["hour"] == T and len(S["open"]) == 8 and not S["errors"] and S["missed"] == 0
    n = w.n; w.now += 300; S = w.run(S); assert w.n == n; w.now = T + 36 * H + 1600; S = w.run(S); assert S["missed"] == 3 and w.n == n and S["hour"] == T + 36 * H; V = DR.view(S); json.dumps(V); assert V["next_"] == T + 48 * H and DR.health({"draft": V}, V["at"] + 60)[0] and not DR.health({"draft": V}, V["at"] + 9000)[0] and not DR.health({})[0]
def test_born_between_two_drafts_misses_nothing(): w = World(); w.now = T + 5 * H; S = w.run(None); assert S["missed"] == 0 and w.n == 0 and S["hour"] == T
def test_a_trade_pays_like_surest_first():
    S = DR.fresh(T); q = Q(C1=(1., 1., 0., 5e6, 0.)); DR.enter(S, q, T + 120, [{"c": "C1", "s": -1, "x": [.10, .08, 24], "sure": .02, "kind": "sure", "why": ""}], T, lambda *a: []); SF.follow(S, q, T + 600, lambda c, g, a, b: [[t, .85, .85, .85, .85] for t in range(int(a), int(b), 60)], nofund); c = S["closed"][0]; assert c["how"] == "target" and c["r"] == pytest.approx(.10 - 4 * SF.FEE - .0002, abs=1e-6) and S["eq"] == round(500 + 18.75 * 5 * c["r"], 2)
def test_its_job_and_who_reads_it():
    d = os.path.dirname(os.path.abspath(DR.__file__)); y = open(os.path.join(os.path.dirname(d), ".github/workflows/fast.yml")).read(); job = re.split(r"\n  [a-z]+:\n", y[y.index("\n  draft:") + 1:])[0]; assert "secrets" not in job and "needs:" not in job and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {"draft"} and "continue-on-error: true" in job
    src = open(DR.__file__).read(); assert not any(w in src for w in ("BINANCE", "RM_RELAY", "realcopy", "push"))
    for f in ("realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast"): assert not re.search(r"import draft|rm\.draft", open(os.path.join(d, f + ".py")).read())
