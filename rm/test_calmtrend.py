"""Dec 22: calm-trend contestant (exactly the studied rule, no look-ahead, forward only, never touches Blitz or the real account) and the voter map."""
import numpy as np, pytest
from rm import calmtrend as CT, votermap as VM
H = 3600; T0 = 1_760_000_000 // H * H

def ref_sim(O, Hh, L, C, e, sd, S=.04, k=2.0, maxh=720):                                  # the study's sim2, in plain Python
    e0 = O[e]; stop, best = -S, 0.0
    for j in range(e, min(e + maxh, len(O))):
        if sd > 0: a, w, o, c = Hh[j] / e0 - 1, L[j] / e0 - 1, O[j] / e0 - 1, C[j] / e0 - 1
        else: a, w, o, c = 1 - L[j] / e0, 1 - Hh[j] / e0, 1 - O[j] / e0, 1 - C[j] / e0
        if w <= stop: return min(stop, o), j
        best = max(best, a); stop = max(stop, best - k * S)
    return (c, j) if j - e + 1 >= maxh else (None, None)

def walk(seed, n=2600, vol=.0035, drift=0.0):
    r = np.random.default_rng(seed); C = 100 * np.exp(np.cumsum(r.normal(drift, vol, n))); O = np.r_[100, C[:-1]] * (1 + r.normal(0, .0005, n)); w = np.abs(r.normal(0, vol / 2, (2, n)))
    return T0 + np.arange(n) * H, O, np.maximum(O, C) * (1 + w[0]), np.minimum(O, C) * (1 - w[1]), C

class J_:
    def __init__(s, B, upto): s.B, s.t = B, np.array([upto]); s.upto = upto
    def _bars(s, c):
        T, *x = s.B[c]; m = T <= s.upto; return (T[m], *[v[m] for v in x])

@pytest.mark.parametrize("sd", [1, -1])
def test_exit_equals_the_study(sd):
    for seed in range(40):
        b = walk(seed, 1200, .006); e = 100 + seed; p = {"t": int(b[0][e]), "next": int(b[0][e]), "entry": float(b[1][e]), "best": float(b[1][e]), "sd": sd, "stop": float(b[1][e]) * (1 - sd * CT.STOP)}; out = None
        for h in range(e, 1200, 7):                                                        # the hourly runs see the bars in pieces
            out = CT.advance(p, b, int(b[0][h]))
            if out: break
        r, x = ref_sim(*b[1:], e, sd)
        if r is None: assert out is None
        else: assert out and abs(sd * (out[0] / p["entry"] - 1) - r) < 1e-12 and out[1] == b[0][x]

def study_signals(b, btc, fund_ok):
    import pandas as pd
    T, O, Hh, L, C = b; Cp = pd.Series(C).shift(1); dv = np.log(Cp).diff().rolling(168).std() * 24 ** .5; B = pd.Series(btc[4]).shift(1); up = B > B.rolling(1200, min_periods=960).mean()
    a = Cp > pd.Series(Hh).shift(2).rolling(168).max(); d = Cp < pd.Series(L).shift(2).rolling(168).min(); ed = lambda s: s & ~s.shift(1, fill_value=False)
    known = B.rolling(1200, min_periods=960).mean().notna()
    return np.where(ed(a) & up & known & (dv <= CT.CALM), 1, np.where(ed(d) & ~up & known & (dv <= CT.CALM) & fund_ok, -1, 0))

def test_signal_equals_the_study_and_sees_no_future():
    n = 0
    for seed in range(6):
        b, btc = walk(seed), walk(100 + seed, drift=.0002 * (-1) ** seed); s = study_signals(b, btc, True)
        for j in range(1210, 2600):
            t = int(b[0][j]); cut = tuple(x[:j] for x in b); up = CT.btc_up(tuple(x[:j] for x in btc), t)        # only bars before t are handed over
            assert CT.signal(cut, t, up, 1e-4)[0] == s[j]; n += s[j] != 0
            assert CT.signal(b, t, CT.btc_up(btc, t), 1e-4)[0] == s[j]                     # later bars change nothing
    assert n > 20

