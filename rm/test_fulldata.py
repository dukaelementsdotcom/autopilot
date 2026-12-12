"""Tests for the full-data Arbiter (rm/fulldata.py) on a small synthetic market (the real raw data lives in a GitHub Actions cache).
Run:  python -m pytest rm/test_fulldata.py -q      or      python -m rm.test_fulldata
The world: 12 coins, 720 days of hourly bars. A planted signal ("sig") drives the next days' drift; the order-book group carries it
(plus noise), the liquidation and macro groups are pure noise, the whale group exists only for the last 60 days (short history),
and one unclaimed column is built from the FUTURE return (must be caught)."""
import copy, os, tempfile, numpy as np, pandas as pd
from . import config as C, referee as RF, challengers as CH, fulldata as FD

H = 3600; DAY = 86400; T0 = 1_600_000_000 // (3 * H) * (3 * H)
_W = {}

class FakeJ:
    """the parts of judge.Judge the referee uses"""
    def __init__(self, P):
        self.P = P; self.coin = P.coin.values; self.t = P.t.values.astype(np.int64); self.O = P.px.values.astype(float)
        self.H = P["_hi"].values.astype(float); self.L = P["_lo"].values.astype(float); self.Cl = P["_cl"].values.astype(float)
        self.dvol = P["vol24"].values.astype(float) * np.sqrt(24); self.r1 = P.r1.values
        blk = np.r_[np.flatnonzero(self.coin[1:] != self.coin[:-1]), len(P) - 1]; self.last = np.repeat(blk, np.diff(np.r_[-1, blk]))
        self.t_end = int(self.t.max()); self.hold0 = self.t_end - 150 * DAY; self.val0 = self.hold0 - 250 * DAY

def make_panel(seed=0, coins=12, days=720, drop=(), future=True):
    rng = np.random.default_rng(seed); n = days * 24; t = T0 + np.arange(n) * H; frames = []
    for k in range(coins):
        day_sig = np.zeros(days); e = rng.normal(size=days)
        for d in range(1, days): day_sig[d] = 0.9 * day_sig[d - 1] + 0.44 * e[d]
        sig = np.repeat(day_sig, 24)
        r = rng.normal(0, 0.004, n); r[1:] += 0.00015 * sig[:-1]                      # the signal is known one hour before it moves the price
        px = 100 * np.exp(np.cumsum(r)); op = np.r_[100, px[:-1]]; cl = px
        hi = np.maximum(op, cl) * (1 + np.abs(rng.normal(0, 0.0015, n))); lo = np.minimum(op, cl) * (1 - np.abs(rng.normal(0, 0.0015, n)))
        rs = pd.Series(r); r1 = np.r_[0, r[:-1]]
        d = {"coin": f"C{k}", "t": t, "px": op, "_hi": hi, "_lo": lo, "_cl": cl, "r1": r1,
             "vol24": rs.shift(1).rolling(24, min_periods=24).std().values,
             "p_r1": r1, "p_r4": pd.Series(r).shift(1).rolling(4).sum().values, "p_r24": pd.Series(r).shift(1).rolling(24).sum().values,
             "p_vol24": rs.shift(1).rolling(24, min_periods=24).std().values, "p_volr": pd.Series(np.abs(r)).shift(1).rolling(6).mean().values,
             "p_glob": rng.normal(size=n), "p_oi1": rng.normal(size=n), "p_oi4": rng.normal(size=n), "p_tk1": rng.normal(size=n), "p_tk4": rng.normal(size=n)}
        known = np.r_[0, sig[:-1]]
        d["w_b_imb1"] = known + rng.normal(0, 1.0, n); d["w_b_imb5"] = known + rng.normal(0, 1.5, n)      # book: carries the planted signal
        d["w_l_net1"] = rng.normal(size=n); d["w_l_size1"] = rng.normal(size=n)                          # liquidations: pure noise
        d["w_ndx1"] = rng.normal(size=n); d["w_ndx5"] = rng.normal(size=n)                               # macro: pure noise
        wh = np.full(n, np.nan); wh[-60 * 24:] = known[-60 * 24:] + rng.normal(0, 0.7, 60 * 24); d["w_h_net"] = wh; d["w_h_net24"] = wh.copy()   # whales: 60 days of history
        if future: d["w_zz_future"] = (pd.Series(cl).shift(-12) / pd.Series(cl) - 1).values + rng.normal(0, 0.002, n)      # built from the FUTURE
        frames.append(pd.DataFrame(d))
    P = pd.concat(frames, ignore_index=True)
    return P.drop(columns=[c for c in P.columns if c in drop])

