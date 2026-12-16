"""Flow lab (owner, Dec 10): collects, knows when data is enough, tests honestly, promotes and paper-trades by itself."""
import numpy as np, pandas as pd, pytest
from rm import flowlab as FL

STEP, DAY = 300, 86400
T0 = 1_790_000_000 // DAY * DAY

def market(days=45, coins=FL.COINS[:8], edge=0.0, seed=0):
    """5-minute bars. With edge > 0, a sudden move with a volume surge and aggressive flow keeps drifting the same way for an hour."""
    rng = np.random.default_rng(seed); rows = []
    n = days * DAY // STEP
    for coin in coins:
        r = rng.normal(0, 0.002, n); v = rng.uniform(80, 120, n); tb = v * rng.uniform(0.45, 0.55, n)
        for k in rng.integers(400, n - 40, n // 300):
            d = rng.choice([-1, 1]); r[k] += d * 0.02; v[k] *= 6; tb[k] = v[k] * (0.85 if d > 0 else 0.15)
            r[k + 1:k + 13] += d * edge / 12
        c = 100 * np.exp(np.cumsum(r)); o = np.r_[100, c[:-1]]
        hi = np.maximum(o, c) * 1.0005; lo = np.minimum(o, c) * 0.9995
        rows.append(pd.DataFrame({"coin": coin, "t": T0 + np.arange(n) * STEP, "o": o, "h": hi, "l": lo, "c": c, "v": v, "tb": tb}))
    return pd.concat(rows, ignore_index=True)

def frames(kl): return {c: FL.frame(c, kl) for c in sorted(set(kl.coin))}

def test_one_minute_candles_become_complete_five_minute_bars():
    rows = [[T0 + 60 * i, 1 + i, 2 + i, 0.5, 1.5 + i, 10, 6] for i in range(12)]                  # 12 minutes: two full bars, one partial
    g = FL.kl_5m(rows)
    assert list(g.t) == [T0, T0 + 300] and g.o.iloc[0] == 1 and g.c.iloc[0] == 1.5 + 4 and g.h.iloc[1] == 2 + 9 and g.v.iloc[0] == 50 and g.tb.iloc[0] == 30

def test_server_minutes_become_five_minute_bars():
    book = FL.agg_server("book", [{"c": "BTC", "t": T0 + 10, "b1": 3, "a1": 1}, {"c": "BTC", "t": T0 + 70, "b1": 1, "a1": 1}, {"c": "PEPE", "t": T0, "b1": 1, "a1": 1}])
    assert list(book.coin) == ["BTC"] and abs(book.imb.iloc[0] - 0.25) < 1e-9
    liq = FL.agg_server("liq", [{"c": "ETH", "t": T0, "long": 5, "short": 1}, {"c": "ETH", "t": T0 + 120, "long": 2, "short": 0}])
    assert liq.liqL.iloc[0] == 7 and liq.liqS.iloc[0] == 1
    prem = FL.agg_server("prem", [{"c": "SOL", "t": T0, "mark": 101, "index": 100}])
    assert abs(prem.prem.iloc[0] - 100) < 1e-6

def test_ready_only_with_enough_complete_days_and_coins():
    kl = market(days=31)
    r = FL.readiness(frames={"kl": kl, "book": kl[kl.t < T0 + 10 * DAY].assign(imb=0.1)})
    assert r["kl"]["ready"] and r["kl"]["coins"] == 8 and not r["book"]["ready"] and r["book"]["days"] == 10
    r = FL.readiness(frames={"kl": market(days=31, coins=FL.COINS[:7])}); assert not r["kl"]["ready"]          # 7 coins < 8

def test_entry_is_the_next_bars_open_and_a_gap_fills_at_the_open():
    t = T0 + np.arange(10) * STEP
    f = pd.DataFrame({"o": [100, 101, 102, 103, 104, 90, 90, 90, 90, 90], "h": [101, 101.5, 102.5, 103.5, 104.5] + [91] * 5, "l": [100, 101, 102, 103, 104] + [89] * 5,
                      "c": [100, 101, 102, 103, 104, 90, 90, 90, 90, 90], "sd": [0.001] * 10}, index=t)
    sig = np.zeros(10); sig[0] = 1
    (te, r), = FL.simulate(f, sig, ("trail", 8), 0.0)
    assert te == T0 and abs(r - (90 / 101 - 1)) < 1e-9                                    # entered at 101 (next open); gap -> filled at 90, not the stop

def test_a_real_edge_passes_on_unseen_days():
    kl = market(days=45, edge=0.03, seed=1); ready = FL.readiness(frames={"kl": kl})
    res = FL.run_battery(frames(kl), ["ignition", "book"], ready)
    assert res["ignition"]["passed"], res["ignition"] and "book" not in res                # book has no data: not tested at all
    assert res["ignition"]["test"]["trades"] >= 40 and all(s > 0 for s in res["ignition"]["test"]["slices"])

def test_pure_noise_does_not_pass():
    kl = market(days=45, edge=0.0, seed=2); ready = FL.readiness(frames={"kl": kl})
    res = FL.run_battery(frames(kl), ["ignition"], ready)
    assert not res["ignition"]["passed"] and "not proven" in res["ignition"]["verdict"]

def test_maybe_test_runs_when_ready_promotes_and_waits_a_week(monkeypatch):
    kl = market(days=45, edge=0.03, seed=1)
    monkeypatch.setattr(FL, "load_frames", lambda: frames(kl))
    R = {"flowlab": {"ready": FL.readiness(frames={"kl": kl})}}; now = T0 + 46 * DAY
    res = FL.maybe_test(R, log=lambda *a: None, now=now)
    rule = R["flowlab"]["rules"]["ignition"]; assert res["ignition"]["passed"] and rule["acct"]["cash"] == 500.0
    assert FL.maybe_test(R, log=lambda *a: None, now=now + DAY) is None                     # not due again for a week
    assert FL.maybe_test(R, log=lambda *a: None, now=now + 8 * DAY) is not None
    R2 = {"flowlab": {"ready": FL.readiness(frames={"kl": kl})}}
    assert FL.maybe_test(R2, log=lambda *a: None, now=now, time_left=60) is None             # never squeezed into a run without time

def test_nothing_ready_nothing_tested():
    R = {"flowlab": {"ready": {"kl": {"ready": False}}}}
    assert FL.maybe_test(R, log=lambda *a: None, now=T0) is None and "tests" not in R["flowlab"]

def _rule(exit_=("hold", 12)):
    return {"family": "ignition", "params": {"N": 3, "z": 3, "f": 0.05}, "exit": list(exit_),
            "acct": {"start": 500.0, "cash": 500.0, "equity": 500.0, "open": {}, "closed": [], "lastBar": {}}}

def test_paper_trader_opens_on_a_signal_and_closes_on_time():
    kl = market(days=3, coins=("BTC",), edge=0.03, seed=3); f = FL.frame("BTC", kl)
    sig = FL.signal("ignition", f, {"N": 3, "z": 3, "f": 0.05}); k = int(np.flatnonzero(sig)[-1])
    fk = f.iloc[:k + 1]; t_end = int(fk.index[-1]) + STEP
    mins = [[t_end - 60, 100, 100, 100, 100.0]]
    R = {"flowlab": {"rules": {"ignition": _rule()}}}
    out = FL.trade(R, log=lambda *a: None, now=t_end, fetch=lambda coin, rule: (fk, mins) if coin == "BTC" else (None, []))
    A = R["flowlab"]["rules"]["ignition"]["acct"]; p = A["open"]["BTC"]
    assert out[0]["open"] == "BTC" and p["entry"] == 100.0 and p["side"] == int(sig[k])
    later = [[t_end + 60 * i, 100, 101, 99, 100 + p["side"] * 0.5] for i in range(70)]
    FL.trade(R, log=lambda *a: None, now=t_end + 70 * 60, fetch=lambda coin, rule: (fk, later) if coin == "BTC" else (None, []))
    c = A["closed"][-1]; assert c["how"].startswith("time (60 min)") and abs(c["pct"] - (0.5 - 0.15)) < 1e-6 and "BTC" not in A["open"]
    FL.trade(R, log=lambda *a: None, now=t_end + 75 * 60, fetch=lambda coin, rule: (fk, later) if coin == "BTC" else (None, []))
    assert "BTC" not in A["open"]                                                           # the same bar never opens twice

def test_paper_trader_trailing_stop_on_minute_prices():
    R = {"flowlab": {"rules": {"ignition": _rule(("trail", 288))}}}; A = R["flowlab"]["rules"]["ignition"]["acct"]
    A["open"]["BTC"] = {"coin": "BTC", "side": 1, "entry": 100.0, "t0": T0, "checked": T0, "best": 100.0, "exit": ["trail", 288], "dist": 0.01, "bar": T0 - 300}
    mins = [[T0, 100, 103, 100, 103], [T0 + 60, 103, 103, 101.5, 101.6]]                   # best 103 -> stop 101.97: hit
    FL.trade(R, log=lambda *a: None, now=T0 + 120, fetch=lambda coin, rule: (pd.DataFrame({"sd": [0.001]}, index=[T0]), mins) if coin == "BTC" else (None, []))
    c = A["closed"][-1]; assert c["how"] == "trailing stop" and abs(c["exit"] - 103 * 0.99) < 1e-9

def test_a_losing_rule_retires_itself():
    R = {"flowlab": {"rules": {"ignition": _rule()}}}; A = R["flowlab"]["rules"]["ignition"]["acct"]
    A["closed"] = [{"pct": -0.1}] * 40
    out = FL.trade(R, log=lambda *a: None, now=T0, fetch=lambda coin, rule: (None, []))
    assert R["flowlab"]["rules"]["ignition"]["retired"] and any("retired" in o for o in out)


# ── the bridge to the Arbiter ────────────────────────────────────────────────────────────────────────
def _calls(kl, edge, seed=0, per_day=40):
    """scored Arbiter calls on the hour; with edge > 0, calls the last 15 minutes moved clearly against end worse"""
    rng = np.random.default_rng(seed); fr = {c: FL._with_derived(FL.frame(c, kl)) for c in sorted(set(kl.coin))}; out = []
    t_first = T0 + 3 * DAY; t_last = int(kl.t.max()) - DAY
    for t in range(t_first, t_last, DAY):
        for k in range(per_day):
            c = rng.choice(list(fr)); h = t + int(rng.integers(0, 24)) * 3600; side = rng.choice(["long", "short"]); s = 1 if side == "long" else -1
            z = s * FL._confirm_val(fr[c], "z3", h); day_luck = np.sin(h / DAY) * 0.01
            r = rng.normal(0.002 + day_luck, 0.02) - (edge if np.isfinite(z) and z <= -1.0 else 0.0)
            out.append({"t": h, "coin": c, "side": side, "ret": r, "y": int(r > 0)})
    return out, fr

def test_bridge_reading_uses_only_the_bar_that_closed_at_the_calls_hour():
    t = T0 + np.arange(4) * STEP
    f = pd.DataFrame({"z3": [1.0, 2.0, 3.0, 4.0]}, index=t)
    assert FL._confirm_val(f, "z3", T0 + 2 * STEP) == 2.0                    # the call at T0+10min reads the bar T0+5..10, never T0+10..15
    assert np.isnan(FL._confirm_val(f, "z3", T0))                            # no closed bar: no reading

def test_bridge_exam_passes_a_real_confirmation_and_the_contestant_skips_those_calls():
    kl = market(days=45, edge=0.0, seed=4); calls, fr = _calls(kl, edge=0.02, seed=4)
    res = FL.confirm_exam(calls, fr, {"kl": {"ready": True}})
    assert res["passed"], res
    assert res["rule"]["feat"] in ("trend15", "trend30", "trend60")
    R = {"flowlab": {"confirm": res, "confirmAdmitted": "x"}}; sk = FL.confirm_skip(R, [c["coin"] for c in calls[:400]], [c["t"] for c in calls[:400]], "long", frames=fr)
    z = np.array([FL._confirm_val(fr[c["coin"]], res["rule"]["col"], c["t"]) for c in calls[:400]])
    assert (sk == (np.isfinite(z) & (z <= -res["rule"]["thr"]))).all() and sk.any()

def test_bridge_exam_fails_on_noise_and_a_failed_exam_never_skips():
    kl = market(days=45, edge=0.0, seed=6); calls, fr = _calls(kl, edge=0.0, seed=6)
    res = FL.confirm_exam(calls, fr, {"kl": {"ready": True}})
    assert not res["passed"]
    assert not FL.confirm_skip({"flowlab": {"confirm": res}}, ["BTC"], [T0 + 10 * DAY], "long", frames=fr).any()
    assert not FL.confirm_skip({}, ["BTC"], [T0], "short").any()

def test_bridge_waits_for_enough_calls():
    assert "waiting" in FL.confirm_exam([], {}, {})["verdict"]

def test_contestant_races_only_while_its_exam_is_passed():
    from rm import challengers as CH
    R = {"flowlab": {"confirm": {"passed": False, "verdict": "not proven: x"}}}
    CH.sync(R, None, log=lambda *a: None)
    assert "flow-confirm" not in R["chal"] and "waiting for the flow lab's exam" in R["chalRejected"]["flow-confirm"]
    R["flowlab"]["confirmAdmitted"] = "2026-12-10 15:00"; CH.sync(R, None, log=lambda *a: None)
    assert R["chal"]["flow-confirm"]["change"] == {"flowconfirm": True} and R["chal"]["flow-confirm"]["kind"] == "policy"
    cfg = CH.cfg_of(R, "flow-confirm"); champ = CH.cfg_of(R, "champion")
    assert cfg == {**champ, "flowconfirm": True, **CH.NO_SIZING}                              # exactly the main Arbiter (upgrades included) plus the filter
    born = R["chal"]["flow-confirm"]["born"]; CH.sync(R, None, log=lambda *a: None)
    assert R["chal"]["flow-confirm"]["born"] == born                          # once admitted it stays: the race decides, the exam does not flip it

def test_real_grading_filters_only_the_contestant_and_a_lab_failure_only_stops_it(monkeypatch):
    import types
    from rm import referee as RF, challengers as CH
    monkeypatch.setattr(RF, "stop_pct", lambda d: np.full(len(np.atleast_1d(d)), 0.04))
    n = 4; rows = np.arange(n); hrs = T0 + 10 * DAY + rows * 3600
    J = types.SimpleNamespace(t=hrs, dvol=np.full(n, 0.02), coin=np.array(["BTC", "ETH", "BTC", "PEPE"]))
    fams = {f"f{k}": np.full(n, 0.70) for k in range(4)}
    S = {"short": {"prob": np.full(n, 0.95), "fams": fams, "unfamiliar": np.zeros(n, bool)}}
    B = {"sides": {"short": {"margin": 0.12, "base": 0.62, "order": [], "live": True}}}
    fr = {"BTC": pd.DataFrame({"z3": [3.0, -3.0]}, index=[hrs[0] - STEP, hrs[2] - STEP]),      # BTC rising hard at call 0 (against a short), falling at call 2
          "ETH": pd.DataFrame({"z3": [0.1]}, index=[hrs[1] - STEP])}
    monkeypatch.setattr(FL, "_live_frames", lambda col: fr)
    R = {"flowlab": {"confirm": {"passed": True, "rule": {"feat": "trend15", "col": "z3", "thr": 1.0}}, "confirmAdmitted": "x"}}
    champ = RF._cands(J, B, R, None, CH.cfg_of(R, "champion"), rows, S, {})["short"]["grade"]
    me = RF._cands(J, B, R, None, CH.cfg_of({"chal": {"flow-confirm": {"change": {"flowconfirm": True}}}}, "flow-confirm"), rows, S, {})["short"]["grade"]
    assert all(g is not None for g in champ)                                  # the main Arbiter is untouched
    assert me[0] is None and list(me[1:]) == list(champ[1:])                  # only the call the flow points against is skipped; no reading (PEPE) = kept
    def boom(col): raise OSError("disk")
    monkeypatch.setattr(FL, "_live_frames", boom)                            # a lab failure skips nothing: the contestant equals the Arbiter
    assert list(RF._cands(J, B, R, None, CH.cfg_of({"chal": {"flow-confirm": {"change": {"flowconfirm": True}}}}, "flow-confirm"), rows, S, {})["short"]["grade"]) == list(champ)
    assert all(g is not None for g in RF._cands(J, B, R, None, CH.cfg_of(R, "champion"), rows, S, {})["short"]["grade"])


def test_exam_uses_only_calls_the_arbiter_could_take(monkeypatch):
    from rm import archive
    monkeypatch.setattr(archive, "read", lambda name: [])
    led = [{"t": T0, "coin": "BTC", "side": "long", "y": 1, "ret": 0.02, "prob": 0.70, "need": 0.75, "unf": False},      # within 10 points of the bar: in
           {"t": T0, "coin": "BTC", "side": "short", "y": 0, "ret": -0.04, "prob": 0.40, "need": 0.75, "unf": False},    # far below: out
           {"t": T0, "coin": "BTC", "side": "long", "y": 1, "ret": 0.02, "prob": 0.90, "need": 0.75, "unf": True},       # unfamiliar: out
           {"t": T0, "coin": "PEPE", "side": "long", "y": 1, "ret": 0.02, "prob": 0.90, "need": 0.75, "unf": False},     # not a lab coin: out
           {"t": T0, "coin": "ETH", "side": "long", "y": 1, "ret": float("nan"), "prob": 0.90, "need": 0.75},            # broken result: out
           {"t": T0, "coin": "ETH", "side": "long", "y": None, "ret": None, "prob": 0.90, "need": 0.75}]                 # not scored yet: out
    assert [x["side"] for x in FL.scored_calls({"ledger": led})] == ["long"] and len(FL.scored_calls({"ledger": led})) == 1

def test_calls_without_any_reading_do_not_set_the_split():
    f = pd.DataFrame({"z3": [2.0]}, index=[T0 + 50 * DAY - STEP])
    calls = [{"t": T0 + d * DAY, "coin": "BTC", "side": "long", "ret": 0.01} for d in range(60)]
    rows = FL.confirm_rows(calls, {"BTC": FL._with_derived(f)}, ["trend15"])
    assert [r[0] for r in rows] == [T0 + 50 * DAY]

def test_gain_counts_a_day_once_with_both_sides_and_is_minus_the_skipped_returns():
    rows = [(T0 + 3600, "long", -0.03, {"trend15": -2.0}), (T0 + 3600, "short", 0.03, {"trend15": 2.0}), (T0 + 7200, "long", 0.01, {"trend15": 0.0}),
            (T0 + DAY, "short", 0.02, {"trend15": -2.0})]
    g, kept, sk = FL._gain_days(rows, "trend15", 1.0)
    assert g == [(T0, 0.03), (T0 + DAY, -0.02)] and kept == 2 and sk == 2

def test_each_look_tightens_the_bar_and_a_pass_is_final(monkeypatch):
    monkeypatch.setattr(FL, "scored_calls", lambda R: calls)
    kl = market(days=45, edge=0.0, seed=4); calls, fr = _calls(kl, edge=0.02, seed=4)
    R = {"flowlab": {"ready": {"kl": {"ready": True}}}}
    r1 = FL.run_confirm(R, log=lambda *a: None, now=T0, frames=fr)
    assert r1["looks"] == 1 and r1["alpha"] == 0.05 and r1["passed"] and FL.admitted(R)
    assert FL.run_confirm(R, log=lambda *a: None, now=T0, frames=fr) is R["flowlab"]["confirm"] and R["flowlab"]["confirmLooks"] == 1
    R2 = {"flowlab": {"ready": {"kl": {"ready": True}}, "confirmLooks": 9}}
    assert FL.run_confirm(R2, log=lambda *a: None, now=T0, frames=fr)["alpha"] == 0.005
    monkeypatch.setattr(FL, "scored_calls", lambda R: [])
    R3 = {"flowlab": {}}; FL.run_confirm(R3, log=lambda *a: None, now=T0, frames={}); assert R3["flowlab"]["confirmLooks"] == 0    # waiting: no look used

def test_the_race_can_promote_a_filter_that_earns_more_with_fewer_trades(monkeypatch):
    from rm import challengers as CH, archive, integrity as IG
    monkeypatch.setattr(archive, "read", lambda name: [])
    monkeypatch.setattr(IG, "seq_decision", lambda nb, t, days, racing: ("promote", "crossed") if t > 0 else ("futility", "behind"))
    monkeypatch.setattr(IG, "audit", lambda *a, **k: None)
    def led(filter_good):
        out = []
        for k in range(60):                                                   # 60 separate 6-hour windows over 15 days
            t = T0 + k * 6 * 3600; bad = k % 3 == 0; r = -0.04 if bad else 0.02
            skip = bad if filter_good else not bad                             # a good filter skips the losers, a bad one the winners
            out.append({"t": t, "coin": "BTC", "side": "short", "y": int(r > 0), "ret": r,
                        "cp": {"champion": {"p": 0.7, "g": "A"}, "flow-confirm": {"p": 0.7, "g": None if skip else "A"}}})
        return out
    for good in (True, False):
        R = {"ledger": led(good), "chal": {"flow-confirm": {"kind": "policy", "born": "2026-01-01 00:00", "change": {"flowconfirm": True}}}, "acct": {}}
        res = CH.evaluate(R, log=lambda *a: None)["flow-confirm"]
        assert res["me"]["aPerDay"] < res["champion"]["aPerDay"]             # fewer trades by design
        assert bool(res["better"]) == good, res                              # promoted only when it earns more per day


# ── Dec 11: readings for every coin the Arbiter scans ──────────────────────────────────────────────
def _minutes(days=6, seed=7):
    rng = np.random.default_rng(seed); n = days * 1440; c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0008, n))); o = np.r_[100, c[:-1]]
    v = rng.uniform(5, 15, n); return [[T0 + 60 * i, o[i], max(o[i], c[i]) * 1.0003, min(o[i], c[i]) * 0.9997, c[i], v[i], v[i] * rng.uniform(0.3, 0.7)] for i in range(n)]

