"""Owner, Dec 13: the voters board - groups, weights, per-call pushes, trade influence and EXAMINE flags."""
import json
from rm import voters as VT

M = {"trainedAt": "2026-12-10 00:24", "short": {"base": 0.6, "weights": {"trend": 0.5, "volatility": 0.8, "flow": 0.1}}, "long": {"base": 0.6, "weights": {"trend": 0.2, "volatility": 0.8, "flow": 0.1}}}

def test_push_sign_and_top():
    p = VT.pushes({"trend": 0.7, "volatility": 0.55, "flow": 0.6}, "short", M)
    assert p["trend"] > 0 > p["volatility"] and abs(p["flow"]) < 1e-9 and VT.top(p) == "trend"

def test_examine_flag_and_groups():
    import time
    now = time.time()
    tr = [{"side": "SHORT", "t": now - 3600 * k, "usd": -1.0 if k % 5 else 1.0, "fams": {"trend": 0.7, "volatility": 0.6, "flow": 0.6}, "cfg": {"spec": "blitz"}} for k in range(20)]
    tr += [{"side": "SHORT", "t": now - 3600 * k, "usd": 1.0, "fams": {"trend": 0.6, "volatility": 0.7, "flow": 0.6}, "cfg": {"v2": True, "odds": "recal"}} for k in range(20)]
    tr += [{"side": "SHORT", "t": now - 3600 * k, "usd": -1.0, "fams": {"trend": 0.6, "volatility": 0.7, "flow": 0.6}, "cfg": {"climate": True, "v2": True}} for k in range(20)]   # a contestant: not counted
    tr += tr[:5]                                                                   # duplicates: counted once
    R = {"model": M, "look": {"rows": [{"coin": "ETH", "side": "SHORT", "prob": 0.7, "need": 0.65, "fams": {"trend": 0.7, "volatility": 0.6, "flow": 0.6}}]}, "chal": {}}
    V = VT.build(R, trades=tr)
    assert "trend" in V["trades"]["examine"] and "volatility" not in V["trades"]["examine"] and V["trades"]["n"] == 40
    assert abs(sum(v["share"] for v in V["influence"].values()) - 1) < 0.01
    d = VT.pushes({"trend": 0.7}, "short", M, {"short": {"trend": {"d": 0.5}}})["trend"]; assert abs(d - VT.pushes({"trend": 0.7}, "short", M)["trend"] / 2) < 1e-3
    g = {x["name"]: x for x in V["groups"]}; assert g["volatility"]["sides"]["short"]["share"] > g["flow"]["sides"]["short"]["share"]
    assert V["calls"][0]["top"] == "trend" and V["weightHist"][-1]["at"] == "2026-12-10 00:24"
    VT.build(R, trades=tr); assert len(V["weightHist"]) == 1                       # one history entry per retrain


# ---- Dec 13: the full voters board (sub-voters, invented formulas, themes, dissent, voter: decisions) -------------------------------------------
import time, calendar
from rm import referee as RF, decisions as DC, challengers as CH

BLOCKS = [{"id": "u_flowish_aaaa", "name": "flowish", "expr": "z(tb/v,168)-z(glob,168)", "why": "w1"}, {"id": "u_posish_bbbb", "name": "posish", "expr": "z(glob,720)-z(topAcc,720)", "why": "w2"},
          {"id": "u_zero_cccc", "name": "zero", "expr": "pct(c,24)/std(c,24)", "why": "w3"}]

def test_plain_names_cover_every_column():
    cols = {c for v in RF.FAMILIES.values() for c in v} | set(RF.KNN_FEATS)
    for c in cols:
        base = c[2:] if c.startswith("p_") else c
        assert base in VT.BASE_NAME, f"no plain name for {c}"
        n = VT.plain_name(c); assert n != c and "_" not in n, (c, n)
    assert VT.plain_name("p_r24") == "price change over the last 24 hours (rank among its own last 90 days)"
    assert "flowish" in VT.plain_name("p_u_flowish_aaaa", BLOCKS) and "invented" in VT.plain_name("p_u_gone_zzzz", BLOCKS)

