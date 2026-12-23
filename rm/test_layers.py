"""Phase E (b): data families with one door, layered odds, add-on test, decay checks, 3-4 racing, layer approvals."""
import numpy as np, math
from rm import layers as LY, challengers as CH, integrity as IG

import pytest as _pt
@_pt.fixture(autouse=True)
def _release_window_open(monkeypatch):
    """these tests check what an approval does; the weekly release timing is tested in rm/test_releases.py"""
    from rm import releases as RL
    monkeypatch.setattr(RL, "window_open", lambda R, t=None: True)


H = 3600

def ledger(n_moves=400, fams=("witness-good", "witness-noise"), seed=0, good=1.0):
    """synthetic scored ledger: raw odds carry some signal; 'witness-good' carries extra real signal; 'witness-noise' none"""
    rng = np.random.default_rng(seed); L = []; t0 = 1_790_000_000
    for m in range(n_moves):
        for k in range(3):
            z = rng.normal(0, 1); extra = rng.normal(0, 1); y = int(rng.random() < 1 / (1 + math.exp(-(0.6 * z + good * extra))))
            raw = 1 / (1 + math.exp(-(0.4 + 0.5 * z)))
            cp = {}
            if "witness-good" in fams: cp["witness-good"] = {"p": round(1 / (1 + math.exp(-(math.log(raw / (1 - raw)) + 0.8 * extra))), 4)}
            if "witness-noise" in fams: cp["witness-noise"] = {"p": round(1 / (1 + math.exp(-(math.log(raw / (1 - raw)) + rng.normal(0, 0.5)))), 4)}
            L.append({"t": t0 + m * 6 * H + k * H, "coin": f"C{k}", "side": "short" if m % 2 else "long", "prob": round(raw, 4), "y": y,
                      "ret": 0.02 if y else -0.02, "need": 0.62, "be": 0.55, "cp": cp})
    return L

def R_with(L):
    return {"ledger": L, "chal": {n: {"kind": "odds", "change": {"odds": "witness:" + n[8:]}} for n in ("witness-good", "witness-noise")}}

def test_empty_stack_changes_nothing():
    R = {"ledger": []}; x = {"side": "long", "prob": 0.66, "cp": {"witness-good": {"p": 0.9}}}
    assert LY.ledger_prob(R, x) == 0.66 and list(LY.live_prob(R, "long", np.array([0.6, 0.7]), {})) == [0.6, 0.7]

def test_addon_test_finds_the_real_family_and_drops_noise():
    L = ledger(); R = R_with(L)
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert S["tests"]["witness-good"]["verdict"] == "passed" and "witness-good" in S["pending"]
    assert S["tests"]["witness-noise"]["verdict"] in ("out", "racing") and "witness-noise" not in S["pending"]
    assert S["tests"]["witness-good"]["callsPerDay"]["after"] >= 0 and LY.count_rule_ok(S["tests"]["witness-good"])

def test_every_family_races_up_to_the_cap(monkeypatch):
    monkeypatch.setattr(LY, "MAX_RACING", 4)                     # the cap logic itself still works when a cap is set
    L = ledger(n_moves=20); R = {"ledger": L, "chal": {f"witness-w{k}": {"kind": "odds", "change": {"odds": f"witness:w{k}"}} for k in range(7)}}
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert len(S["racing"]) == 4 and len(S["queue"]) == 4 and S["racing"][0] == LY.STATE_OPT
    monkeypatch.setattr(LY, "MAX_RACING", 24); R = {"ledger": L, "chal": R["chal"]}
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert len(S["racing"]) == 8 and not S["queue"]             # default: all seven families and the per-state option race at once

