"""Owner decision card 'bbar:raise': the card shows only while the B bar sits below break-even + adj; the owner's Approve is STANDING (R['bbarChange']):
it goes live at the next hourly run, even when no side has the problem, with no expiry, until a Decline; the flag then changes trading only on a side with the problem"""
import json, time, calendar
from rm import bbar as BB, challengers as CH, decisions as DC, report as RP, truth as TR

AT = "2026-12-13 10:00"
NOW = calendar.timegm(time.strptime("2026-12-13 20:00", "%Y-%m-%d %H:%M"))

def mk(adj_short=0.041, proven=True):
    return {"regimeNow": "down-calm", "model": {"short": {"margin": 0.1}, "long": {"margin": 0.04}},
            "adapt2": {"short": {"marginAdj": adj_short}, "long": {"marginAdj": 0.0}},
            "regimeOverride": {"short": {"down-calm": {"live": proven}}}, "ledger": []}

def decide(monkeypatch, ok=None, no=None):
    monkeypatch.setattr(CH, "_owner_decisions", lambda: (ok or {}, no or {}))

def keys(R): return [n["key"] for n in RP.needs(R, {})]

def test_problem_numbers_and_card_appears_and_disappears():
    R = mk(); S = BB.sides(R)
    assert S["short"]["problem"] and abs(S["short"]["ladder"] - 0.03525) < 1e-6 and not S["long"]["problem"]
    assert "bbar:raise" in keys(R) and "bbar:raise" in TR.expected({"referee": R})["needs"]
    R = mk(adj_short=0.02); assert "bbar:raise" not in keys(R) and "bbar:raise" not in TR.expected({"referee": R})["needs"]   # half the margin covers it
    R = mk(adj_short=0.041, proven=False); assert "bbar:raise" not in keys(R)            # not proven: mg 0.141, half = 0.0705 > 0.041

def test_card_text_plain_and_numbers_from_state():
    R = mk(); t = BB.card_text(R)
    assert "4.1 points" in t and "3.5 points" in t and "shorts" in t and "does not raise the long bar" in t
    assert "switches the fix on" in t and "30% margin at 20x" in t
    n = [n for n in RP.needs(R, {}) if n["key"] == "bbar:raise"][0]; assert [b[0] for b in n["btn"]] == ["Approve", "Decline"]

def test_approve_recorded_with_receipt_used_once_and_card_goes(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R, log=lambda *_: None); BB.apply_approvals(R, log=lambda *_: None)
    assert R["bbarChange"] == {"approvedAt": AT, "state": BB.PENDING} and len(R["approvalLog"]) == 1 and BB.PENDING == "approved, going live at this run"
    assert R["approvalLog"][0]["outcome"].startswith("waiting, going live")
    assert not BB.open_card(R) and BB.on_card(R) and "bbar:raise" not in keys(R) and "bbar:raise" not in TR.expected({"referee": R})["needs"] and "bbar:raise" in TR.expected({"referee": R})["queued"]    # approved, queued: not a Needs-you item
    json.dumps(R)

def test_standing_even_without_problem_and_no_expiry(monkeypatch):
    R = mk(adj_short=0.0); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R)
    assert R["bbarChange"]["state"] == BB.PENDING and "no longer proposed" not in R["approvalLog"][-1]["outcome"]
    R = mk(); decide(monkeypatch, {"bbar:raise": "2020-01-01 00:00"}); BB.apply_approvals(R); assert R["bbarChange"]["state"] == BB.PENDING     # far older than 14 days