def test_live_words():
    assert VT.live_text("p_r24", 0.82) == "very high (82 of 100)" and VT.live_text("p_r24", 0.5).startswith("middle") and VT.live_text("hour", 14) == "14:00 UTC" and VT.live_text("p_r24", None) is None

def test_formula_in_plain_english_and_natural_group():
    e = VT.english("z(tb/v,168)-z(glob,168)")
    assert "7 days" in e and "taker buying volume divided by trading volume" in e and "minus" in e and "(" in e
    assert VT.natural_group("z(tb/v,168)-z(glob,168)")[0] == "flow" and VT.natural_group("z(glob,720)-z(topAcc,720)")[0] == "positioning"
    assert VT.natural_group("pct(c,24)/std(c,24)/std(c,168)")[0] == "volatility"             # a swing measure of price is volatility, not trend
    assert VT.english("pct(oi,24)") == "the % change in open interest over 1 day"

def _model(inv_short, inv_long, imp=None):
    m = {"short": {"base": 0.6, "weights": {"trend": 0.5, "invented": inv_short}}, "long": {"base": 0.6, "weights": {"trend": 0.5, "invented": inv_long}}}
    if imp:
        for s in m: m[s]["importance"] = {"invented": imp}
    return m

def test_invented_proposals_rehome_or_remove():
    assert VT.proposal(0.3, 0.20, "flow")[:2] == ("rehome", "flow") and VT.proposal(0.3, 0.049, "flow")[0] == "remove" and VT.proposal(0.3, 0.05, "flow")[0] == "rehome"
    assert VT.proposal(0.01, 0.9, "flow")[0] == "remove"                         # the whole invented group is about zero: every formula goes
    assert VT.proposal(0.3, None, "flow")[0] == "none"                           # importance not saved yet: no proposal, no card
    imp = {"p_u_flowish_aaaa": 0.06, "p_u_posish_bbbb": 0.03, "p_u_zero_cccc": 0.001}
    V = VT.invented_view({"model": _model(0.4, -0.2, imp)}, {"blocks": BLOCKS})
    d = {x["id"]: x for x in V}
    assert d["u_flowish_aaaa"]["action"] == "rehome" and d["u_flowish_aaaa"]["to"] == "flow" and d["u_posish_bbbb"]["action"] == "rehome" and d["u_posish_bbbb"]["to"] == "positioning"
    assert d["u_zero_cccc"]["action"] == "remove" and d["u_flowish_aaaa"]["english"] and abs(sum(x["share"] for x in V) - 1) < 0.01
    V0 = VT.invented_view({"model": _model(0.4, -0.2)}, {"blocks": BLOCKS}); assert {x["action"] for x in V0} == {"none"} and VT.open_cards({"voters": {"invented": V0}}) == []
    Vz = VT.invented_view({"model": _model(0.006, -0.01, imp)}, {"blocks": BLOCKS}); assert {x["action"] for x in Vz} == {"remove"}
    assert VT.card_key(d["u_flowish_aaaa"]) == "voter:rehome:u_flowish_aaaa:flow" and VT.card_key(d["u_zero_cccc"]) == "voter:remove:u_zero_cccc"

def test_sub_importance_share():
    R = {"model": {"short": {"importance": {"trend": {"a": 0.03, "b": 0.01, "c": 0.0}}}}}
    assert VT.sub_importance(R, "trend", "short") == {"a": 0.75, "b": 0.25, "c": 0.0} and VT.sub_importance(R, "trend", "long") is None and VT.sub_importance({}, "trend", "short") is None

def _led(n, y, vol, t, reg="down-wild", side="short"):
    return [{"t": t - 3600 * k, "coin": f"C{k}", "side": side, "y": y(k), "reg": reg, "fams": {"trend": 0.8, "volatility": vol, "flow": 0.6}} for k in range(n)]

