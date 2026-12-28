"""The duels: who meets whom, when a pot is lost, when a duel ends. Synthetic data only"""
import json, os, re
import pytest
from rm import pots as P
H, T = 3600, 2_113_776_000; N = "ABCDEFGHJK"
Q = lambda **k: {**{c: (1., 1., 0., 5e6, 0.) for c in N}, **{f"X{i}": (1., 1., 0., 5e6, 0.) for i in range(200)}, **k}
rows = lambda q: [{"symbol": f"{c}USDT", "bidPr": str(v[0]), "askPr": str(v[1]), "indexPrice": "1", "usdtVolume": str(v[3]), "fundingRate": "0"} for c, v in q.items()]
def board(t=T, top=.05): return {"t": t, "L": [[c, top - i / 1000] for i, c in enumerate("ABCDEF")], "S": [[c, top - i / 1000] for i, c in enumerate("AGHJKXYZ")]}
def S0(sure=.02): S = P.fresh(T - 100); S["scores"] = [[T - 90 * 86400 + 1 + i * 43200, sure] for i in range(170)]; return S
ask = lambda c: [[1e6, 20, .02]]; nofund = lambda *a: 0.; flat = lambda c, g, a, b: []
def path(**end): return lambda c, g, a, b: [[t, end.get(c, 1.)] + [end.get(c, 1.)] * 3 for t in range(int(a), int(b), 60)]
def go(S, t, b=None, bars=flat, q=None, fund=nofund): return P.run(S, T + t, lambda: {"board": b}, lambda p, **k: rows(q or Q()), bars, fund, ask)
def test_pairs_are_the_surest_and_never_share_a_coin():
    S = go(S0(), 300, board()); assert [(p["L"], p["S"]) for p in S["open"]] == [("A", "G"), ("B", "H"), ("C", "J"), ("D", "K")] and all(p["usd"] == 500 and p["out"] == T + 72 * H for p in S["open"])        # A leads both lists: it is bought; X, Y, Z cannot be traded
    assert go(S, 600, board())["open"] == S["open"] or len(go(S, 600, board())["open"]) == 4
def test_only_the_best_quarter_of_ninety_days():
    S = S0(); S["scores"] = [[x[0], .2 if i % 2 else 0.] for i, x in enumerate(S["scores"])]; S = go(S, 300, board()); assert not S["open"] and S["last"][1] == 50 and S["scores"][-1] == [T, pytest.approx(.099)]
def test_six_pots_at_most_and_a_coin_once():
    S = go(S0(), 300, board()); b = board(T + 12 * H); b["L"] = [[f"X{i}", .05] for i in range(6)]; b["S"] = [["G", .05]] + [[f"X{i}", .05] for i in range(10, 15)]; S = go(S, 12 * H + 300, b); assert len(S["open"]) == 6 and ("X1", "X10") in [(p["L"], p["S"]) for p in S["open"]] and S["full"] == 3
def test_no_stop_but_the_pot_can_be_lost_and_never_more():
    S = go(S0(), 300, board()); S = go(S, 3600, bars=path(G=1.25)); assert len(S["open"]) == 4 and not S["closed"]                              # 12.5% against: still waiting
    S = go(S, 7200, bars=path(G=2.8)); c = S["closed"][0]; assert c["how"] == "pot lost" and c["r"] == pytest.approx(-1 / 6, abs=1e-5) and S["dead"] == 1 and S["eq"] == pytest.approx(500 - 500 / 6, abs=.01)
def test_target_and_time():
    S = go(S0(), 300, board()); S = go(S, 3600, bars=path(A=1.25)); c = S["closed"][0]; assert c["how"] == "target" and c["r"] == pytest.approx((1.25 / 1.0005 - 1 - (1 / .9995 - 1)) / 2 - .0012 - .0005, abs=1e-6)
    S = go(S, 72 * H + 600, bars=path(B=1.02), fund=lambda c, a, b: .01 if c == "H" else 0.); assert [x["how"] for x in S["closed"]] == ["target"] + ["time"] * 3 and not S["open"]; b = next(x for x in S["closed"] if x["L"] == "B"); d = next(x for x in S["closed"] if x["L"] == "C"); assert b["r"] - d["r"] == pytest.approx(.01 / 1.0005 + .005, abs=2e-5) and b["exit"] == T + 72 * H   # the short of H earns its toll
def test_late_drafts_silence_and_too_few_prices():
    S = go(S0(), 3000, board()); assert not S["open"] and S["missed"] == 1; S = P.run(S0(), T + 300, lambda: 1 / 0, lambda p, **k: rows(Q()), flat, nofund, ask); assert "The Draft" in S["errors"]
    with pytest.raises(RuntimeError): P.run(S0(), T, lambda: {}, lambda p, **k: rows({"A": (1, 1, 0, 1, 0)}))
def test_a_coin_that_vanishes_is_closed_at_its_last_price(): S = go(S0(), 300, board()); q = Q(); q.pop("A"); S = go(S, 76 * H, q=q); assert all(c["how"] == "late" for c in S["closed"]) and len(S["closed"]) == 4
def test_seed_page_health():
    S = P.fresh(1_798_600_000); assert len(S["scores"]) > 100; S = go(S0(), 300, board()); V = P.view(S); json.dumps(V); assert P.health({"pots": V}, V["at"] + 60)[0] and not P.health({"pots": V}, V["at"] + 9000)[0] and not P.health({})[0]
def test_the_draft_hands_over_its_board(monkeypatch):
    from rm import test_draft as D
    S, W = D.held(monkeypatch, f=lambda x: [.001, .006, .002, 0, 0, 0]); acts = D.SF.model()["actions"]; l, s = (max(v for v, a in zip([.001, .006, .002, 0, 0, 0], acts) if a[0] == z) for z in (1, -1)); B = S["board"]; assert B["t"] == D.T and B["n"] == 60 and len(B["L"]) == len(B["S"]) == 15 and B["L"][0][1] == l and B["S"][0][1] == s
def test_its_job_and_who_reads_it():
    d = os.path.dirname(os.path.abspath(P.__file__)); y = open(os.path.join(os.path.dirname(d), ".github/workflows/fast.yml")).read(); job = re.split(r"\n  [a-z]+:\n", y[y.index("\n  pots:") + 1:])[0]; assert "secrets" not in job and "needs:" not in job and set(re.findall(r"HEAD:refs/heads/([a-z-]+)", job)) == {"pots"} and "continue-on-error: true" in job
    for f in ("realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast"): assert not re.search(r"import pots|rm\.pots", open(os.path.join(d, f + ".py")).read())