def test_readings_built_run_by_run_equal_the_full_history(monkeypatch, tmp_path):
    from rm import config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); M = _minutes()
    def fake(coin, start, end, pages):
        rows = [m for m in M if start <= m[0] < end][: 1000 * pages]; return rows, max(1, -(-len(rows) // 1000)) if rows else 0
    monkeypatch.setattr(FL, "_klines", fake)
    end0 = T0 + 6 * DAY
    monkeypatch.setattr(FL, "KEEP_DAYS", 6)
    for k in range(1, 25):                                                    # 24 runs, 3 pages each: back-fill, then hour by hour
        FL.collect_readings(T0 + min(6 * DAY, k * 6 * 3600) + 17 * 60, pages=3, coins=["BTC"])
    got = FL._load("read"); got = got[got.coin == "BTC"].set_index("t")
    full = FL.hourly_readings("BTC", FL.kl_5m([m for m in M if m[0] < end0]), 0).set_index("t")
    common = got.index.intersection(full.index); assert len(common) >= 100
    for c in FL.READ_COLS:
        a, b = got.loc[common, c].values.astype(float), full.loc[common, c].values.astype(float)
        ok = np.isfinite(b); assert (np.isfinite(a) == ok).all(), c
        assert np.allclose(a[ok], b[ok], rtol=1e-3, atol=1e-3), c
    assert len(FL._load("buf")) <= (FL.BUF_DAYS * 288 + 2)                    # only the 2-day buffer is kept as 5-minute bars

def test_reading_frames_align_with_the_exam_and_the_live_filter(monkeypatch):
    read = pd.DataFrame({"coin": ["SOL", "SOL"], "t": [T0 + 3600, T0 + 7200], "z3": [2.0, -2.0], "z6": [0.0, 0.0], "z12": [0.0, 0.0], "flc6": [0.1, -0.1]})
    fr = FL.reading_frames(read=read, book=pd.DataFrame(), prem=pd.DataFrame())
    assert FL._confirm_val(fr["SOL"], "z3", T0 + 3600) == 2.0 and FL._confirm_val(fr["SOL"], "flc6", T0 + 7200) == -0.1
    R = {"flowlab": {"confirm": {"passed": True, "rule": {"feat": "trend15", "col": "z3", "thr": 1.0}}, "confirmAdmitted": "x"}}
    assert list(FL.confirm_skip(R, ["SOL", "SOL"], [T0 + 3600, T0 + 7200], "short", frames=fr)) == [True, False]

def test_every_scanned_coin_is_covered_and_odd_symbols_map():
    from rm import config as C
    sc = FL.scan_coins(); assert "LUNA" not in sc and "1000PEPE" in sc and len(sc) == len(C.COINS) - 3
    assert FL.spot_sym("1000PEPE") == "PEPEUSDT" and FL.spot_sym("BTC") == "BTCUSDT"


# ── review fixes, Dec 11 ─────────────────────────────────────────────────────────────────────────────
def test_a_hanging_binance_api_never_holds_the_run(monkeypatch, tmp_path):
    from rm import config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); calls = []
    class Boom:
        def get(self, *a, **k): calls.append(1); raise TimeoutError("hang")
    monkeypatch.setattr(FL, "S", Boom())
    out = FL.collect_readings(T0 + 200 * DAY, coins=["BTC", "ETH", "SOL", "XRP", "BNB", "ADA"])
    assert len(calls) == 3 and out["hours"] == 0                                # stops after 3 failures, not one timeout per coin
    t = __import__("time").time(); monkeypatch.setattr(FL, "S", Boom()); calls.clear()
    FL.FETCH.update(deadline=t - 1, fails=0); assert FL._klines("BTC", 0, 10 ** 9, 5) == ([], 0) and not calls    # past the deadline: no call
    FL.FETCH.update(deadline=None, fails=0)

def test_coins_without_a_spot_market_are_skipped_and_retried_weekly(monkeypatch, tmp_path):
    from rm import config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); seen = []
    monkeypatch.setattr(FL, "_klines", lambda coin, s, e, p: (seen.append(coin), ([], 1))[1])
    now = T0 + 200 * DAY
    assert FL.collect_readings(now, coins=["KAS"])["noSpot"] == ["KAS"]
    FL.collect_readings(now + DAY, coins=["KAS"]); assert seen == ["KAS"]     # skipped for a week
    FL.collect_readings(now + 8 * DAY, coins=["KAS"]); assert seen == ["KAS", "KAS"]