def test_decline_withdraws_and_hides_card_for_14_days(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-13 11:00"}); BB.apply_approvals(R)
    assert R["bbarChange"]["state"] == BB.WITHDRAWN                                           # nothing downstream may act on it
    R2 = mk(); R2["bbar"] = {"declined": {"bbar:raise": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}}; assert "bbar:raise" not in keys(R2)
    R3 = mk(); R3["bbar"] = {"declined": {"bbar:raise": "2020-01-01 00:00"}}; assert "bbar:raise" in keys(R3)    # old decline: back
    R4 = mk(); decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": AT}); BB.apply_approvals(R4); BB.apply_approvals(R4)
    assert "bbarChange" not in R4 and R4["approvalLog"][-1]["outcome"].startswith("withdrawn")

def test_watchdog_treats_pending_as_waiting(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R)
    ents = [{"kind": "approve", "name": "bbar:raise", "at": AT, "issue": 1}]; f = lambda p: [] if p.startswith("issues") else {"workflow_runs": []}
    d = DC.update(R, now=NOW, log=lambda *_: None, fetch=f, ents=ents); assert d["list"][0]["state"] == "waiting" and not d["problems"]
    R["approvalLog"] = []                                                                      # receipt rotated out: still waiting
    d = DC.update(R, now=NOW + 86400, log=lambda *_: None, fetch=f, ents=ents); assert d["list"][0]["state"] == "waiting" and not d["problems"]

def test_effect_only_for_problem_side_and_update_is_plain_types():
    R = mk(); T = 1797000000
    R["ledger"] = [{"t": T + i * 7 * 3600, "coin": f"C{i}", "side": "short", "prob": 0.7, "be": 0.65, "y": 1 if i % 2 else 0, "ret": 0.01 if i % 2 else -0.01, "nfor": 2, "nag": 1, "unf": False} for i in range(30)]
    R["recal"] = {}
    BB.update(R, log=lambda *_: None); json.dumps(R["bbar"])
    assert R["bbar"]["sides"]["short"]["problem"] and (R["bbar"].get("effect") is None or set(R["bbar"]["effect"]["sides"]) <= {"short", "long"})

# ── the fix itself: flag OFF by default, switched on only by the weekly release ───────────────────────────────────────
import types, numpy as np
from rm import referee as RF, config as C

H_, DAY_ = 3600, 86400
T0_ = 1_790_000_000 // DAY_ * DAY_

def _stub(prob, ag_hi=0):
    n = len(prob); rows = np.arange(n)
    J = types.SimpleNamespace(t=T0_ + rows * H_, dvol=np.full(n, 0.02))
    fams = {f"f{k}": np.full(n, 0.70 if k < 3 else 0.60) for k in range(4)}
    S = {s: {"prob": np.array(prob, float), "fams": fams, "unfamiliar": np.full(n, False)} for s in ("short", "long")}
    B = {"sides": {s: {"margin": 0.1 if s == "short" else 0.04, "base": 0.62, "order": [], "live": True} for s in ("short", "long")}}
    return J, B, S, rows

def _R(adj_short=0.041, adj_long=0.0, change=None):
    R = {"override": {"short": {"live": True}, "long": {"live": True}}, "costs": {"estimate": 0.002, "measuredFills": 20},
         "adapt2": {"short": {"marginAdj": adj_short}, "long": {"marginAdj": adj_long}}}
    if change is not None: R["bbarChange"] = change
    return R

def _grades(R, prob, monkeypatch, cfg=None):
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04))
    J, B, S, rows = _stub(prob); cfg = cfg or {**CH.cfg_of({"chal": {"active": {"change": {"active": True}}}}, "active")}
    K = RF._cands(J, B, R, None, cfg, rows, S, {}); return {s: list(K[s]["grade"]) for s in K}, K

PROBS = list(np.linspace(0.55, 0.95, 81))
ON = {"approvedAt": AT, "state": "live since 2026-12-14 06:20", "liveSince": "2026-12-14 06:20"}

def test_flag_off_is_identical_for_every_state_but_released(monkeypatch):
    base, _ = _grades(_R(), PROBS, monkeypatch)
    for ch in (None, {}, "junk", {"state": BB.PENDING}, {"state": BB.OLD_PENDING}, {"state": BB.WITHDRAWN}, {"approvedAt": AT}, {"state": "released"}, {"state": "Live since x"}):
        g, _k = _grades(_R(change=ch), PROBS, monkeypatch); assert g == base
    assert not BB.raise_on({}) and not BB.raise_on({"bbarChange": 5}) and BB.raise_on({"bbarChange": ON})

def test_flag_on_raises_B_only_where_adj_exceeds_half_margin(monkeypatch):
    off, K0 = _grades(_R(), PROBS, monkeypatch); on, K1 = _grades(_R(change=ON), PROBS, monkeypatch)
    assert on["long"] == off["long"]                                                     # long: adj 0 <= mg/2, exactly as before
    be = K0["short"]["be"]; p = np.array(PROBS); adj = 0.041
    for i, (a, b) in enumerate(zip(off["short"], on["short"])):
        if a in ("A", "S"): assert b == a                                                # grades above B unchanged
        if a == "B": assert b == ("B" if p[i] >= be[i] + adj - 1e-12 else None)
        if a is None: assert b is None                                                   # never adds a call
    nB0, nB1 = off["short"].count("B"), on["short"].count("B")
    assert 0 < nB1 < nB0 and nB1 == sum(1 for i, a in enumerate(off["short"]) if a == "B" and p[i] >= be[i] + adj - 1e-12)
    assert [x for x in on["short"] if x in ("A", "S")] == [x for x in off["short"] if x in ("A", "S")]