def test_short_needs_known_paying_funding_and_no_gap():
    for seed in range(20):
        b, btc = walk(seed), walk(101, drift=-.0004); js = np.flatnonzero(study_signals(b, btc, True) == -1)
        for j in js[:3]:
            t = int(b[0][j]); up = CT.btc_up(btc, t); assert CT.signal(b, t, up, None)[0] == 0 and CT.signal(b, t, up, 0.0)[0] == 0 and CT.signal(b, t, up, 1e-4)[0] == -1
            g = tuple(np.delete(x, j - 50) for x in b); assert CT.signal(g, t, up, 1e-4) == (0, None)
            return
    raise AssertionError("no short signal in the test data")

def test_step_forward_only_same_result_in_any_run_rhythm_and_isolated(monkeypatch):
    from rm import challengers as CH
    monkeypatch.setattr(CH, "_owner_decisions", lambda: ({}, {}))
    B = {"BTC": walk(7, drift=.0003), **{f"C{i}": walk(20 + i, drift=.0002) for i in range(8)}}; hrs = B["BTC"][0]; coins = list(B)
    def go(step):
        R = {"chal": {"blitz": {"acct": {"x": 1}}}, "real": {"pos": {}}}
        for h in [1300, *range(1301, 2599, step), 2599]: CT.step(R, J_(B, int(hrs[h])), "2026-12-22 00:00", log=lambda *_: None, coins=coins, F={})
        return R
    a, b = go(1), go(5); sa, sb = a["calmTrend"], b["calmTrend"]
    assert len(sa["closed"]) > 5 and [(x["coin"], x["t"], x["exitT"], x["ret"]) for x in sa["closed"]] and {(x["coin"], x["t"], x["ret"]) for x in sa["closed"]} == {(x["coin"], x["t"], x["ret"]) for x in sb["closed"]}
    assert min(x["t"] for x in sa["closed"] + sa["open"]) >= hrs[1300] and len(sa["open"]) <= CT.MAX_OPEN                    # forward only
    assert a["chal"] == {"blitz": {"acct": {"x": 1}}} and a["real"] == {"pos": {}} and set(a) == {"chal", "real", "calmTrend", "calmPending"}
    assert abs(sa["cash"] - 500 - sum(x["usd"] for x in sa["closed"])) < .5

def test_funding_is_the_settled_one_and_costs_have_the_right_sign():
    F = {"A": (np.array([T0, T0 + 8 * H]), np.array([1e-4, 3e-4]), np.array([1e-4, 3e-4]))}
    assert CT.settled(F, "A", T0) is None and CT.settled(F, "A", T0 + H) == 1e-4 and CT.settled(F, "A", T0 + 8 * H) == 1e-4 and CT.settled(F, "A", T0 + 9 * H) == 3e-4 and CT.settled(F, "A", T0 + 20 * H) is None
    assert abs(CT.paid(F, "A", T0, T0 + 8 * H) - 4e-4) < 1e-12 and CT.paid(F, "B", 0, 9e9) == 0

def test_exam_bar_card_and_decision(monkeypatch):
    from rm import challengers as CH, report as RP, truth as TR, decisions as D
    r_ = list(np.tile([.03, .03, -.02], 15)); good = CT.exam(r_, list(T0 + np.arange(45) * 5 * 86400)); assert good["pass"] and good["judgedAt"] == 40 and CT.exam(r_[:40] + [-.5] * 5, list(T0 + np.arange(45) * 5 * 86400))["pass"] and not CT.exam([.03] * 20, list(T0 + np.arange(20) * 7 * 86400))["pass"] and not CT.exam([], [])["pass"]
    assert not CT.exam([.03] * 50, [T0 + i * H for i in range(50)])["pass"]                                                  # one week is one event
    R = {"calmPending": {"long": {"since": "2026-12-22 00:00", "n": 45, "weeks": 32, "mean": 1.3, "p": .01}}}
    assert [x["key"] for x in RP.needs(R)] == ["calm:long"] == TR.expected({"referee": R})["needs"]; R["calmPending"]["long"]["approved"] = "2026-12-23 00:00"; assert not RP.needs(R) and D.READERS["calm"] == "calmPending"