def test_an_unreadable_store_is_never_replaced_by_the_new_rows_alone(monkeypatch, tmp_path):
    from rm import config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); import os
    os.makedirs(tmp_path / "collect"); (tmp_path / "collect" / "rec5m_read.parquet").write_bytes(b"broken")
    with pytest.raises(Exception): FL._store("read", pd.DataFrame({"coin": ["BTC"], "t": [T0], "z3": [1.0]}), T0)
    assert (tmp_path / "collect" / "rec5m_read.parquet").read_bytes() == b"broken"

def test_bridge_exam_waits_for_every_coin_then_runs_weekly(monkeypatch):
    ran = []; monkeypatch.setattr(FL, "run_confirm", lambda R, log, now: ran.append(now) or {"verdict": "x"})
    R = {"flowlab": {"ready": {"read": {"ready": False}}}}
    assert FL.maybe_confirm(R, now=T0) is None and not ran
    R["flowlab"]["ready"]["read"]["ready"] = True
    FL.maybe_confirm(R, now=T0); FL.maybe_confirm(R, now=T0 + DAY); assert ran == [T0]
    FL.maybe_confirm(R, now=T0 + 8 * DAY); assert ran == [T0, T0 + 8 * DAY]
    R["flowlab"]["confirmAdmitted"] = "x"; FL.maybe_confirm(R, now=T0 + 30 * DAY); assert len(ran) == 2      # admitted: the race decides