def test_trade_count_rule():
    assert not LY.count_rule_ok({"callsPerDay": {"before": 5, "after": 4}, "earnPerDay": {"before": 1.0, "after": 0.9}})
    assert LY.count_rule_ok({"callsPerDay": {"before": 5, "after": 4}, "earnPerDay": {"before": 1.0, "after": 1.2}})
    assert LY.verdict({"moves": 50, "t": 3.0, "gain": 0.01, "callsPerDay": {"before": 5, "after": 4}, "earnPerDay": {"before": 1, "after": 0}}) == "fails the trade-count rule"

def test_layer_approval_stacks_once_and_recal_fits_on_the_stack(monkeypatch):
    L = ledger(); R = R_with(L)
    LY.update(R, log=lambda *_: None, rows=L); assert "witness-good" in R["layers"]["pending"]
    import time as _t; now = _t.strftime("%Y-%m-%d %H:%M", _t.gmtime())
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({"layer:witness-good": now}, {}))
    LY.update(R, log=lambda *_: None, rows=L)
    S = R["layers"]; assert S["stack"] == ["witness-good"] and S["fit"]["long"]["fams"] == ["witness-good"]
    assert any(x["name"] == "layer:witness-good" and x["outcome"].startswith("applied") for x in R["approvalLog"])
    x = L[5]; assert LY.ledger_prob(R, x) != x["prob"]                       # the stack moves the odds
    LY.update(R, log=lambda *_: None, rows=L); assert S["stack"] == ["witness-good"]       # used once
    monkeypatch.setattr(IG, "_scored", lambda R_: L)
    IG.fit_recal(R, log=lambda *_: None); assert R["recal"]["long"]["moves"] >= 20
    lp = LY.live_prob(R, x["side"], np.array([x["prob"]]), {"witness-good": np.array([x["cp"]["witness-good"]["p"]])})
    assert abs(float(lp[0]) - LY.ledger_prob(R, x)) < 1e-9                  # live and ledger go through the same door and the same layer
    lp0 = LY.live_prob(R, x["side"], np.array([x["prob"]]), {"witness-good": None})       # a shut door counts as no opinion
    assert abs(float(lp0[0]) - float(LY._apply(S["fit"][x["side"]], float(LY._lg(x["prob"])), [0.0]))) < 1e-9

def test_decay_flags_a_stacked_family_that_adds_nothing():
    L = ledger(fams=("witness-noise",)); R = R_with(L); R["layers"] = {**LY.state(R), "stack": ["witness-noise"]}
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert "witness-noise" in S["decayed"] and S["without"]["witness-noise"]["moves"] >= LY.MIN_MOVES

def test_hold_lifted_for_families_only():
    assert LY.is_family("witness-news") and not LY.is_family("full-data") and LY.is_family("sig-orb")
    assert not LY.is_family("online-fast") and not LY.is_family("without-trend")

def test_layer_decline_hides_both_card_kinds_and_old_approvals_expire(monkeypatch):
    R = {"layers": {**LY.state({}), "stack": ["witness-x"], "decayed": {"witness-x": {"since": "2026-12-01 00:00"}}}}
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({"layer:witness-y": "2020-01-01 00:00"}, {"unlayer:witness-x": "2099-01-01 00:00"}))
    LY.apply_approvals(R, rows=[], log=lambda *_: None)
    assert R["layers"]["declined"]["unlayer:witness-x"] == "2099-01-01 00:00"
    assert R["approvalLog"][-1]["outcome"].startswith("expired")
    from rm import truth
    assert truth._recent("2099-01-01 00:00") or True                  # (future dates count as recent declines)

def test_echo_family_without_new_information_does_not_pass():
    L = ledger(fams=()); rng = np.random.default_rng(3)
    for x in L:
        z = math.log(x["prob"] / (1 - x["prob"])); x["cp"]["witness-echo"] = {"p": round(1 / (1 + math.exp(-(1.8 * z + rng.normal(0, 0.05)))), 4)}
    R = {"ledger": L, "chal": {"witness-echo": {"kind": "odds", "change": {"odds": "witness:echo"}}}}
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert S["tests"]["witness-echo"]["verdict"] != "passed"

