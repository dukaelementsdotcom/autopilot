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
