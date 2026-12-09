"""Dec 9: the side switch's record continues with the champion's own graded calls after the old scorecard stopped (per side, append-only)."""
from rm import referee as RF

def L(t, coin, side, g="B", y=1, **cp):
    return {"t": t, "coin": coin, "side": side, "y": y, "ret": .02 if y else -.02, "be": .6, "cp": {"champion": {"g": g, "p": .7, **cp}}}

def test_per_side_cutoff_and_filters():
    sh = [{"t": 1000, "coin": "BTC", "side": "short", "y": 1}, {"t": 50000, "coin": "BTC", "side": "long", "y": 1}]
    R = {"ledger": [L(900, "ETH", "short"), L(20000, "ETH", "short"), L(20100, "ETH", "short"), L(30000, "SOL", "short", g="S"),
                    L(31000, "ADA", "short", T=0.03), L(40000, "XRP", "long"), L(99000, "XRP", "long")]}
    out = RF._ledger_calls(R, sh)
    assert [(x["coin"], x["side"], x["t"]) for x in out] == [("ETH", "short", 20000), ("XRP", "long", 99000)]
    assert R["sideRecordFrom"] == {"long": 50000, "short": 1000}

def test_cutoff_is_fixed_once():
    R = {"ledger": [L(20000, "ETH", "short")]}; RF._ledger_calls(R, [{"t": 1000, "coin": "BTC", "side": "short"}])
    out = RF._ledger_calls(R, [{"t": 1000, "coin": "BTC", "side": "short"}, {"t": 30000, "coin": "BTC", "side": "short"}])   # a late shadow call does not move it
    assert R["sideRecordFrom"]["short"] == 1000 and len(out) == 1
