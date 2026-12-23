"""Dec 9: Active Arbiter v2 (owner: "build all 6"). Fresher odds, side first, two-way adjustment, measured cost, relaxed bar; floors and wiring."""
import types, numpy as np
from rm import referee as RF, integrity as IG, challengers as CH, config as C

H, DAY = 3600, 86400
T0 = 1_790_000_000 // DAY * DAY

def ledger(n=600, hit_short=0.85, p_short=0.62, seed=0):
    rng = np.random.default_rng(seed); out = []
    for i in range(n):
        side = "short" if i % 2 else "long"; t = T0 + (i // 2) * 2 * H
        p = float(np.clip(rng.normal(p_short if side == "short" else 0.6, 0.04), 0.35, 0.85))
        y = int(rng.random() < (hit_short if side == "short" else p))
        out.append({"t": t, "coin": f"C{i % 7}", "side": side, "prob": p, "y": y, "ret": 0.02 if y else -0.04, "be": 0.66, "need": 0.79, "unf": False, "stop": 0.04})
    return out

def test_fast_map_follows_recent_hit_rate_and_measures_ranking(monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", "/tmp/no-such-state")
    monkeypatch.setattr(IG, "_scored", lambda R_: [x for x in R_.get("ledger") or [] if x.get("y") is not None])   # (test_promotion replaces it globally)
    R = {"ledger": ledger()}; IG.fit_recal(R, log=lambda *a: None); e = R["recal"]["short"]
    assert e["ysFast"] and e["fastTrust"] > 0.5 and "auc30" in e
    assert IG.recal_prob(R, "short", 0.62, fast=True) > 0.70                 # shorts hit 85% at ~62% odds: the fresh map moves up
    assert abs(IG.recal_prob(R, "short", 0.62) - IG.recal_prob(R, "short", 0.62, fast=False)) < 1e-12   # the normal map is a separate thing
    R2 = {"recal": {"short": {"waiting": "x"}}}; assert IG.recal_prob(R2, "short", 0.6, fast=True) == 0.6     # nothing fitted: raw odds

def test_fee_may_only_rise_above_the_assumed_cost():
    assert RF.v2_fee({}) == C.FEE                                             # nothing measured: the assumed cost
    assert RF.v2_fee({"costs": {"estimate": 0.0019, "measuredFills": 12}}) == C.FEE        # entry-only measurement below: never lowers the bar
    assert RF.v2_fee({"costs": {"estimate": 0.004, "measuredFills": 12}}) == 0.004          # measured higher: raises it
    assert RF.v2_fee({"costs": {"estimate": 0.05, "measuredFills": 12}}) == RF.V2_FEE_HI
    assert RF.v2_fee({"costs": {"estimate": 0.004, "measuredFills": 3}}) == C.FEE           # too few fills

def test_two_way_adjustment_is_bounded_and_needs_moves(monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", "/tmp/no-such-state")
    R = {"ledger": ledger(hit_short=0.99)}; RF.adapt2(R)
    assert -RF.V2_ADAPT_MAX - 1e-9 <= R["adapt2"]["short"]["marginAdj"] <= RF.V2_ADAPT_MAX + 1e-9
    R = {"ledger": ledger(n=10)}; RF.adapt2(R); assert R["adapt2"]["short"]["marginAdj"] == 0.0 and "needs 10" in R["adapt2"]["short"]["why"]

def test_side_first_blocks_and_relaxes():
    J = types.SimpleNamespace(t=np.array([T0, T0 + H]))
    sd = {"margin": 0.12, "live": True}
    R = {"override": {"long": {"live": False}, "short": {"live": True}}, "adapt2": {"short": {"marginAdj": -0.02}}}
    a = RF._v2_side(R, J, np.array([0, 1]), "long", sd, {}); b = RF._v2_side(R, J, np.array([0, 1]), "short", sd, {})
    assert a["blocked"].all() and not b["blocked"].any() and b["proven"].all() and abs(b["mg"] - 0.10) < 1e-12
    R = {"override": {"short": {"live": True}}, "regimeOverride": {"short": {"up-wild": {"live": False}}}}
    c = RF._v2_side(R, J, np.array([0, 1]), "short", sd, {T0: "up-wild", T0 + H: "down-calm"})
    assert list(c["blocked"]) == [True, False]                                # the market-state record is the most specific evidence

def test_only_the_active_arbiter_and_blitz_use_v2():
    R = {"chal": {"active": {"change": {"active": True}}}}
    assert CH.cfg_of(R, "active").get("v2") and CH.cfg_of(R, "active").get("relaxedBar")
    assert not CH.cfg_of(R, "champion").get("v2") and not CH.cfg_of(R, "previous").get("v2")
    from rm import shorts; assert shorts._entry_cfg(R).get("v2")

def _stub(prob, fams_for=3, unf=False):
    n = len(prob); rows = np.arange(n)
    J = types.SimpleNamespace(t=T0 + rows * H, dvol=np.full(n, 0.02))
    fams = {f"f{k}": np.full(n, 0.70 if k < fams_for else 0.60) for k in range(4)}
    S = {"short": {"prob": np.array(prob, float), "fams": fams, "unfamiliar": np.full(n, unf)}}
    B = {"sides": {"short": {"margin": 0.12, "base": 0.62, "order": [], "live": True}}}
    return J, B, S, rows

def test_grading_end_to_end_floor_and_block(monkeypatch):
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04))
    J, B, S, rows = _stub([0.50, 0.715, 0.78, 0.95])
    R = {"override": {"short": {"live": True}}, "costs": {"estimate": 0.002, "measuredFills": 20}}
    cfg = {**CH.cfg_of({"chal": {"active": {"change": {"active": True}}}}, "active")}
    K = RF._cands(J, B, R, None, cfg, rows, S, {})
    be = (0.04 + C.FEE) / (RF.TARGET + 0.04); mg = max(RF.V2_MIN_MARGIN, 0.12 * RF.V2_PROVEN_FACTOR)
    g = list(K["short"]["grade"])
    assert g[0] is None                                                       # below break-even: nothing
    assert g[1] == "B" and abs(K["short"]["be"][1] - be) < 1e-12               # relaxed bar at the measured-cost break-even
    assert g[2] == "A" and 0.78 >= be + mg                                     # proven side: half margin
    assert g[3] == "S"
    R["override"]["short"]["live"] = False                                     # the live record switches the side off: no calls at all
    assert all(x is None for x in RF._cands(J, B, R, None, cfg, rows, S, {})["short"]["grade"])
    R["override"]["short"]["live"] = True; R["adapt2"] = {"short": {"marginAdj": -0.5}}     # even a huge relaxation keeps the 2-point floor
    K = RF._cands(J, B, R, None, cfg, rows, S, {})
    assert K["short"]["grade"][1] == "B" and K["short"]["grade"][2] == "S"       # A bar = break-even + 2 points (floor), S = + 4 points

def test_champion_grading_unchanged(monkeypatch):
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04))
    J, B, S, rows = _stub([0.50, 0.715, 0.78, 0.95])
    R = {"override": {"short": {"live": False}}, "costs": {"estimate": 0.002, "measuredFills": 20}}
    K = RF._cands(J, B, R, None, CH.cfg_of({}, "champion"), rows, S, {})
    assert abs(K["short"]["be"][1] - (0.04 + C.FEE) / (RF.TARGET + 0.04)) < 1e-12   # the champion keeps the assumed cost
    assert K["short"]["grade"][3] is not None                                  # and is not blocked inside the grading (its own side gate is elsewhere)