def test_read_is_not_ready_while_any_coin_is_behind(monkeypatch):
    monkeypatch.setattr(FL, "collect_kl", lambda now, log: {}); monkeypatch.setattr(FL, "collect_server", lambda now, log: {})
    monkeypatch.setattr(FL, "collect_readings", lambda now, log: {"hours": 5, "behind": 3})
    monkeypatch.setattr(FL, "readiness", lambda now: {"read": {"ready": True, "need": "n"}})
    R = {}; FL.collect(R, log=lambda *a: None, now=T0); assert not R["flowlab"]["ready"]["read"]["ready"] and "3 coins behind" in R["flowlab"]["ready"]["read"]["need"]
    monkeypatch.setattr(FL, "collect_readings", lambda now, log: {"hours": 5, "behind": 0})
    FL.collect(R, log=lambda *a: None, now=T0); assert R["flowlab"]["ready"]["read"]["ready"]

def test_the_standalone_battery_does_not_rerun_because_readings_became_ready(monkeypatch):
    monkeypatch.setattr(FL, "maybe_confirm", lambda *a, **k: None)
    R = {"flowlab": {"ready": {"read": {"ready": True}, "kl": {"ready": False}}, "testedAt": "x", "testedT": T0}}
    assert FL.maybe_test(R, log=lambda *a: None, now=T0 + DAY) is None

