"""Dec 9: after-shock study (step 3) - side picked on older episodes, graded unseen, Holm-corrected, forward record, Needs you."""
import numpy as np, pandas as pd
from rm import aftershock as A, shocks as SH

H, DAY = 3600, 86400
T0 = 1_600_000_000 // DAY * DAY

def eps(n=200, bounce=0.02, seed=0, live_from=None):
    """synthetic episodes, one every ~3 days: down shocks bounce by `bounce` over 24 h (+noise), up shocks are noise"""
    rng = np.random.default_rng(seed); h = T0 + np.arange(n) * 3 * DAY + rng.integers(0, 20, n) * H
    d = np.where(np.arange(n) % 2 == 0, -1, 1)
    c24 = np.where(d < 0, -bounce, 0.0) + rng.normal(0, 0.01, n); c4 = c24 / 3
    E = pd.DataFrame({"h": h, "level": 2, "kinds": "gap", "main": "gap", "dir": d, "s_gap": rng.uniform(5, 20, n),
                      "cont4": c4, "cont24": c24, "live": False})
    if live_from is not None: E.loc[E.h >= live_from, "live"] = True
    return E

def btc_for(E):
    t = np.arange(E.h.min() - 30 * H, E.h.max() + 30 * H, H); return pd.Series(100.0 + np.arange(len(t)) * 0.01, index=t)

def test_big_uses_only_earlier_episodes():
    E = eps(60); a = A.context(E, None); F = E.copy(); F.loc[F.index[-1], "s_gap"] = 1e6     # a huge last shock
    b = A.context(F, None)
    assert (a.big.values[:-1] == b.big.values[:-1]).all()                    # it cannot change whether any EARLIER episode counts as big
    assert not a.big.values[:A.BIG_MIN_PRIOR].any()                           # too few earlier episodes: never "big"

def test_planted_bounce_is_proven_and_noise_is_not():
    rows, split = A.study(eps(240, bounce=0.02), None)
    assert rows["down/24h"]["side"] == "fade" and rows["down/24h"]["proven"]
    assert not rows["up/24h"].get("proven")
    rows0, _ = A.study(eps(240, bounce=0.0), None)
    assert not any(r.get("proven") for r in rows0.values())

def test_costs_kill_a_tiny_edge():
    rows, _ = A.study(eps(240, bounce=0.002, seed=3), None)                   # 0.2% bounce < 0.35% costs
    assert not rows["down/24h"].get("proven")

def test_side_is_picked_on_older_half_only():
    E = eps(240, bounce=0.02); split = int(np.median(E.h.values)) // DAY * DAY
    E.loc[(E.h >= split) & (E["dir"] < 0), "cont24"] *= -1                    # the newer half CONTINUES instead: a fade must fail there
    rows, _ = A.study(E, None)
    assert rows["down/24h"]["side"] == "fade" and not rows["down/24h"]["proven"] and rows["down/24h"]["netNew"] < 0

def test_holm():
    adj = A.holm({"a": 0.01, "b": 0.02, "c": 0.5})
    assert abs(adj["a"] - 0.03) < 1e-9 and abs(adj["b"] - 0.04) < 1e-9 and adj["c"] == 0.5

def test_forward_record_then_needs_you_then_decline():
    E = eps(300, bounce=0.02); now0 = int(E.h.values[200])
    mem = {}; A.update(E[E.h < now0], None, mem, now=now0, decisions=({}, {}))
    assert "down/24h" in mem["aftershock"]["provenAt"] and not mem["referee"]["aftershockPending"]
    E2 = E.copy(); E2.loc[E2.h >= now0, "live"] = True; now1 = int(E.h.max()) + 2 * DAY
    A.update(E2, None, mem, now=now1, decisions=({}, {}))
    f = mem["aftershock"]["forward"]["down/24h"]
    assert f["trades"] >= A.FWD_N and f["netPerTrade"] > 0 and "down/24h" in mem["referee"]["aftershockPending"]
    A.update(E2, None, mem, now=now1, decisions=({}, {"aftershock:down/24h": "2026-12-09 10:00"}))
    assert "down/24h" not in mem["referee"]["aftershockPending"]

def test_found_in_history_never_counts_as_forward():
    E = eps(300, bounce=0.02); mem = {}
    A.update(E, None, mem, now=int(E.h.max()) + DAY, decisions=({}, {}))
    assert mem["aftershock"]["forward"]["down/24h"]["trades"] == 0           # nothing was caught live

def test_main_is_ranked_against_each_witness_own_bar():
    bars = {"liq": {"watch": 3.0, "alarm": 4.5}, "gap": {"watch": 6.5, "alarm": 11.0}}
    E = pd.DataFrame({"h": [0, 1], "kinds": ["liq,gap", "liq,gap"], "main": ["gap", "gap"], "s_liq": [9.0, 3.3], "s_gap": [12.0, 14.0]})
    out = SH._relabel_main(E, bars)
    assert list(out.main) == ["liq", "gap"]                                   # 9/4.5 = 2x its bar beats 12/11; the raw-score rule said "gap" for both

def test_shadow_voice_knows_the_alarm_direction():
    from rm.test_shocks import panel, T0 as T
    P = panel(shocks=[(24 * 30, -0.06, 0.0)]); R = SH.compute(P)
    bars = SH.learn_bars(R["S"]); _, comb = SH.levels(R["S"], bars, R["breadth"])
    cols = SH.add_features(P, R["S"], comb, R["dir"]); b = P[P.coin == "BTC"].set_index("t"); hs = T + 24 * 30 * H
    assert "sh_dir" in cols and b.loc[hs, "sh_dir"] == 0 and b.loc[hs + H, "sh_dir"] == -1 and b.loc[hs + 5 * H, "sh_dir"] == -1

# ── Dec 9 warning fixes ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_panel_never_mixes_hours():
    from rm import features as F
    P = pd.DataFrame({"coin": ["BTC", "ETH", "BTC", "ETH", "SOL"], "t": [0, 0, H, H, 2 * H]})     # SOL got an hour BTC has not
    out = F._cut_at_btc(P, log=lambda *a: None)
    assert out.t.max() == H and len(out) == 4
    assert len(F._cut_at_btc(P[P.coin != "SOL"], log=lambda *a: None)) == 4

def test_demo_error_clears_after_a_good_copy():
    import inspect
    from rm import demo
    src = inspect.getsource(demo.mirror)
    assert 'D["lastError"] = {"msg": D.pop("error")' in src                   # a later good copy moves the error to history