# ── items 5 and 6: payoff shape and agreement-rule tests ────────────────────────────────────────────────────────────────
def _paths(n=400, up_first=0.012, seed=2, gated_share=0.7):
    """short calls whose price first drops `up_first` (in their favour) then rises 5%: small targets win, +2% always stops out"""
    from rm import arbiter_tests as AT
    rng = np.random.default_rng(seed); t = T0 + np.arange(n) * 6 * H; e = np.full(n, 100.0)
    Hh = np.full((n, 48), np.nan); Ll = Hh.copy(); Cl = Hh.copy()
    for i in range(n):
        path = np.r_[np.linspace(100, 100 * (1 - up_first), 4), np.linspace(100 * (1 - up_first), 105, 44)]
        Cl[i] = path; Hh[i] = path * 1.0005; Ll[i] = path * 0.9995
    return {"t": t, "sd": np.full(n, -1.0), "stop": np.full(n, 0.04), "gated": rng.random(n) < gated_share, "entry": e, "H": Hh, "L": Ll, "C": Cl}

def test_shape_test_finds_a_planted_better_target():
    from rm import arbiter_tests as AT
    r = AT.shape_test(_paths(), 0.002)
    assert r["proven"] and r["pick"]["target"] <= 0.01125 and r["gainNewer"] > 0
    r0 = AT.shape_test(_paths(n=20), 0.002); assert "waiting" in r0["verdict"]