def world():
    """panel + trained Arbiter bundle, built once (the expensive part)"""
    if "w" in _W: return _W["w"]
    tmp = tempfile.mkdtemp(); C.DATA_DIR = tmp; C.STATE_DIR = tmp; os.makedirs(f"{tmp}/models", exist_ok=True)
    FD.MIN_D = 3000                                                  # the synthetic discovery window is small
    P = make_panel(); J = FakeJ(P); B = RF.train(J, log=lambda *a: None); RF.save(B)
    R = {"costs": {"default": 0.0035}}; m = FD.fit(J, B, R, log=lambda *a: None); FD._save(m)
    _W["w"] = (J, B, R, m, tmp); return _W["w"]

# ── 1. regularisation ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_noise_shrinks_signal_survives():
    J, B, R, m, _ = world()
    for side in ("long", "short"):
        w = m["sides"][side]["weights"]
        assert "book" in w, w
        sig = abs(w["book"]); noise = [abs(v) for k, v in w.items() if k in ("liq", "macro")]
        assert sig > 0.15, w                                           # the planted signal keeps a real vote
        assert all(x < 0.25 * sig for x in noise), w                  # pure noise stays near zero
    # and the shrinkage comes from the penalty: a very weak C pulls even the signal toward zero
    from sklearn.linear_model import LogisticRegression
    rng = np.random.default_rng(1); x = rng.normal(size=(4000, 2)); y = (rng.random(4000) < 1 / (1 + np.exp(-0.8 * x[:, 0]))).astype(int)
    a = LogisticRegression(C=0.0005).fit(x, y).coef_[0]; b = LogisticRegression(C=1.0).fit(x, y).coef_[0]
    assert abs(a[0]) < abs(b[0]) and abs(a[1]) < 0.05

def test_signal_helps_on_the_unseen_exam():
    J, B, R, m, _ = world()
    for side in ("long", "short"):
        ex = m["sides"][side]["exam"]
        assert ex["fullData"]["ll"] < ex["arbiter"]["ll"], ex          # seeing the book group beats the Arbiter's 9 families on the newest window

# ── 2. no look-ahead ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_lag_rows_and_shifted_groups():
    J, B, R, m, _ = world()
    rows = np.array([100, 5000, 20000]); idx = FD.lag_rows(J, rows, 24)
    assert all(J.coin[i] == J.coin[r] and J.t[i] == J.t[r] - 24 * H for i, r in zip(idx, rows))
    first = np.flatnonzero(J.t == J.t.min())[:1]; assert FD.lag_rows(J, first, 24)[0] == -1       # nothing before the start: neutral, not a crash
    g = FD.groups(J.P, B); assert g["macro"]["shift"] == 24                                         # macro is known a further day later
    x = FD.X_of(J, rows, ["w_ndx5"], 24)[:, 0]; assert np.allclose(x, J.P["w_ndx5"].values[idx].astype(np.float32))