def test_lab_files_are_not_auto_wired_as_witnesses():
    from rm import livew
    for f in ("rec5m_kl.parquet", "rec5m_buf.parquet", "rec5m_book.parquet", "rec5m_liq.parquet", "rec5m_prem.parquet", "rec5m_read.parquet"):
        assert f in livew.KNOWN_COLLECT

def test_live_readings_load_only_the_rules_column():
    read = pd.DataFrame({"coin": ["SOL"], "t": [T0 + 3600], "z3": [2.0], "z6": [0.0], "z12": [0.0], "flc6": [0.1]})
    fr = FL.reading_frames(read=read, book=pd.DataFrame(), prem=pd.DataFrame(), cols=["z3"])
    assert list(fr["SOL"].columns) == ["z3"]


def test_lab_results_are_plain_json_even_from_float32_tables():
    import json
    kl = market(days=45, edge=0.03, seed=1)
    for c in ("o", "h", "l", "c", "v", "tb"): kl[c] = kl[c].astype("float32")          # as stored on the state branch
    res = FL.run_battery(frames(kl), ["ignition"], FL.readiness(frames={"kl": kl}))
    json.dumps(res)                                                          # Dec 11: a float32 here once stopped the hourly save
    calls, fr = _calls(market(days=45, seed=4), edge=0.02, seed=4)
    json.dumps(FL.confirm_exam(calls, fr, {"kl": {"ready": True}}))