def test_dissent_counting_and_the_30_case_rule():
    M = {"short": {"base": 0.6, "weights": {"trend": 1.0, "volatility": 1.0, "flow": 0.0}}, "long": {"base": 0.6, "weights": {"trend": 1.0, "volatility": 1.0, "flow": 0.0}}}
    now = time.time(); day = lambda k: now - 86400 * (k % 8)
    def mk(n, vol, y):
        return [{"t": day(k) - k * 60, "coin": f"C{k}", "side": "short", "y": y(k), "reg": "down-wild", "fams": {"trend": 0.8, "volatility": vol, "flow": 0.6}} for k in range(n)]
    R = {"model": M}
    # 29 dissents: not shown; the leader is trend, volatility pushes against (0.2 < base) and was right (call lost) every time
    L = mk(29, 0.2, lambda k: 0) + mk(60, 0.62, lambda k: 1)
    for i, x in enumerate(L): x["coin"] = f"K{i}"
    D = VT.dissent(R, L); c = D["groups"]["volatility"]["short"]["all"]
    assert c == {"n": 29}, c
    assert "flow" not in D["groups"] and "trend" not in D["groups"]                    # flow pushes 0, trend leads: neither dissents
    L = mk(35, 0.2, lambda k: 0) + mk(60, 0.62, lambda k: 1)
    for i, x in enumerate(L): x["coin"] = f"K{i}"
    c = VT.dissent(R, L)["groups"]["volatility"]["short"]["all"]
    assert c["n"] == 35 and c["right"] == 35 and c["rightRate"] == 1.0 and c["base"] == 0.0 and c["z"] <= -1.96 and c["flag"] and c["days"] >= 5
    assert VT.dissent(R, L)["groups"]["volatility"]["short"]["states"]["down-wild"]["flag"]
    # no better than chance: not flagged; a push only slightly against (> -0.02) is not a dissent; un-graded and old calls are skipped
    L2 = mk(40, 0.2, lambda k: k % 2) + mk(40, 0.62, lambda k: k % 2)
    for i, x in enumerate(L2): x["coin"] = f"K{i}"
    assert not VT.dissent(R, L2)["groups"]["volatility"]["short"]["all"].get("flag")
    L3 = mk(50, 0.598, lambda k: 0) + mk(5, 0.2, lambda k: None) + [dict(x, t=now - 200 * 86400, coin="old" + x["coin"]) for x in mk(50, 0.2, lambda k: 0)]
    for i, x in enumerate(L3): x["coin"] = f"K{i}"
    assert VT.dissent(R, L3)["groups"] == {} and VT.dissent(R, L3)["n"] == 50
    assert VT.dissent(R, L + L)["groups"]["volatility"]["short"]["all"]["n"] == 35         # duplicates (ledger + archive) count once

AT = "2026-12-13 12:00"
def _decide(monkeypatch, ok, no=None):
    monkeypatch.setattr(CH, "_owner_decisions", lambda: (ok, no or {}))
    monkeypatch.setattr(VT, "_age_days_", lambda at: 1.0)                                    # the fixed test dates must not expire

def test_voter_approval_gets_receipt_waits_for_monday_and_does_not_trip_the_watchdog(monkeypatch):
    prop = {"id": "u_zero_cccc", "action": "remove", "to": None, "name": "zero", "share": 0.0}; prop2 = {"id": "u_flowish_aaaa", "action": "rehome", "to": "flow", "name": "f", "share": 0.2}
    R = {"voters": {"invented": [prop, prop2]}}
    assert [VT.card_key(p) for p in VT.open_cards(R)] == ["voter:remove:u_zero_cccc", "voter:rehome:u_flowish_aaaa:flow"]
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": AT, "voter:rehome:u_flowish_aaaa:flow": AT})
    VT.apply_approvals(R); VT.apply_approvals(R)                                             # twice: used once
    assert R["voterChanges"]["u_zero_cccc"] == {"action": "remove", "group": None, "approvedAt": AT, "state": "approved, waiting for its reviewed change"}
    assert R["voterChanges"]["u_flowish_aaaa"]["group"] == "flow" and len(R["approvalLog"]) == 2
    assert all(x["outcome"].startswith("approved, waiting for its reviewed change") for x in R["approvalLog"])
    R["voters"]["invented"] = [dict(p, decided=R["voterChanges"][p["id"]]) for p in (prop, prop2)]; assert VT.open_cards(R) == []     # decided: no second card
    now = calendar.timegm(time.strptime("2026-12-13 20:00", "%Y-%m-%d %H:%M"))
    ents = [{"kind": "approve", "name": k, "at": AT, "issue": 1} for k in ("voter:remove:u_zero_cccc", "voter:rehome:u_flowish_aaaa:flow")]
    d = DC.update(R, now=now, log=lambda *_: None, fetch=lambda p: [] if p.startswith("issues") else {"workflow_runs": []}, ents=ents)
    assert [x["state"] for x in d["list"]] == ["waiting", "waiting"] and not d["problems"]
    R["approvalLog"] = []                                                                      # receipt rotated out of the last 40: still waiting, not a missing receipt
    d = DC.update(R, now=now + 86400, log=lambda *_: None, fetch=lambda p: [] if p.startswith("issues") else {"workflow_runs": []}, ents=ents)
    assert [x["state"] for x in d["list"]] == ["waiting", "waiting"] and not d["problems"]
    assert DC._classify("approved, waiting for its reviewed change: remove x") == "waiting"

