"""The minute order book: what is saved, when, and that depletion never looks ahead. Synthetic data only"""
import json, os, re
import numpy as np, pandas as pd, pytest
from rm import bookmin as M
H, DAY = 3600, 86400; T = 1_799_971_200 // DAY * DAY + 10 * H + 300                      # five minutes past ten
def server(gone=(), venues=True):
    asked = []
    def rows(kind, since, now):
        asked.append((kind, since))
        if M.utc(since).strftime("%Y-%m-%d") in gone: return []
        base = [{"t": int(t), "c": c, "mid": 100. + i, "spr": 2., "b02": 1000 + t // 60 % 7, "a02": 900, "b05": 2000, "a05": 2000, "b1": 5000, "a1": 5000, "b2": 9000, "a2": 9000, "cov": 150} for t in range(int(since) // 60 * 60, int(now) + 1, 600 if now - since > H else 60) for i, c in enumerate(("BTC", "ETH", "PEPE"))]
        return base if kind == "depth" else [{**x, "venue": "okx"} for x in base] if venues else []
    rows.asked = asked; return rows
def go(tmp, have=(), live=None, now=T, **k): r = server(**k); L = M.run(list(have), live or {}, now=now, rows=r, out=str(tmp), clock=lambda: 0, log=lambda *a: None); return L, r, sorted(os.path.relpath(os.path.join(d, f), tmp) for d, _, fs in os.walk(tmp) for f in fs)
def test_finished_hours_and_earlier_days_are_saved(tmp_path):
    L, r, f = go(tmp_path); assert sum(x.startswith("book/") for x in f) == 34 and sum(x.startswith("days/") for x in f) == M.RESCUE and M.hour_file(T // H * H) not in f and M.hour_file(T // H * H - H) in f and L["newest"] == T // H * H - 60 and L["venues"] == ["binance", "okx"]
    d = pd.read_parquet(tmp_path / M.hour_file(T // H * H - H)); assert set(d.c) == {"BTC", "ETH"} and len(d) == 240 and d.t.between(T // H * H - H, T // H * H - 60).all() and (d.ask / d.bid - 1).iloc[0] == pytest.approx(2e-4, rel=1e-3)
def test_a_saved_file_is_never_written_again(tmp_path):
    _, _, f = go(tmp_path / "a"); L, r, g = go(tmp_path / "b", have=f, live={"born": 5}); assert not [x for x in g if x.startswith("book/")] and len(g) == M.RESCUE and not set(f) & set(g) and L["born"] == 5 and L["hours"] == 34
def test_the_running_hour_waits(tmp_path): _, _, f = go(tmp_path, now=T // H * H + 60); assert M.hour_file(T // H * H - H) not in f
def test_a_day_the_server_no_longer_has_is_asked_once(tmp_path):
    k = M.utc(T // DAY * DAY - 2 * DAY).strftime("%Y-%m-%d"); L, _, f = go(tmp_path / "a", gone=(k,)); assert k in L["none"] and f"days/{k}.parquet" not in f; _, r, _ = go(tmp_path / "b", have=f, live=L, gone=(k,)); assert T // DAY * DAY - 2 * DAY not in [s for _, s in r.asked]
def test_a_silent_server_keeps_what_is_there(tmp_path):
    def boom(*a): raise RuntimeError("no")
    L = M.run(["book/2026-12-30/08.parquet"], {"newest": 7}, now=T, rows=boom, out=str(tmp_path), clock=lambda: 0, log=lambda *a: None); assert L["errors"] == {"server": "RuntimeError"} and L["newest"] == 7 and L["hours"] == 1
def minutes(n=200, seed=0): g = np.random.default_rng(seed); return pd.DataFrame({"t": T + 60 * np.arange(n), "c": "BTC", "venue": "binance", **{k: g.uniform(500, 1500, n) for k in ("b02", "a02", "b1", "a1")}})
def test_depletion_shows_money_leaving():
    d = minutes(); d[["b02", "a02"]] = 1000.; d.loc[150:, "a02"] = 300.; q = M.depletion(d); assert q.a02_left60[150] == pytest.approx(.3) and q.b02_left60[150] == 1 and q.lean[150] == pytest.approx(7 / 13) and np.isnan(q.a02_left60[10])
def test_depletion_never_looks_ahead_or_across_a_gap():
    d = minutes(); q = M.depletion(d); e = d.copy(); e.loc[120:, ["b02", "a02", "b1", "a1"]] = 9e9; pd.testing.assert_frame_equal(q[:120], M.depletion(e)[:120]); g = d.drop(range(100, 130)); assert np.isnan(M.depletion(g).b02_left5.iloc[100])
def test_health():
    V = {"at": T, "newest": T - H, "full": 99.0, "hours": 3, "days": 1, "errors": {}}; assert M.health({"bookmin": V}, T)[0] and not M.health({"bookmin": V}, T + 5 * H)[0] and not M.health({"bookmin": {**V, "full": 40}}, T)[0] and not M.health({})[0]; json.dumps(V)
def test_its_job_only_adds_files():
    d = os.path.dirname(os.path.abspath(M.__file__)); y = open(os.path.join(os.path.dirname(d), ".github/workflows/fast.yml")).read(); job = re.split(r"\n  [a-z]+:\n", y[y.index("\n  book:") + 1:])[0]; assert set(re.findall(r"refs/heads/([a-z-]+)", job)) == {"book"} and "force" not in job and "continue-on-error: true" in job and set(re.findall(r"secrets\.([A-Z_]+)", job)) == {"RM_RELAY_KEY", "RM_OWN_RELAY"} and "needs:" not in job
    for f in ("realcopy", "shorts", "blitz", "referee", "gatekeeper", "fast", "impulse_live", "gen2", "chairs"): assert "bookmin" not in open(os.path.join(d, f + ".py")).read()