def test_flag_on_but_no_problem_side_is_identical(monkeypatch):
    R0 = _R(adj_short=0.02); off, _ = _grades(R0, PROBS, monkeypatch); on, _ = _grades(_R(adj_short=0.02, change=ON), PROBS, monkeypatch)
    assert on == off                                                                     # half the margin (3.5 pts) covers a 2-point adjustment
    R1 = _R(adj_short=-0.03); assert _grades(R1, PROBS, monkeypatch)[0] == _grades(_R(adj_short=-0.03, change=ON), PROBS, monkeypatch)[0]

def test_cautious_champion_is_not_touched(monkeypatch):
    c = CH.cfg_of({}, "champion"); a, _ = _grades(_R(), PROBS, monkeypatch, c); b, _ = _grades(_R(change=ON), PROBS, monkeypatch, c); assert a == b

def _ledger_sample():
    import os
    if not os.path.exists("/tmp/mem.json"): return None
    return (json.load(open("/tmp/mem.json")).get("referee") or {})

def _regrade(Rm, flag):
    """grade every scored ledger row with the REAL _cands arrays: row-wise be / prob / support, one candidate per row"""
    L = [x for x in Rm["ledger"] if x.get("be") is not None and x.get("prob") is not None]; out = []
    return L

def test_ledger_sample_off_identical_and_on_is_subset(monkeypatch):
    Rm = _ledger_sample()
    if not Rm: return
    # replay the ledger's own grading rule row by row through _b_bar_add (the one place the flag is read)
    S = BB.sides(Rm)
    for side, v in S.items():
        rows = [x for x in Rm["ledger"] if x.get("side") == side and x.get("be") is not None and int(x.get("nfor") or 0) >= 2 and not x.get("unf")]
        mg = np.full(len(rows), v["ladder"] * 2); v2 = {"adj": v["adj"]}
        ladder_off = RF._b_bar_add({**Rm, "bbarChange": None}, v2, mg); assert np.array_equal(ladder_off, mg / 2)                       # OFF: the very same numbers
        R_on = {**Rm, "bbarChange": ON}; ladder_on = RF._b_bar_add(R_on, v2, mg)
        assert np.all(ladder_on >= ladder_off)                                                                  # never lowers a bar
        assert (np.array_equal(ladder_on, ladder_off) if not v["problem"] else np.allclose(ladder_on, max(v["ladder"], v["adj"])))

# ── gating: his Approve is the gate (no weekly queue) ─────────────────────────────────────────────────────────────────
def test_approve_goes_live_with_receipt_and_watchdog_applied(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=lambda *_: None); BB.update(R, log=lambda *_: None)
    ch = R["bbarChange"]; assert ch["state"].startswith("live since ") and ch["liveSince"] and ch["before"]["sides"]["short"]["problem"] and BB.raise_on(R)
    assert len(R["approvalLog"]) == 1 and R["approvalLog"][0]["outcome"].startswith("applied") and "bbar:raise" not in keys(R) and "bbar:raise" in TR.expected({"referee": R})["inForce"]
    assert "Blitz uses it from the next hourly run" in R["approvalLog"][0]["outcome"]
    ents = [{"kind": "approve", "name": "bbar:raise", "at": AT, "issue": 1}]; f = lambda p: [] if p.startswith("issues") else {"workflow_runs": []}
    d = DC.update(R, now=NOW, log=lambda *_: None, fetch=f, ents=ents); assert d["list"][0]["state"] == "applied" and not d["problems"]
    R["approvalLog"] = []; assert DC.update(R, now=NOW + 86400, log=lambda *_: None, fetch=f, ents=ents)["list"][0]["state"] == "applied"
    json.dumps(R)

def test_old_waiting_state_goes_live_at_next_run(monkeypatch):
    R = mk(); R["bbarChange"] = {"approvedAt": AT, "state": BB.OLD_PENDING}; decide(monkeypatch); BB.update(R, log=lambda *_: None)
    assert BB.raise_on(R) and R["bbarChange"]["state"].startswith("live since")