def test_shape_test_does_not_prove_todays_shape_or_noise():
    from rm import arbiter_tests as AT
    E = _paths(up_first=0.03)                                                  # +2% is reached in every path: today's shape is already fine
    r = AT.shape_test(E, 0.002)
    assert not r["proven"] or (r["pick"]["target"], r["pick"]["stopx"], r["pick"]["hold"]) != AT.NOW_SHAPE

def test_gates_test_judges_only_the_removed_calls():
    from rm import arbiter_tests as AT
    E = _paths(up_first=0.03, gated_share=0.5)                                 # every call wins +2%: the removed ones make money too
    assert AT.gates_test(E, 0.002)["proven"]
    E = _paths(up_first=0.0, gated_share=0.5)                                  # every call goes straight against: removed calls lose
    assert not AT.gates_test(E, 0.002)["proven"]

def test_live_underperformance_raises_blitz_b_bar(monkeypatch):
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04))
    J, B, S, rows = _stub([0.50, 0.715, 0.78, 0.95]); cfg = CH.cfg_of({"chal": {"active": {"change": {"active": True}}}}, "active")
    R = {"override": {"short": {"live": True}}, "adapt2": {"short": {"marginAdj": 0.05}}}
    g = list(RF._cands(J, B, R, None, cfg, rows, S, {})["short"]["grade"])
    assert g[1] is None and g[3] is not None                                   # 0.715 < break-even 0.708 + 0.05: the B bar rose
    R["adapt2"]["short"]["marginAdj"] = -0.08
    assert RF._cands(J, B, R, None, cfg, rows, S, {})["short"]["grade"][0] is None          # a relaxation never lowers B below break-even
    R["adapt2"]["short"]["warning"] = "x"; R["adapt2"]["short"]["brake"] = True              # the brake is a warning only now
    assert RF._cands(J, B, R, None, cfg, rows, S, {})["short"]["grade"][3] is not None

def test_brake_warning_uses_early_marks(monkeypatch):
    monkeypatch.setattr(C, "STATE_DIR", "/tmp/no-such-state")
    L = ledger(hit_short=0.85); t_last = max(x["t"] for x in L)
    for k in range(12):                                                        # 12 market moves of short calls already stopped out (decided early)
        L.append({"t": t_last + (k + 1) * 6 * H, "coin": "Z", "side": "short", "prob": 0.80, "yE": 0, "retE": -0.0425, "be": 0.66, "need": 0.79, "unf": False, "stop": 0.04})
    R = {"ledger": L}; RF.adapt2(R); assert "warning only" in R["adapt2"]["short"].get("warning", "")
    assert R["adapt2"]["short"]["n"] == RF.adapt2({"ledger": ledger(hit_short=0.85)})["short"]["n"]      # early marks never feed the margin

def test_early_marks_decide_touched_calls_only():
    t = np.array([T0 + k * H for k in range(6)]); n = len(t)
    J = types.SimpleNamespace(coin=np.array(["A"] * n), t=t, O=np.full(n, 100.0), H=np.array([100.5, 100.5, 101, 101, 101, 101.]), L=np.array([99.5, 99.5, 97.9, 99, 99, 99.]))
    R = {"ledger": [{"t": T0, "coin": "A", "side": "short", "stop": 0.04}, {"t": T0, "coin": "A", "side": "long", "stop": 0.04}]}
    RF._early_marks(J, R, int(t[-1]))
    s_, l_ = R["ledger"]
    assert s_["yE"] == 1 and s_["tE"] == T0 + 3 * H and "yE" not in l_ and "y" not in s_     # short reached -2% at hour 2; the long touched nothing
def test_studies_grade_history_without_live_state():
    from rm import shorts
    R = {"chal": {"active": {"change": {"active": True}}}}
    h = shorts._entry_cfg(R, history=True); assert not h.get("v2") and h.get("relaxedBar") and h.get("active")

# ── squeeze guard and Fed window ───────────────────────────────────────────────────────────────────────────────────────
def _liq(n_h=24 * 10, spike_at=None, spike=12.0, share=0.9):
    import pandas as pd
    rows = []; rng = np.random.default_rng(4)
    for k in range(n_h):
        t = T0 + k * H; L_, S_ = rng.uniform(0.8, 1.2) * 1e6, rng.uniform(0.8, 1.2) * 1e6
        if spike_at is not None and spike_at <= k < spike_at + 1: S_ = spike * 3e6 * share; L_ = spike * 3e6 * (1 - share)
        rows.append({"coin": "BTC", "t": t, "liqL": L_, "liqS": S_})
    return pd.DataFrame(rows)