def test_voter_decline_and_withdrawn(monkeypatch):
    R = {"voters": {"invented": [{"id": "u_zero_cccc", "action": "remove", "to": None, "name": "z", "share": 0}]}}
    _decide(monkeypatch, {}, {"voter:remove:u_zero_cccc": AT}); VT.apply_approvals(R)
    import time as _t; R["voters"]["declined"]["voter:remove:u_zero_cccc"] = _t.strftime("%Y-%m-%d %H:%M", _t.gmtime())   # a fresh decline
    assert VT.open_cards(R) == []                                                              # a recent decline hides the card (14 days)
    R["voters"]["declined"]["voter:remove:u_zero_cccc"] = AT
    assert R["voters"]["declined"]["voter:remove:u_zero_cccc"] == AT
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": AT}, {"voter:remove:u_zero_cccc": AT}); VT.apply_approvals(R)
    assert not R.get("voterChanges") and R["approvalLog"][-1]["outcome"].startswith("withdrawn")

def test_decline_after_used_approve_withdraws_the_change(monkeypatch):
    R = {"voters": {"invented": [{"id": "u_zero_cccc", "action": "remove", "to": None, "name": "z", "share": 0}]}}
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": AT}); VT.apply_approvals(R)
    assert R["voterChanges"]["u_zero_cccc"]["state"] == "approved, waiting for its reviewed change"
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": AT}, {"voter:remove:u_zero_cccc": "2026-12-13 15:00"}); VT.apply_approvals(R)
    assert R["voterChanges"]["u_zero_cccc"]["state"] == "withdrawn by your Decline"
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": "2026-12-13 16:00"}, {"voter:remove:u_zero_cccc": "2026-12-13 15:00"}); VT.apply_approvals(R)   # approving again afterwards wins
    assert R["voterChanges"]["u_zero_cccc"]["state"] == "approved, waiting for its reviewed change"

def test_approval_rules_not_proposed_old_newest_and_long_keys(monkeypatch):
    p = {"id": "u_zero_cccc", "action": "remove", "to": None, "name": "z", "share": 0}
    R = {"voters": {"invented": []}}                                                           # (b) no longer proposed: receipt, not recorded
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": AT}); VT.apply_approvals(R)
    assert not R["voterChanges"] and "no longer proposed" in R["approvalLog"][-1]["outcome"]
    R = {"voters": {"invented": [p]}}; _decide(monkeypatch, {"voter:remove:u_zero_cccc": AT}); monkeypatch.setattr(VT, "_age_days_", lambda at: 15.0)   # (c) older than 14 days
    VT.apply_approvals(R); assert not R["voterChanges"] and R["approvalLog"][-1]["outcome"].startswith("expired")
    q = {"id": "u_zero_cccc", "action": "rehome", "to": "flow", "name": "z", "share": 0.2}; R = {"voters": {"invented": [q]}}   # (d) same formula: the newest decision wins
    _decide(monkeypatch, {"voter:remove:u_zero_cccc": "2026-12-13 10:00", "voter:rehome:u_zero_cccc:flow": "2026-12-13 11:00"}); VT.apply_approvals(R)
    assert R["voterChanges"]["u_zero_cccc"]["action"] == "rehome" and R["approvalLog"][0]["outcome"].startswith("replaced")
    big = {"id": "u_" + "x" * 70, "action": "rehome", "to": "flow", "name": "z", "share": 0.2}; k = VT.card_key(big)   # (e) long key: shortened, unique, mapped back
    assert len(k) <= 60 and k != VT.card_key(dict(big, id="u_" + "x" * 71)) and k.endswith(":flow") and VT.open_cards({"voters": {"invented": [big]}}) == [big]
    R = {"voters": {"invented": [big]}}; _decide(monkeypatch, {k: AT}); VT.apply_approvals(R)
    assert R["voterChanges"][k.split(":")[2]]["id"] == big["id"] and R["approvalLog"][-1]["outcome"].startswith("approved, waiting")