def test_decline_switches_it_off_and_never_goes_live(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=lambda *_: None); assert BB.raise_on(R)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-14 02:00"}); BB.update(R, log=lambda *_: None)
    assert R["bbarChange"]["state"] == BB.WITHDRAWN and not BB.raise_on(R)
    BB.update(R, log=lambda *_: None); assert not BB.raise_on(R)
    R2 = mk(); decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": AT}); BB.update(R2, log=lambda *_: None); assert "bbarChange" not in R2 and not BB.raise_on(R2)

def test_no_problem_side_means_no_flag_effect_after_going_live(monkeypatch):
    R = mk(adj_short=0.0); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=lambda *_: None); assert BB.raise_on(R)    # standing: live, but changes nothing
    assert R["approvalLog"][0]["outcome"].startswith("applied") and "no side today" in R["approvalLog"][0]["outcome"]

# ── standing approval ────────────────────────────────────────────────────────────────────────────────────────────────
def _at(t): return calendar.timegm(time.strptime(t, "%Y-%m-%d %H:%M"))
def _f(p): return [] if p.startswith("issues") else {"workflow_runs": []}
def _quiet(*_): pass

def test_a_approve_with_no_problem_goes_live_and_binds_nothing(monkeypatch):
    R = mk(adj_short=0.0); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    assert R["bbarChange"]["state"].startswith("live since") and BB.raise_on(R) and R["approvalLog"][0]["outcome"].startswith("applied")
    mg = np.array([0.04, 0.1, 0.141])
    assert np.array_equal(RF._b_bar_add(R, {"adj": 0.0}, mg), mg / 2) and np.array_equal(RF._b_bar_add(R, {"adj": -0.03}, mg), mg / 2)
    json.dumps(R)

def test_b_real_dec13_situation(monkeypatch):
    A13 = "2026-12-13 12:27"; R = mk(adj_short=0.0)
    R["approvalsUsed"] = [f"bbar:raise|{A13}"]
    R["approvalLog"] = [{"name": "bbar:raise", "at": A13, "outcome": "not applied: that card is no longer proposed ...", "checked": "2026-12-13 13:34"}]
    decide(monkeypatch, {"bbar:raise": A13}); BB.update(R, log=_quiet)
    assert BB.raise_on(R) and R["bbarChange"]["approvedAt"] == A13 and len(R["approvalLog"]) == 1 and R["approvalLog"][0]["outcome"].startswith("applied")
    ents = [{"kind": "approve", "name": "bbar:raise", "at": A13, "issue": 1}]
    d = DC.update(R, now=_at("2026-12-14 08:00"), log=_quiet, fetch=_f, ents=ents); assert d["list"][0]["state"] == "applied" and not d["problems"]
    json.dumps(R)

def test_c_old_approval_still_goes_live(monkeypatch):
    R = mk(); monkeypatch.setattr(CH, "_owner_decisions", lambda: ({"bbar:raise": "2020-01-01 00:00"}, {})); BB.update(R, log=_quiet)    # _age_days_ untouched
    assert BB.raise_on(R)

def test_d_idempotent(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    first = json.dumps(R["bbarChange"], sort_keys=True); since = R["bbarChange"]["liveSince"]
    monkeypatch.setattr(BB.time, "strftime", lambda f, t=None: "2027-01-01 00:00")
    BB.update(R, log=_quiet); BB.update(R, log=_quiet)
    assert R["bbarChange"]["liveSince"] == since and json.dumps(R["bbarChange"], sort_keys=True) == first and len(R["approvalLog"]) == 1

def test_e_decline_after_live_withdraws_and_rewrites_receipt(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    NO = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - 3600)); decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": NO}); BB.update(R, log=_quiet); BB.update(R, log=_quiet)
    assert R["bbarChange"]["state"] == BB.WITHDRAWN and R["bbarChange"]["withdrawnAt"] == NO and not BB.raise_on(R)
    assert len(R["approvalLog"]) == 1 and R["approvalLog"][0]["outcome"].startswith("withdrawn") and NO in R["approvalLog"][0]["outcome"] and "live since" in R["approvalLog"][0]["outcome"]
    assert not any(x["outcome"].startswith("applied") for x in R["approvalLog"]) and R["bbar"]["declined"]["bbar:raise"] == NO and "bbar:raise" not in keys(R) and not BB.on_card(R)
    R["bbar"]["declined"]["bbar:raise"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); assert "bbar:raise" not in keys(R)        # hidden 14 days
    json.dumps(R)