def test_memory_saves_even_with_a_stray_numpy_number(tmp_path, monkeypatch):
    import json, numpy as np
    from rm import run as RUN, config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path))
    mem = {"seen": [], "families": {}, "x": {"a": [np.float32(1.5), np.int64(3)], "b": np.array([1, 2]), "c": {1, 2}}}
    RUN.save_memory(mem)
    d = json.load(open(tmp_path / "memory.json")); assert d["x"] == {"a": [1.5, 3], "b": [1, 2], "c": [1, 2]}

def test_liq_coin_day_counts_when_kline_day_is_complete_even_with_sparse_rows():
    kl = market(days=31)
    liq = pd.DataFrame({"coin": list(kl.coin.unique()), "t": T0 + 5 * STEP, "liqL": 1.0, "liqS": 0.0})   # one row per coin, whole month
    r = FL.readiness(frames={"kl": kl, "liq": liq})
    assert r["liq"]["ready"] and r["liq"]["coins"] == 8 and r["liq"]["days"] == 31
    r = FL.readiness(frames={"kl": kl[kl.t < T0 + 10 * DAY], "liq": liq}); assert not r["liq"]["ready"] and r["liq"]["days"] == 10
    late = liq.assign(t=T0 + 20 * DAY)                                                                 # first liquidation on day 20: earlier days do not count
    assert FL.readiness(frames={"kl": kl, "liq": late})["liq"]["days"] == 11

def test_liq_not_complete_without_klines_and_other_kinds_unchanged():
    kl = market(days=31)
    liq = pd.DataFrame({"coin": list(kl.coin.unique()), "t": T0 + 5 * STEP, "liqL": 1.0, "liqS": 0.0})
    r = FL.readiness(frames={"kl": kl.iloc[0:0], "liq": liq}); assert not r["liq"]["ready"] and r["liq"]["coins"] == 0
    r = FL.readiness(frames={"kl": kl, "book": kl.assign(imb=0.1)}); assert r["book"]["ready"] and r["book"]["days"] == 31