def test_themes_cover_every_outside_family():
    T = VT.theme_of
    assert T("witness-book") == T("witness-liq") == T("witness-recorder") == "Order book & liquidations" and T("witness-onchain") == T("witness-flows") == "On-chain & stablecoins"
    assert T("witness-mood") == T("witness-sectors") == "Outside markets & macro" and T("witness-news") == "News" and T("witness-events") == "Events" and T("witness-whales") == "Whales & big traders"
    assert T("sig-orb") == "Price-pattern signals" and T("witness-evo4f9d8652") == "Evolved formulas" and T("witness-auto-defidaily") == "On-chain & stablecoins"
    assert T("witness-brandnew").startswith("Other: ") and T("witness-auto-weird").startswith("Other: ")
    th = VT.themes_view([{"name": "sig-orb", "verdict": "racing", "status": "racing"}, {"name": "witness-book", "verdict": "passed", "status": "racing"}, {"name": "witness-x", "status": "recording"}])
    assert [t["theme"] for t in th] == ["Order book & liquidations", "Price-pattern signals", "Other: x"] and th[0]["items"][0]["verdictPlain"].startswith("passed")

def test_build_whole_board_and_trade_against_list():
    now = time.time(); M2 = {"trainedAt": "2026-12-10 00:24", "short": {"base": 0.6, "weights": {"trend": 0.5, "volatility": 0.8, "flow": 0.1}}, "long": {"base": 0.6, "weights": {"trend": 0.2, "volatility": 0.8, "flow": 0.1}}}
    tr = [{"side": "SHORT", "t": now - 3600 * k, "usd": 1.0, "pct": 2.0, "coin": f"C{k}", "fams": {"trend": 0.8, "volatility": 0.3, "flow": 0.6}, "cfg": {"spec": "blitz"}} for k in range(6)]
    R = {"model": M2, "look": {"rows": [{"coin": "ETH", "side": "SHORT", "prob": 0.7, "fams": {"trend": 0.7, "volatility": 0.6, "flow": 0.6}}]}, "chal": {},
         "ledger": [{"t": now - 3600 * k, "coin": f"C{k}", "side": "short", "y": 0, "reg": "down-calm", "fams": {"trend": 0.8, "volatility": 0.3, "flow": 0.6}} for k in range(40)]}
    V = VT.build(R, {"blocks": BLOCKS}, trades=tr)
    assert V["trades"]["recent"][0]["top"] == "trend" and V["trades"]["recent"][0]["against"] == ["volatility"] and V["trades"]["recent"][0]["pct"] == 2.0
    g = {x["name"]: x for x in V["groups"]}; assert len(V["groups"]) == 9 and g["trend"]["subs"][0]["name"].startswith("price change") and g["trend"]["impNote"]
    assert len(g["invented"]["subs"]) == 3 and V["dissent"]["groups"]["volatility"]["short"]["all"]["n"] == 40 and "short" in V["influenceBySide"]
    assert len(json.dumps(V)) < 120000 and all(k not in V for k in ("subsError", "inventedError", "dissentError", "themesError"))