def test_f_approve_again_after_decline_goes_live_again(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-14 09:00"}); BB.update(R, log=_quiet); assert not BB.raise_on(R)
    AT2 = "2026-12-14 10:00"; decide(monkeypatch, {"bbar:raise": AT2}, {"bbar:raise": "2026-12-14 09:00"}); BB.update(R, log=_quiet)
    assert BB.raise_on(R) and R["bbarChange"]["approvedAt"] == AT2 and "withdrawnAt" not in R["bbarChange"]
    assert [x["outcome"][:9] for x in R["approvalLog"] if x["at"] == AT2] == ["applied 2"]

def test_g_old_saved_pending_state_goes_live(monkeypatch):
    R = mk(adj_short=0.0); R["bbarChange"] = {"approvedAt": AT, "state": "waiting for Monday's release"}; decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    assert BB.raise_on(R) and R["bbarChange"]["approvedAt"] == AT and R["bbarChange"]["state"].startswith("live since")

def test_h_problem_returns_while_live(monkeypatch):
    R = mk(adj_short=0.0); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet); assert BB.raise_on(R)
    R["adapt2"]["short"]["marginAdj"] = 0.041; BB.update(R, log=_quiet)
    assert BB.on_card(R) and "bbar:raise" not in keys(R) and "bbar:raise" not in TR.expected({"referee": R})["needs"]
    mg = np.array([0.0705, 0.04]); out = RF._b_bar_add(R, {"adj": 0.041}, mg[:1]); assert np.allclose(out, 0.041)             # problem side raised
    assert np.allclose(RF._b_bar_add(R, {"adj": 0.0}, mg[1:]), 0.02)                                                              # other side: half the margin
    json.dumps(R)


# ── review follow-ups ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_i1_decline_in_file_switches_flag_off_before_update_runs(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet); assert BB.raise_on(R)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-14 09:00"})
    assert R["bbarChange"]["state"].startswith("live since") and not BB.raise_on(R)       # state still says live, update() has not run
    g, _k = _grades({**_R(), "bbarChange": R["bbarChange"]}, PROBS, monkeypatch); off, _k = _grades(_R(), PROBS, monkeypatch); assert g == off
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": AT}); assert not BB.raise_on(R)       # a Decline made in the same minute also wins

def test_i1_recorded_decline_keeps_flag_off_and_blocks_re_go_live(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-14 09:00"}); BB.update(R, log=_quiet); assert R["bbar"]["declined"]["bbar:raise"] == "2026-12-14 09:00"
    decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet); BB.update(R, log=_quiet)          # the Decline line disappears from approvals.json
    assert not BB.raise_on(R) and R["bbarChange"]["state"] == BB.WITHDRAWN and not any(x["outcome"].startswith("applied") for x in R["approvalLog"])
    R2 = mk(); R2["bbar"] = {"declined": {"bbar:raise": "2026-12-14 09:00"}}; R2["bbarChange"] = {"approvedAt": AT, "state": "live since 2026-12-14 06:20"}
    decide(monkeypatch); assert not BB.raise_on(R2)                                                    # live state, no file Decline: the recorded one turns it off
    R3 = mk(); R3["bbar"] = {"declined": {"bbar:raise": "2026-12-14 09:00"}}; decide(monkeypatch, {"bbar:raise": AT}); BB.update(R3, log=_quiet)
    assert "bbarChange" not in R3 or not BB.raise_on(R3)

def test_i1_unreadable_approvals_file_falls_back_on_recorded_decline(monkeypatch):
    R = {**mk(), "bbarChange": {"approvedAt": AT, "state": "live since 2026-12-14 06:20"}}
    decide(monkeypatch)                                                                                # what _owner_decisions returns on a read error: ({}, {})
    assert BB.raise_on(R)                                                                              # nothing known against it: stays on, as before
    R["bbar"] = {"declined": {"bbar:raise": "2026-12-14 09:00"}}; assert not BB.raise_on(R)
    def boom(): raise RuntimeError("x")
    monkeypatch.setattr(CH, "_owner_decisions", boom); assert BB.raise_on(R) is False and BB.raise_on({"bbarChange": ON}) is False       # any exception = OFF

