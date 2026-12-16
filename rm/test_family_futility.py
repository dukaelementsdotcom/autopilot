"""Dec 16: a data family (witness-*, sig-*) has ONE exit rule, the layered add-on test. The old sequential futility test must never evict it
(it evicted witness-cvd and witness-xoi on stale rows, so the health check said 'should be racing but is not')."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from rm import challengers as CH

def _futile(why="gave up"): return {"until": time.time() + 30 * 86400, "at": "2026-12-16 09:11", "why": why}

def test_old_futility_mark_does_not_keep_a_family_out_but_still_binds_a_policy():
    R = {"champ": {"cfg": dict(CH.CHAMP)}, "chal": {}, "chalFutile": {"witness-cvd": _futile(), "witness-xoi": _futile(), "doubt": _futile()}}
    CH.sync(R, None, log=lambda *a: None)
    assert "witness-cvd" not in R["chalFutile"] and "witness-xoi" not in R["chalFutile"]
    assert "witness-cvd" not in R["chalRejected"] and "witness-xoi" not in R["chalRejected"]
    assert "doubt" in R["chalRejected"] and "doubt" in R["chalFutile"]

def test_evaluate_never_marks_a_family_futile():
    H = 3600; t0 = 1_800_000_000 - 40 * 24 * H; rng = np.random.default_rng(1); L = []
    for i in range(40 * 24):
        for coin in ("BTC", "ETH", "SOL"):
            y = int(rng.random() < 0.5); good = 0.9 if y else 0.1                      # champion is right, the family is clearly worse
            cp = {"champion": {"p": good, "y": y, "g": "B", "r": 0.0}, "witness-cvd": {"p": 1 - good, "y": y, "g": "B", "r": 0.0}, "without-leverage": {"p": 1 - good, "y": y, "g": "B", "r": 0.0}}
            L.append({"t": t0 + i * H, "coin": coin, "side": "long", "y": y, "ret": 0.0, "cp": cp})
    R = {"champ": {"cfg": dict(CH.CHAMP)}, "chal": {"witness-cvd": {"kind": "odds", "change": {}}, "without-leverage": {"kind": "odds", "change": {}}}, "ledger": L}
    import rm.archive as AR
    old = AR.read; AR.read = lambda *a, **k: []
    try: CH.evaluate(R, log=lambda *a: None)
    finally: AR.read = old
    assert "witness-cvd" not in (R.get("chalFutile") or {})
    assert "without-leverage" in (R.get("chalFutile") or {}), R.get("chalScores", {}).get("without-leverage")