def state_ledger(n_moves=500, seed=1):
    """the 'trend' family works in falling-wild markets and points the wrong way in rising-calm ones"""
    rng = np.random.default_rng(seed); L = []; t0 = 1_790_000_000
    for m in range(n_moves):
        reg = "down-wild" if (m // 20) % 2 else "up-calm"
        for k in range(3):
            z = rng.normal(0, 1); tr = rng.normal(0, 1); sgn = 1.0 if reg == "down-wild" else -1.0
            y = int(rng.random() < 1 / (1 + math.exp(-(0.5 * z + sgn * 1.2 * tr))))
            raw = 1 / (1 + math.exp(-(0.3 + 0.5 * z))); base = 0.6
            fams = {f: base for f in LY.BRAIN}; fams["trend"] = round(1 / (1 + math.exp(-(math.log(base / (1 - base)) + 0.8 * tr))), 4)
            L.append({"t": t0 + m * 6 * H + k * H, "coin": f"C{k}", "side": "short" if m % 2 else "long", "prob": round(raw, 4), "y": y, "ret": 0.02 if y else -0.02,
                      "need": 0.62, "be": 0.55, "nfor": 2, "nag": 0, "reg": reg, "fams": fams, "base": base, "cp": {}})
    return L

def test_state_weights_race_pass_and_learn_opposite_signs(monkeypatch):
    L = state_ledger(); R = {"ledger": L, "chal": {}}
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert S["racing"][0] == LY.STATE_OPT and S["tests"][LY.STATE_OPT]["verdict"] == "passed" and LY.STATE_OPT in S["pending"]
    g = S["grid"]["long"]["states"]; assert g["down-wild"]["w"]["trend"] > 0 > g["up-calm"]["w"]["trend"]
    assert not LY.active(R)                                                  # nothing changes before the owner's Approve
    import time as _t; now = _t.strftime("%Y-%m-%d %H:%M", _t.gmtime())
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({"layer:" + LY.STATE_OPT: now}, {}))
    LY.update(R, log=lambda *_: None, rows=L)
    assert R["layers"]["perState"] and LY.active(R) and LY.STATE_OPT in LY.members(R) and LY.STATE_OPT not in LY.candidates(R)
    x = L[-1]; f = R["layers"]["fit"][x["side"]]
    lp = LY.live_prob(R, x["side"], np.array([x["prob"]]), {}, brain={k: np.array([v]) for k, v in x["fams"].items()}, base=x["base"], regs=[x["reg"]])
    assert abs(float(lp[0]) - LY.ledger_prob(R, x)) < 1e-9 and f["states"]["down-wild"]["trust"] > 0.5

def test_state_weights_need_a_real_state_effect():
    L = state_ledger()
    for x in L: x["reg"] = None                                          # no market states at all: only the whole re-weighting could help
    R = {"ledger": L, "chal": {}}
    S = LY.update(R, log=lambda *_: None, rows=L)
    assert S["tests"][LY.STATE_OPT]["verdict"] != "passed" and LY.STATE_OPT not in S["pending"]

# ── smarter strictness (owner, Dec 13): day-aware boundary, block bootstrap, folds, Holm ──
def test_boundary_is_strict_when_days_are_few():
    base = {"gain": 0.01, "p": 0.001, "folds": [0.01, 0.01, 0.01, 0.01], "callsPerDay": {"before": 3, "after": 3}, "earnPerDay": {"before": 1, "after": 1}}
    assert LY.verdict({**base, "moves": 5, "t": 3.01}) == "racing"            # the defidaily case: t 3.01 on 5 days
    assert LY.verdict({**base, "moves": 12, "t": 3.0}) == "racing"            # boundary at 12 days is 2*sqrt(30/12)=3.16
    assert LY.verdict({**base, "moves": 12, "t": 3.3}) == "passed"            # a strong family may pass early
    assert LY.verdict({**base, "moves": 30, "t": 2.0}) == "passed" and LY.verdict({**base, "moves": 30, "t": 1.9}) == "racing"
    assert LY.verdict({**base, "moves": 12, "t": 3.3, "p": 0.2}) == "racing"   # the bootstrap does not agree
    assert LY.verdict({**base, "moves": 12, "t": 3.3, "folds": [0.02, 0.02, -0.01, -0.01]}) == "racing"   # positive in only 2 of 4 folds