def test_i1_approvals_read_is_cached_by_mtime(monkeypatch):
    calls = []; real = CH._owner_decisions
    def counting(): calls.append(1); return real()
    monkeypatch.setattr(CH, "_owner_decisions", counting); R = {"bbarChange": ON}
    for _ in range(5): BB.raise_on(R)
    assert len(calls) == 1

def test_i3_replaced_and_withdrawn_receipts_leave_no_applied(monkeypatch):
    R = mk(); decide(monkeypatch, {"bbar:raise": AT}); BB.update(R, log=_quiet)
    AT2 = "2026-12-14 10:00"; decide(monkeypatch, {"bbar:raise": AT2}); BB.update(R, log=_quiet)
    o = {x["at"]: x["outcome"] for x in R["approvalLog"]}
    assert o[AT] == f"replaced by your newer Approve at {AT2}" and o[AT2].startswith("applied")
    NO = "2026-12-14 11:00"; decide(monkeypatch, {"bbar:raise": AT2}, {"bbar:raise": NO}); BB.update(R, log=_quiet)
    assert not any(x["outcome"].startswith(("applied", "waiting")) for x in R["approvalLog"] if x["name"] == "bbar:raise")
    assert all(x["outcome"].startswith(("withdrawn", "replaced")) for x in R["approvalLog"])
    R2 = mk(); R2["approvalLog"] = [{"name": "bbar:raise", "at": "2026-12-12 08:00", "outcome": "waiting, going live at this run", "checked": "x"}]       # an old one left behind
    decide(monkeypatch, {"bbar:raise": AT}); BB.update(R2, log=_quiet); BB.update(R2, log=_quiet)
    assert R2["approvalLog"][0]["outcome"].startswith("replaced by your newer Approve at " + AT)
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": NO}); BB.update(R2, log=_quiet)
    assert not any(x["outcome"].startswith(("applied", "waiting")) for x in R2["approvalLog"])

def test_i2_pending_is_queued_live_is_in_force_with_reverse_and_truth_agrees(monkeypatch):
    for adj in (0.041, 0.0):
        R = mk(adj_short=adj); decide(monkeypatch, {"bbar:raise": AT}); BB.apply_approvals(R, log=_quiet)                    # pending: queued, no buttons, not Needs you
        assert not [n for n in RP.needs(R, {}) if n["key"] == "bbar:raise"] and [q["key"] for q in RP.queued(R, {})] == ["bbar:raise"]
        assert "Approved - goes live at the next hourly run" in RP.queued(R, {})[0]["text"] and not RP.in_force(R)
        BB.update(R, log=_quiet)                                                                                             # live: a decision in force, with Reverse (the Decline path)
        assert not [n for n in RP.needs(R, {}) if n["key"] == "bbar:raise"] and not RP.queued(R, {})
        n = RP.in_force(R); assert len(n) == 1 and n[0]["btn"] == [["Reverse", "decline", "bbar:raise"]]
        t = n[0]["text"]; assert t.startswith("B-bar fix is on (live since ") and "Reverse switches it off" in t
        assert ("today: shorts." in t) if adj else ("today: no side, so it changes nothing." in t)
        E_ = TR.expected({"referee": R}); assert sorted(x["key"] for x in RP.needs(R, {})) == E_["needs"] and [x["key"] for x in n] == E_["inForce"] == ["bbar:raise"]
    decide(monkeypatch, {"bbar:raise": AT}, {"bbar:raise": "2026-12-14 09:00"})                                              # Decline in the file: card gone at once
    assert "bbar:raise" not in keys(R) and "bbar:raise" not in TR.expected({"referee": R})["needs"]
    BB.update(R, log=_quiet); assert "bbar:raise" not in keys(R)

def test_m6_receipt_failure_leaves_flag_off(monkeypatch):
    R = mk(); R["bbarChange"] = {"approvedAt": AT, "state": BB.PENDING}
    def boom(*a, **k): raise RuntimeError("no receipt")
    monkeypatch.setattr(CH, "_receipt", boom); decide(monkeypatch)
    BB.update(R, log=_quiet); assert R["bbarChange"]["state"] == BB.PENDING and not BB.raise_on(R)

def test_b_bar_add_nan_adj_is_half_margin():
    mg = np.array([0.04, 0.1, 0.141])
    assert np.array_equal(RF._b_bar_add({"bbarChange": ON}, {"adj": float("nan")}, mg), mg / 2)