def test_split_has_a_purge_gap_and_the_future_column_is_dropped():
    J, B, R, m, _ = world()
    sp = m["split"]; assert sp["V"][0] - sp["D"][1] >= 48 * H and sp["X"][0] - sp["V"][1] >= 48 * H and J.t_end - sp["X"][1] >= 48 * H
    assert "w_zz_future" in sum(m["leaks"].values(), [])                                            # built from the future: found and removed
    assert not any("w_zz_future" in g["cols"] for g in m["groups"].values())
    assert all("misc-w_zz_future" != k for k in m["sides"]["long"]["weights"])
    bad = FD.leak_scan(J, ["w_b_imb1", "w_l_net1", "w_zz_future"], 0, np.arange(0, len(J.t), 17)); assert bad == ["w_zz_future"]

# ── 3. costs ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_measured_costs_are_applied():
    J, B, R, m, _ = world()
    assert FD.fee_of({"costs": {"default": 0.0035}}) == 0.0035 and FD.fee_of({}) == 0.0035 and FD.fee_of({"costs": {"default": "x"}}) == 0.0035 and FD.fee_of({"costs": {"default": 0.004}}) == 0.004
    rows = RF._rows(J, J.hold0, J.t_end - 48 * H)[:2000]; stp = RF.stop_pct(J.dvol[rows])
    y, r = RF.barrier(J, rows, 1, RF.TARGET, stp, RF.HORIZON); old = C.FEE
    try: C.FEE = 0.0035; y2, r2 = RF.barrier(J, rows, 1, RF.TARGET, stp, RF.HORIZON)
    finally: C.FEE = old
    assert np.allclose(FD.ret_at(r, 0.0035), r2) and (y == y2).all()                                 # the restated returns equal a replay at 0.35%
    assert (FD.breakeven(stp, 0.0035) > FD.breakeven(stp, 0.001)).all() and m["fee"] == 0.0035
    d = {}; FD.publish(J, B, d); assert d["fullData"]["fee"] == 0.0035 and d["fullData"]["vsArbiter"]["long"]["costUsed"] == 0.0035

# ── 4. missing data ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_missing_families_are_neutral_not_a_crash():
    J, B, R, m, tmp = world()
    rows = np.flatnonzero(J.t == J.t.max()); S = RF.score(J, B, rows); fams = {f: np.asarray(v) for f, v in S["long"]["fams"].items()}
    p0 = FD.prob_rows("long", J, rows, fams, B); assert p0 is not None and np.isfinite(p0).all() and ((p0 > 0) & (p0 < 1)).all()
    P2 = J.P.copy(); P2[["w_b_imb1", "w_b_imb5", "w_h_net", "w_h_net24"]] = np.nan                  # a whole source has no data this hour
    J2 = FakeJ(P2); p1 = FD.prob_rows("long", J2, rows, fams, B); assert np.isfinite(p1).all()
    s_ = m["sides"]["long"]; Z, leans, oks = FD._feats(m, "long", J2, rows, fams, B)
    j = list(s_["voices"]).index("book"); assert (Z[:, j] == 0).all() and not oks["book"].any()      # neutral vote
    fams2 = {k: v for k, v in fams.items() if k != "similar"}; assert np.isfinite(FD.prob_rows("long", J, rows, fams2, B)).all()     # a missing family leans 0
    P3 = make_panel(drop=("w_b_imb1", "w_b_imb5", "w_h_net", "w_h_net24", "w_l_net1", "w_l_size1"), days=720)    # sources absent from the panel altogether
    g = FD.groups(P3, B); assert "book" not in g and "liq" not in g and "macro" in g
    assert FD.prob_rows("short", J, rows, fams, B, base=None) is not None and FD.prob_rows("short", J, rows, fams, {"trainedAt": "other"}) is None   # another brain: no odds (caller keeps the Arbiter's)

