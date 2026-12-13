"""Owner, Dec 13: the voters board - groups, weights, per-call pushes, trade influence and EXAMINE flags."""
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