def test_squeeze_wave_rule_and_no_lookahead(tmp_path, monkeypatch):
    from rm import squeeze as SQ
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); (tmp_path / "collect").mkdir()
    k = 24 * 9; _liq(spike_at=k).to_parquet(tmp_path / "collect" / "rec_liq.parquet")
    R = {}; SQ.update(R, now=T0 + k * H + H - 60); assert not R["squeeze"]["wave"]          # the spike hour is not complete yet
    SQ.update(R, now=T0 + k * H + H + 60); assert R["squeeze"]["wave"] and R["squeeze"]["liqx"] >= 4
    R["squeeze"]["atT"] = int(__import__("time").time())                       # (the test clock is in the past; the state is fresh)
    assert SQ.blocked_shorts(R, np.array([T0 + k * H])).all()
    R["squeeze"]["atT"] -= 3 * H; assert not SQ.blocked_shorts(R, np.array([T0 + k * H])).any()      # a state not refreshed (failed update) never keeps blocking
    _liq(spike_at=k).iloc[:0].to_parquet(tmp_path / "collect" / "rec_liq.parquet"); R["squeeze"]["wave"] = True
    SQ.update(R, now=T0 + k * H + H + 60); assert not R["squeeze"]["wave"]                             # empty record: no wave (no crash)
    _liq(spike_at=k, share=0.5).to_parquet(tmp_path / "collect" / "rec_liq.parquet")         # big but two-sided: not a squeeze
    SQ.update(R, now=T0 + k * H + H + 60); assert not R["squeeze"]["wave"]
    L = _liq(spike_at=k); L[L.t <= T0 + k * H].to_parquet(tmp_path / "collect" / "rec_liq.parquet")     # the record stops at the spike hour
    SQ.update(R, now=T0 + k * H + 10 * H); assert "old" in R["squeeze"].get("note", "") and not R["squeeze"]["wave"]     # stale: guard off, said so

def test_fed_window_blocks_only_the_8_hours_before():
    from rm import squeeze as SQ
    T = T0 + 100 * H; R = {"squeeze": {"wave": False, "fed": [T], "atT": int(__import__("time").time())}}
    rows = np.array([T - 10 * H, T - 8 * H - H, T - 3 * H, T - H, T])                         # entry = row + 1 h
    assert list(SQ.blocked_shorts(R, rows)) == [False, True, True, False, False]

def test_v2_blocks_new_shorts_in_a_squeeze_only(monkeypatch):
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04))
    J, B, S, rows = _stub([0.50, 0.715, 0.78, 0.95]); cfg = CH.cfg_of({"chal": {"active": {"change": {"active": True}}}}, "active")
    R = {"override": {"short": {"live": True}}, "squeeze": {"wave": True, "fed": [], "atT": int(__import__("time").time())}}
    assert all(x is None for x in RF._cands(J, B, R, None, cfg, rows, S, {})["short"]["grade"])
    assert RF._cands(J, B, R, None, CH.cfg_of({}, "champion"), rows, S, {})["short"]["grade"][3] is not None     # the cautious Arbiter is not touched

def test_fed_window_uses_rate_decisions_only(tmp_path, monkeypatch):
    import pandas as pd
    from rm import squeeze as SQ
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); (tmp_path / "collect").mkdir()
    now = T0 + 10 * H
    pd.DataFrame([{"t": now + 5 * H, "kind": "fomc", "name": "FOMC Meeting Minutes"}, {"t": now + 30 * H, "kind": "fomc", "name": "Fed rate decision"},
                  {"t": now + 6 * H, "kind": "jobs", "name": "Nonfarm Payrolls"}]).to_parquet(tmp_path / "collect" / "events.parquet")
    R = {}; SQ.update(R, now=now); assert R["squeeze"]["fed"] == [now + 30 * H]


def test_adapt2_looks_back_30_market_moves_however_many_calls_there_are():
    """Dec 23: with many calls a day the last 300 calls held 9 moves, so shorts had no adjustment at all"""
    H = 3600; L = []; t0 = 1_790_000_000 // (6 * H) * (6 * H)
    for m in range(45):
        for k in range(36):                                                     # 36 calls a move: 300 calls are 9 moves
            L.append({"t": t0 + m * 6 * H + (k % 6) * H, "coin": f"C{k}", "side": "short", "prob": 0.70, "be": 0.69, "y": int(m >= 15 and k % 2 == 0), "ret": 0.0, "reg": "down-wild"})
    a = RF.adapt2({"ledger": L})["short"]
    assert a["n"] == RF.RECORD_MOVES and abs(a["hit"] - 0.5) < 1e-6 and a["marginAdj"] == RF.V2_ADAPT_MAX       # only the last 30 moves: the 15 all-lost ones before them do not count