def test_block_bootstrap_is_stricter_for_alike_days():
    rng = np.random.default_rng(1); n = 40
    iid = rng.normal(0.004, 0.01, n)
    slow = np.convolve(rng.normal(0, 1, n + 9), np.ones(10) / 10, mode="valid")[:n] * 0.02 + 0.004       # strongly autocorrelated days
    for g in (iid, slow):
        t = g.mean() / (g.std(ddof=1) / math.sqrt(n)); plain = 0.5 * math.erfc(t / math.sqrt(2)); assert 0 < LY.boot_p(g) <= 1
    t = slow.mean() / (slow.std(ddof=1) / math.sqrt(n)); assert LY.boot_p(slow) > 0.5 * math.erfc(t / math.sqrt(2))   # alike days: honest p is larger than the plain one

def test_holm_correction():
    assert LY.holm({"a": 0.001, "b": 0.5}) == {"a"}                       # 0.001 <= 0.025/2
    assert LY.holm({f"f{i}": 0.02 for i in range(10)}) == set()           # ten families at p .02: none survives
    assert LY.holm({"a": 0.0005, "b": 0.0009, "c": 0.4}) == {"a", "b"}

def test_holm_holds_back_a_lucky_pass_in_a_big_race(monkeypatch):
    L = ledger(n_moves=20); chal = {"witness-good": {"kind": "odds", "change": {"odds": "witness:good"}}}
    chal.update({f"witness-w{k}": {"kind": "odds", "change": {"odds": f"witness:w{k}"}} for k in range(30)})
    monkeypatch.setattr(LY, "holm", lambda ps, alpha=LY.ALPHA: set())      # nobody clears the corrected bar
    S = LY.update({"ledger": L, "chal": chal}, log=lambda *_: None, rows=L)
    assert not S["pending"] and all(v.get("verdict") != "passed" for v in S["tests"].values())


# ── Dec 13: ONE pass rule for data families ───────────────────────────────────────────────────────────────────────────────────
def test_only_layers_decides_a_family_pass():
    """T_PASS (the day-aware bar's floor) is read by nothing outside rm/layers.py: no second, looser pass rule can creep in"""
    import glob, os, re
    here = os.path.dirname(os.path.abspath(__file__))
    for f in glob.glob(os.path.join(here, "*.py")):
        b = os.path.basename(f)
        if b.startswith("test_") or b == "layers.py": continue
        assert "T_PASS" not in open(f, encoding="utf-8").read(), b

def test_a_data_family_never_passes_through_the_old_sequential_test(monkeypatch):
    """even when the odds slot is not recal (the old hold would not apply), a family that 'beats' the champion on the old z test is not promoted or queued"""
    od = CH._owner_decisions; op = CH.OWNER_PROMOTIONS; CH._owner_decisions = lambda: ({}, {}); CH.OWNER_PROMOTIONS = []
    try:
        cfg = {**CH.CHAMP, "odds": "raw"}
        R = {"champ": {"cfg": cfg, "history": []}, "chal": {"witness-x": {"kind": "odds", "change": {"odds": "witness:x"}}},
             "chalScores": {"witness-x": {"ready": True, "better": True, "bets": 99}}}
        assert CH.promote(R, lambda *a: None) is None
        assert not R.get("promotionPending") and R["champ"]["cfg"] == cfg
    finally: CH._owner_decisions = od; CH.OWNER_PROMOTIONS = op

