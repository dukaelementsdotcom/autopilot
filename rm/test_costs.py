"""owner, Dec 8: the cost assumption and its measurement"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rm import config as C, costs, referee as RF

def test_fee_is_realistic():
    assert C.FEE == 0.0025 and C.COST_FEES == 0.001

def test_breakeven_uses_fee():
    stop = 0.04
    assert abs(RF.breakeven(stop) - (stop + 0.0025) / (RF.TARGET + stop)) < 1e-12
    assert RF.breakeven(stop) > (stop + 0.001) / (RF.TARGET + stop)        # stricter than before

def test_no_fills_estimate_is_assumption():
    R = {}; out = costs.measure(R)
    assert out["measuredFills"] == 0 and out["estimate"] == C.FEE and not out["warn"] and R["costs"]["default"] == C.FEE

def test_few_fills_cannot_swing_it():
    R = {"demo": {"slipLog": [{"open": "XUSDT", "slipPct": 0.35}] * 3}}
    out = costs.measure(R)
    assert C.FEE < out["estimate"] < 0.003 and not out["warn"]              # 3 bad fills move it only a little, no warning yet

def test_long_bad_record_warns():
    R = {"demo": {"slipLog": [{"open": "XUSDT", "slipPct": 0.5}] * 60}}
    out = costs.measure(R)
    assert out["warn"] and out["estimate"] > 1.3 * C.FEE and C.FEE == 0.0025   # warns, never changes FEE itself

def test_good_fills_lower_estimate():
    R = {"demo": {"slipLog": [{"open": "XUSDT", "slipPct": 0.02}] * 60}}
    out = costs.measure(R); assert out["estimate"] < C.FEE and not out["warn"]