def test_voter_map_finds_the_helper_and_the_wrong_way_voter():
    r = np.random.default_rng(1); X = []
    for h in range(200):
        for c in range(12):
            q = r.normal(); X.append({"coin": str(c), "side": "long", "t": T0 + h * 6 * H, "y": 0, "reg": "up-calm", "ret": .01 * q + r.normal(0, .01), "fams": {"good": .5 + .1 * q, "bad": .5 - .1 * q, "noise": r.random()}})
    V = VM.update({}, data=X, force=True, log=lambda *_: None)["cells"]; assert V["good|long|up-calm"]["v"] == "helps" and V["bad|long|up-calm"]["v"] == "hurts" and V["noise|long|up-calm"]["v"] == "" and "good|short|up-calm" not in V

def test_four_hour_coins_settle_twice_as_often_and_are_scaled(tmp_path, monkeypatch):
    import pandas as pd
    from rm import config as C
    monkeypatch.setattr(C, "STATE_DIR", str(tmp_path)); (tmp_path / "collect").mkdir(); d0 = 1_760_054_400 // 86400 * 86400; hs = d0 + np.arange(24) * H
    pd.DataFrame([dict(coin=c, t=h, fr=5e-5, prem=0., next=(float((h // (4 * H) + 1) * 4 * H) if c == "NEW4" else np.nan)) for c in ("TON", "BTC", "NEW4") for h in hs]).to_parquet(tmp_path / "collect" / "rec_funding.parquet"); F = CT.funding()
    assert [int((x - d0) // H) for x in F["TON"][0]] == [4, 8, 12, 16, 20, 24] == [int((x - d0) // H) for x in F["NEW4"][0]] and [int((x - d0) // H) for x in F["BTC"][0]] == [8, 16, 24]
    assert CT.settled(F, "TON", d0 + 13 * H) == 1e-4 == CT.settled(F, "NEW4", d0 + 13 * H) and CT.settled(F, "BTC", d0 + 13 * H) == 5e-5 and abs(CT.paid(F, "TON", d0, d0 + 24 * H) - 3e-4) < 1e-12

def test_decline_then_approve_and_card_leaves(monkeypatch):
    from rm import challengers as CH
    import time
    B = {"BTC": walk(7)}; hrs = B["BTC"][0]; dec = [({}, {})]; ex = [{"n": 40, "weeks": 20, "mean": 1., "p": .01, "pass": True, "won": 30, "judgedAt": 40}]
    monkeypatch.setattr(CH, "_owner_decisions", lambda: dec[0]); monkeypatch.setattr(CT, "exam", lambda r, t: dict(ex[0])); R = {}; at = lambda h: time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + h * H))
    go = lambda: CT.step(R, J_(B, int(hrs[2000])), at(0), log=lambda *_: None, coins=["BTC"], F={}) and R["calmPending"]
    assert set(go()) == {"long", "short"}; dec[0] = ({}, {"calm:long": at(1)}); assert set(go()) == {"short"} and set(go()) == {"short"}
    dec[0] = ({"calm:long": at(2)}, {"calm:long": at(1)}); assert go()["long"]["approved"] == at(2)            # Approve after a Decline counts
    dec[0] = ({}, {}); ex[0]["pass"] = False; R["calmPending"].pop("long"); assert not go()                        # an unapproved card leaves when the exam no longer passes
