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
    R = {"demo": {}}; out = costs.measure(R)
    assert out["measuredFills"] == 0 and out["estimate"] == C.FEE and not out["warn"] and R["costs"]["default"] == C.FEE

def test_few_fills_cannot_swing_it():
    R = {"demo": {"slipLog": [{"at": f"d{i}", "open": "XUSDT", "slipPct": 0.35} for i in range(3)]}}
    out = costs.measure(R)
    assert C.FEE < out["estimate"] < 0.003 and not out["warn"]              # 3 bad fills move it only a little, no warning yet

def test_long_bad_record_warns():
    R = {"demo": {"log": [{"at": f"d{i}", "open": "XUSDT", "slipPct": 0.5} for i in range(60)]}}
    out = costs.measure(R)
    assert out["warn"] and out["estimate"] > 1.3 * C.FEE and C.FEE == 0.0025   # warns, never changes FEE itself

def test_good_fills_lower_estimate():
    R = {"demo": {"log": [{"at": f"d{i}", "open": "XUSDT", "slipPct": 0.02} for i in range(60)]}}
    out = costs.measure(R); assert out["estimate"] < C.FEE and out["default"] == C.FEE and not out["warn"]

def test_reads_demo_log_and_keeps_history():
    R = {"demo": {"log": [{"at": "2026-12-01 01:00", "open": "BTCUSDT", "slipPct": 0.1}, {"at": "x", "close": "BTCUSDT"}, {"at": "2026-12-02 01:00", "open": "ETHUSDT", "slipPct": "bad"}]}}
    out = costs.measure(R); assert out["measuredFills"] == 1
    R["demo"]["log"] = [{"at": "2026-12-03 01:00", "open": "SOLUSDT", "slipPct": 0.2}]          # log trimmed: history kept, no duplicates
    out = costs.measure(R); assert out["measuredFills"] == 2 and len(R["costFills"]) == 2
    out = costs.measure(R); assert out["measuredFills"] == 2

def test_default_never_below_fee():
    R = {"demo": {"log": [{"at": f"d{i}", "open": "XUSDT", "slipPct": 0.0} for i in range(100)]}}
    out = costs.measure(R); assert out["estimate"] < C.FEE and out["default"] == C.FEE

def test_break_even_offset_unchanged():
    assert C.BE_PCT == 0.002

def test_stress_is_extra_fees_only():
    import numpy as np, inspect
    from rm import judge
    assert "r - C.COST_FEES" in inspect.getsource(judge)