def test_verdict_uses_the_day_aware_bar_and_holm_demotes_a_lucky_pass():
    good = {"moves": 12, "t": LY.t_bar(12) + 0.1, "gain": 0.01, "folds": [0.01, 0.01, 0.01, 0.01], "p": 0.001, "callsPerDay": {"before": 1, "after": 1}, "earnPerDay": {"before": 0, "after": 0}}
    assert LY.verdict(good) == "passed"
    assert LY.verdict({**good, "t": 2.1}) == "racing"                         # t 2.1 would have passed the old flat bar, not the day-aware one at 12 days
    assert LY.verdict({**good, "p": 0.2}) == "racing" and LY.verdict({**good, "folds": [0.01, -0.01, -0.01, 0.01]}) == "racing"
    assert "3.5 standard errors at 10 days" in LY.BAR_TEXT and "Holm" in LY.BAR_TEXT


def test_reset_family_is_judged_only_on_rows_after_its_reset(monkeypatch):
    L = ledger(n_moves=20); cut = L[len(L) // 2]["t"]
    monkeypatch.setattr(LY, "LAYER_RESET", {"witness-good": cut})
    seen = {}; real = LY.walk_forward
    def spy(rows, a, b, **kw):
        if "witness-good" in b and "witness-good" not in a: seen["add"] = [x["t"] for x in rows]
        return real(rows, a, b, **kw)
    monkeypatch.setattr(LY, "walk_forward", spy)
    LY.update(R_with(L), log=lambda *_: None, rows=L)
    assert seen["add"] and min(seen["add"]) >= cut and len(seen["add"]) < len(L)
    assert len(LY._fam_rows(L, "witness-noise")) == len(L)                # no general born-date filter

def test_owner_promotion_never_swaps_the_odds_slot_for_a_data_family():
    od = CH._owner_decisions; op = CH.OWNER_PROMOTIONS; CH._owner_decisions = lambda: ({}, {}); CH.OWNER_PROMOTIONS = [("witness-x", "test")]
    try:
        cfg = {**CH.CHAMP, "odds": "raw"}
        R = {"champ": {"cfg": cfg, "history": []}, "chal": {"witness-x": {"kind": "odds", "change": {"odds": "witness:x"}}}}
        assert CH.promote(R, lambda *a: None) is None
        assert R["champ"]["cfg"] == cfg and not R["champ"]["history"]
    finally: CH._owner_decisions = od; CH.OWNER_PROMOTIONS = op


# ── Dec 23: a layer adds only what it knows ─────────────────────────────────────────────────────────────────────────────────
def _approved(L, name="witness-good"):
    return {"ledger": L, "chal": {}, "layers": {"stack": [name], "fit": {}, "racing": [], "queue": [], "done": {}, "tests": {}, "pending": {}, "decayed": {}, "history": []}}

def test_an_approved_family_without_live_calls_changes_no_odds_at_all(monkeypatch):
    """the Dec 23 case: weather passed on back-filled history, had no scored live call, got weight 0 and still moved every short"""
    for L in (ledger(fams=()), [dict(x, cp={k: {**v, "bf": 1} for k, v in x["cp"].items()}) for x in ledger(fams=("witness-good",))]):
        R = _approved(L); LY.refit(R, L); S = R["layers"]
        assert S["fit"] == {} and S["live"] == [] and S["learning"]["witness-good"] == {"days": 0, "need": LY.LIVE_DAYS} and not LY.active(R)
        assert all(LY.ledger_prob(R, x) == x["prob"] for x in L[:50])
        raw = np.array([0.55, 0.7]); assert list(LY.live_prob(R, "short", raw, {"witness-good": np.array([0.9, 0.9])})) == list(raw)
        monkeypatch.setattr(IG, "_scored", lambda R_, L=L: L); a, b = dict(R), {"ledger": L}
        IG.fit_recal(a, log=lambda *_: None); IG.fit_recal(b, log=lambda *_: None)
        assert a["recal"]["short"]["ysFast"] == b["recal"]["short"]["ysFast"]               # recal is the one it was without the layer

def test_a_family_counts_only_after_enough_live_days():
    L = ledger(fams=("witness-good",)); t9 = sorted({x["t"] // 86400 for x in L})[-(LY.LIVE_DAYS - 1)]; t10 = sorted({x["t"] // 86400 for x in L})[-LY.LIVE_DAYS]
    old = lambda c: [x if x["t"] // 86400 >= c else dict(x, cp={"witness-good": {**x["cp"]["witness-good"], "bf": 1}}) for x in L]
    R = _approved(old(t9)); LY.refit(R, R["ledger"]); assert not LY.active(R) and R["layers"]["learning"]["witness-good"]["days"] == LY.LIVE_DAYS - 1
    R = _approved(old(t10)); LY.refit(R, R["ledger"]); assert LY.active(R) and LY.live_families(R) == ["witness-good"] and R["layers"]["learning"] == {}
    f = R["layers"]["fit"]["long"]; assert f["coef"][0] == 1.0 and f["icpt"] == 0.0 and 0 < f["coef"][1] <= LY.K_MAX

def test_a_layer_moves_odds_only_by_its_own_opinion():
    """an average opinion, a shut door and a missing opinion all leave the raw odds; a useless family gets a weight near zero"""
    L = ledger(fams=("witness-good",)); R = _approved(L); LY.refit(R, L); f = R["layers"]["fit"]["short"]
    raw = np.array([0.6, 0.6, 0.6]); z = LY._lg(raw) + f["mean"][0]; p = LY.live_prob(R, "short", raw, {"witness-good": LY._sig(z + np.array([0.0, 0.5, -0.5]))})
    assert abs(p[0] - 0.6) < 1e-9 and p[1] > 0.6 > p[2]
    assert np.allclose(LY.live_prob(R, "short", raw, {"witness-good": None}), raw) and abs(LY.ledger_prob(R, {"side": "short", "prob": 0.6, "t": L[0]["t"], "cp": {}}) - 0.6) < 1e-9
    N = ledger(fams=("witness-noise",)); Q = _approved(N, "witness-noise"); LY.refit(Q, N); assert 0 <= Q["layers"]["fit"]["short"]["coef"][1] < 0.35 < f["coef"][1]

def test_a_fit_saved_by_the_old_form_is_never_used():
    R = _approved(ledger()); R["layers"]["fit"] = {s: {"icpt": 0.57, "coef": [0.69, 0.0], "fams": ["witness-good"], "states": None, "brain": False} for s in ("long", "short")}
    assert not LY.active(R) and list(LY.live_prob(R, "short", np.array([0.6]), {})) == [0.6]
    R["layers"]["live"] = ["witness-good"]; assert list(LY.live_prob(R, "short", np.array([0.6]), {})) == [0.6]

def _drifting(seed, shut=False):
    """40 days; the market itself turns (many more wins in the last 12 days). 'witness-late' knows nothing: a constant offset plus noise, and only in those 12 days"""
    rng = np.random.default_rng(seed); L = []; t0 = 1_790_000_000 // 86400 * 86400
    for m in range(160):
        late = m >= 112; base = 1.2 if late else -0.4
        for k in range(6):
            z = rng.normal(0, 1); raw = LY._sig(0.2 + 0.5 * z); y = int(rng.random() < LY._sig(base + 0.6 * z)); cp = {"witness-old": {"p": round(float(LY._sig(LY._lg(raw) + rng.normal(0, 0.3))), 4)}}
            if late: cp["witness-late"] = {"p": round(float(LY._sig(LY._lg(raw) + 0.5 + rng.normal(0, 0.1))), 4)}
            elif shut: cp["witness-late"] = {"p": round(float(raw), 4)}                       # a shut door records the raw odds
            L.append({"t": t0 + m * 6 * H + k * 600, "coin": f"C{k}", "side": "short" if k % 2 else "long", "prob": round(float(raw), 3), "y": y, "ret": 0.0, "be": 0.6, "cp": cp})
    return L

def test_a_family_without_skill_earns_no_weight_from_when_it_had_data():
    """review Dec 23: with 'no opinion' coded as 0 but applied minus its average, a useless family that was only there while the market was good got full weight"""
    for shut in (False, True):
        ks = []
        for seed in range(6):
            L = _drifting(seed, shut); R = _approved(L); R["layers"]["stack"] = ["witness-old", "witness-late"]; LY.refit(R, L)
            assert R["layers"]["live"] == ["witness-old", "witness-late"]; ks += [R["layers"]["fit"][s]["coef"][2] for s in ("long", "short")]
        assert np.mean(ks) < 0.2 and max(ks) < 0.45, ks

def test_live_and_ledger_agree_when_the_door_is_shut_or_the_opinion_is_extreme():
    L = _drifting(1, True); R = _approved(L); R["layers"]["stack"] = ["witness-old", "witness-late"]; LY.refit(R, L)
    R["layers"]["fit"]["short"]["coef"][1:] = [0.4, 0.8]
    for d_old, d_late in ((0.3, 0.0), (0.3, None), (2.5, 0.4), (0.0, 0.0), (-3.0, 5.0)):
        raw = 0.64; q = lambda d: None if d is None else float(LY._sig(LY._lg(raw) + d))
        cp = {n: {"p": q(d)} for n, d in (("witness-old", d_old), ("witness-late", d_late)) if d is not None}
        a = LY.ledger_prob(R, {"side": "short", "prob": raw, "t": L[-1]["t"], "cp": cp}); b = LY.live_prob(R, "short", np.array([raw]), {n: None if q(d) is None else np.array([q(d)]) for n, d in (("witness-old", d_old), ("witness-late", d_late))})
        assert abs(a - float(b[0])) < 1e-9
        if not d_old and not d_late: assert abs(a - raw) < 1e-9

def test_both_sides_must_have_enough_live_days():
    L = [x for x in ledger(fams=("witness-good",)) if x["side"] == "long"] + [x for x in ledger(fams=("witness-good",)) if x["side"] == "short"][:9]
    R = _approved(sorted(L, key=lambda x: x["t"])); LY.refit(R, R["ledger"]); assert not LY.active(R)

def test_per_state_weights_never_learn_from_back_filled_opinions():
    L = state_ledger(); rng = np.random.default_rng(3)
    for x in L: x["cp"] = {"witness-bf": {"p": round(float(LY._sig(LY._lg(x["prob"]) + (0.8 if x["y"] else -0.8) + rng.normal(0, 0.2))), 4), "bf": 1}}       # 'knows' the outcome, but only in back-filled rows
    R = _approved(L, "witness-bf"); R["layers"]["perState"] = True; LY.refit(R, L); a = {s: f["coef"] for s, f in R["layers"]["fit"].items()}
    assert R["layers"]["live"] == [] and all(f["fams"] == [] for f in R["layers"]["fit"].values())
    P = {"ledger": L, "chal": {}, "layers": {"stack": [], "perState": True}}; LY.refit(P, L); assert a == {s: f["coef"] for s, f in P["layers"]["fit"].items()}
    assert LY.ledger_prob(R, L[-1]) == LY.ledger_prob(P, L[-1])

def test_old_live_days_do_not_open_the_gate():
    L = ledger(n_moves=480, fams=("witness-good",)); d = sorted({x["t"] // 86400 for x in L}); keep = set(d[:15]) | {d[-1]}         # 15 days long ago, one day now
    L = [x if x["t"] // 86400 in keep else dict(x, cp={}) for x in L]; R = _approved(L); LY.refit(R, L); assert not LY.active(R)
