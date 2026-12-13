"""Phase E (e): the one gatekeeper - every stopping rule named once, one decision record per call, harmony + conflict checks."""
import types, numpy as np
from rm import gatekeeper as GK, referee as RF

def _setup(n=40, seed=0, nfam=4):
    rng = np.random.default_rng(seed); t0 = (1_797_000_000 // 3600) * 3600
    J = types.SimpleNamespace(O=np.full(n, 100.0), t=np.full(n, t0), coin=np.array([f"C{k}" for k in range(n)]), dvol=np.full(n, 0.02))
    names = ("trend", "flow", "mood", "positioning", "volatility", "leverage", "realmoney", "invented", "similar")[:nfam]
    fams = lambda: {f: rng.uniform(0.55, 0.72, n) for f in names}
    S = {s: {"prob": rng.uniform(0.5, 0.85, n), "fams": fams(), "unfamiliar": rng.random(n) < 0.15} for s in ("long", "short")}
    B = {"sides": {s: {"base": 0.62, "margin": 0.04, "live": True, "off": False, "order": []} for s in ("long", "short")}}
    R = {"regimeOverride": {"long": {"down-wild": {"live": False}}}, "squeeze": {"atT": __import__("time").time(), "wave": True, "fed": []}}
    REG = {int(t0): "down-wild"}
    return J, B, S, R, REG, np.arange(n)

def test_every_rule_named_once_and_brakes_only_stop():
    homes = [g["home"] for g in GK.GATES.values()]
    assert len(homes) == len(set(homes))                                       # one place per rule
    assert all(GK.GATES[n]["kind"] == GK.JUDGEMENT for n in GK.ORDER)
    assert {n for n, g in GK.GATES.items() if g["kind"] == GK.SAFETY} == {"staleData", "liquidity", "paperKill", "realGuards"}
    assert "NOT been moved" in GK.STATUS                                       # honest: catalogued + recorded, decisions not moved yet

def test_record_agrees_with_the_decision_for_every_call():
    """CONSISTENCY (owner's harmony rule): the record and the decision can never disagree about the same call. Exercised on settings
    where both sides produce graded calls, 9 families, a raised live bar (adj > 0) and a proven side, plus the blocked settings."""
    n_graded = 0
    for seed in range(30):
        for blocked in (False, True):
            J, B, S, R, REG, rows = _setup(n=60, seed=seed, nfam=9)
            if not blocked: R = {"regimeOverride": {"short": {"down-wild": {"live": True}}}, "adapt2": {"long": {"marginAdj": 0.05}, "short": {"marginAdj": -0.02}}}
            K = RF._cands(J, B, R, None, {**RF.V2_CFG, "odds": "recal"}, rows, S, REG)
            GK.record(R, K, J, rows, rows, int(J.t[0]))
            for side, k in K.items():
                for pos in rows:
                    allpass = all(bool(np.asarray(k["gates"][n])[pos]) for n in k["gates"])
                    assert allpass == (k["grade"][pos] is not None), (seed, blocked, side, pos)
                    n_graded += k["grade"][pos] is not None
    assert n_graded > 100                                                      # the test really sees graded calls

def test_blocked_settings_are_recorded():
    J, B, S, R, REG, rows = _setup()
    K = RF._cands(J, B, R, None, {**RF.V2_CFG, "odds": "recal"}, rows, S, REG); rec = GK.record(R, K, J, rows, rows, int(J.t[0]))
    assert rec["stoppedCount"]["sideSwitch"] > 0 and rec["stoppedCount"]["squeeze"] > 0

def test_conflict_check_counts_each_market_move_once():
    J, B, S, R, REG, rows = _setup(n=60, nfam=9)
    R["adapt2"] = {}
    K = RF._cands(J, B, R, None, {**RF.V2_CFG, "odds": "recal"}, rows, S, REG)
    for h in range(3): GK.record(R, K, J, rows, rows, int(J.t[0]) + h * 3600)      # the same calls three hours running = one market move each
    scored = [{"coin": c[0], "side": c[1], "t": int(J.t[0]), "y": 0, "ret": -0.02} for c in R["gate"]["log"][0][1]]
    res = GK.conflict_check(R, scored=scored, force=True)
    assert res["conflicts"] == len({(c[0], c[1]) for c in R["gate"]["log"][0][1] if c[4] and c[4] != "ladder"}) > 0
    assert any(v["perDay"] is not None and v["perDay"] < 0 for v in res["gates"].values())
    assert GK.conflict_check(R, scored=scored) is res                          # not again within the week
    b = GK.board(R); assert len(b["gates"]) == len(GK.GATES) and b["conflicts"] and "NOT" in b["status"]