def test_live_values_and_history_are_capped():
    import numpy as np, pandas as pd
    class J_: pass
    j = J_(); j.coin = np.array(["ETH", "ETH", "BTC"]); j.t = np.array([1, 2, 2]); j.P = pd.DataFrame({"p_r24": [0.1, 0.82, 0.3], "hour": [1, 2, 2]})
    assert VT._live_row(j, "ETH", ["p_r24", "hour", "p_missing"]) == {"p_r24": 0.82, "hour": 2.0}
    M2 = {"trainedAt": "x", "short": {"base": 0.6, "weights": {"trend": 0.5}}, "long": {"base": 0.6, "weights": {"trend": 0.5}}}
    R = {"model": M2, "look": {"rows": [{"coin": "ETH", "side": "SHORT", "prob": 0.7, "fams": {"trend": 0.7}}]}, "chal": {}, "ledger": []}
    for h in range(60):
        VT._subs(R, R.setdefault("voters", {}), [{"name": "trend", "members": ["p_r24"]}], [], [{"coin": "ETH"}], j, f"2026-12-{13 + h // 24:02d} {h % 24:02d}:00")
    V = R["voters"]; assert len(V["subHist"]["p_r24"]) == 48 and V["liveCoin"] == "ETH"
    s = V.get("subHist"); VT._subs(R, V, [{"name": "trend", "members": ["p_r24"]}], [], [{"coin": "ETH"}], j, "2026-12-15 11:30"); assert V["subHist"] == s     # one value per hourly run

def test_training_saves_sub_importance():
    import numpy as np, pandas as pd
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    from sklearn.neighbors import NearestNeighbors
    rng = np.random.default_rng(0); n = 4000; P = pd.DataFrame({"a": rng.random(n), "b": rng.random(n), "k": rng.random(n)}); y = (P.a > 0.5).astype(int).values
    rows = np.arange(n); m = HGB(max_iter=30, early_stopping=False, random_state=0).fit(P[["a", "b"]].values, y)
    nn = NearestNeighbors(n_neighbors=20).fit(P[["k"]].values)
    out = RF._sub_importance(P, {"g": m}, {"g": ["a", "b"]}, ["k"], nn, y.astype(np.int8), rows, y, n=1500)
    assert out["g"]["a"] > 10 * out["g"]["b"] and set(out["similar"]) == {"k"} and all(v >= 0 for d in out.values() for v in d.values())

def test_sub_importance_is_bounded_and_never_changes_the_models():
    import numpy as np, pandas as pd, pickle, time
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    from sklearn.neighbors import NearestNeighbors
    rng = np.random.default_rng(0); n = 3000; P = pd.DataFrame({"a": rng.random(n), "b": rng.random(n), "k": rng.random(n)}); y = (P.a > 0.5).astype(int).values
    rows = np.arange(n); m = HGB(max_iter=20, early_stopping=False, random_state=0).fit(P[["a", "b"]].values, y)
    nn = NearestNeighbors(n_neighbors=10).fit(P[["k"]].values); Dy = y.astype(np.int8)
    before = (pickle.dumps(m), nn.n_samples_fit_, nn._fit_X.copy(), m.predict_proba(P[["a", "b"]].values).copy())
    out = RF._sub_importance(P, {"g": m}, {"g": ["a", "b"]}, ["k"], nn, Dy, rows, y, n=100, ref_max=500)       # reference rows sampled down to 500
    assert set(out["similar"]) == {"k"} and nn.n_samples_fit_ == before[1] == n and (nn._fit_X == before[2]).all()
    assert pickle.dumps(m) == before[0] and (m.predict_proba(P[["a", "b"]].values) == before[3]).all()
    late = RF._sub_importance(P, {"g": m}, {"g": ["a", "b"]}, ["k"], nn, Dy, rows, y, deadline=time.time() - 1)  # out of time: keeps what it has (nothing here), no error
    assert late == {"g": {}}
    import inspect; assert inspect.signature(RF.train).parameters["importance"].default is False


def test_importance_clock_starts_when_importance_starts():
    """Dec 17: the 90 s clock started at the top of train() (which takes 400+ s), so every group's importance came back empty. It must start at the call."""
    import inspect
    src = inspect.getsource(RF.train)
    assert "imp_stop" not in src and "deadline=time.time()" in src