def test_short_history_group_gets_a_seat_from_the_ledger():
    J, B, R, m, tmp = world(); m = copy.copy(m); assert m["groups"]["whales"]["state"] == "short"
    rng = np.random.default_rng(5); late = np.flatnonzero((J.t > J.t_end - 58 * DAY) & (J.t < J.t_end - 3 * DAY) & (J.t % (3 * H) == 0)); L = []
    for side, sd in (("long", 1), ("short", -1)):
        for i in rng.choice(late, 2500, replace=False):
            y, r = RF.barrier(J, np.array([i]), sd, RF.TARGET, RF.stop_pct(J.dvol[[i]]), RF.HORIZON)
            L.append({"t": int(J.t[i]), "coin": str(J.coin[i]), "side": side, "y": int(y[0]), "ret": float(r[0])})
    Rl = {"ledger": L}; FD.fit_recent(J, B, m, Rl, log=lambda *a: None)
    for side in ("long", "short"):
        r = m["recent"][side]; assert r["use"] and "whales" in r["weights"], r                            # a young source can still earn a vote
        rows = np.flatnonzero(J.t == J.t.max()); S = RF.score(J, B, rows); fams = {f: np.asarray(v) for f, v in S[side]["fams"].items()}
        p1 = FD.prob_from_fams(m, side, J, rows, fams, B); assert np.isfinite(FD._recent_prob(r, J, rows, p1, m["groups"])).all()

# ── 5. the champion cannot be changed ──────────────────────────────────────────────────────────────────────────────────────
def test_contestant_cannot_alter_the_champion():
    J, B, R, m, tmp = world()
    mem = {"referee": {"champ": {"cfg": dict(CH.CHAMP), "history": []}, "chal": {}, "costs": {"default": 0.0035}}}; before = copy.deepcopy(mem["referee"]["champ"])
    FD._MC.clear(); FD.maybe_fit(J, mem, log=lambda *a: None, time_left=1e9)                         # nothing due: only publishes the lean
    assert mem["referee"]["champ"] == before and mem["referee"]["fullData"]["weights"] and mem["referee"]["fullData"]["lean"]
    reg = CH.registry(B); assert FD.NAME in reg and reg[FD.NAME][0] == {"odds": "fulldata"} and reg[FD.NAME][2] == "odds"
    R_ = mem["referee"]; CH.sync(R_, B); assert FD.NAME in R_["chal"] and R_["champ"] == before
    cfg = CH.cfg_of(R_, FD.NAME); assert cfg["odds"] == "fulldata" and R_["champ"]["cfg"].get("odds", "weekly") == "weekly"
    rows = np.flatnonzero(J.t == J.t.max()); S = RF.score(J, B, rows)
    a = RF._cands(J, B, R_, None, CH.cfg_of(R_, "champion"), rows, S, {}); b = RF._cands(J, B, R_, None, cfg, rows, S, {})
    assert np.isfinite(b["long"]["prob"]).all() and not np.allclose(a["long"]["prob"], b["long"]["prob"]) and R_["champ"] == before
    R_["chalScores"] = {FD.NAME: {"ready": True, "better": True, "bets": 50}}; _op = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []; _od = CH._owner_decisions; CH._owner_decisions = lambda: ({}, {})
    try: CH.promote(R_, log=lambda *a: None)          # the owner's decisions (OWNER_PROMOTIONS, approvals.json) are left out: this tests the automatic path
    finally: CH.OWNER_PROMOTIONS = _op; CH._owner_decisions = _od       # earns promotion: queued, never switched in
    assert FD.NAME in R_["promotionPending"] and R_["champ"] == before

if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
    print("all full-data tests passed")

def test_timing_voice():
    import pandas as pd
    t = pd.Timestamp("2026-12-07 13:00", tz="UTC").value // 10**9            # a Monday, 13:00 UTC
    P = pd.DataFrame({"t": [t], "coin": ["BTC"]}); FD.add_timing(P)
    assert abs(P.tod_sin[0] - np.sin(2 * np.pi * 13 / 24)) < 1e-6 and abs(P.dow_sin[0]) < 1e-6 and abs(P.dow_cos[0] - 1) < 1e-6
    assert "timing" in FD.groups(P)
