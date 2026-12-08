"""Real trading costs, measured (owner, Dec 8).
config.FEE is the cost every exam, account and break-even uses (0.25% per round trip). This module checks that assumption
against reality every hour: each Binance demo entry records how far its fill was from the paper price (demo.slipLog). The
estimate blends those fills with the 0.25% starting estimate (the starting estimate counts as PRIOR_N fills), so a handful of
fills cannot swing it, and a long record takes over. It never changes FEE by itself: if the measured cost runs clearly above
the assumption, health shows a warning and the owner decides."""
import numpy as np
from . import config as C

PRIOR_N = 20            # the starting estimate weighs like 20 measured fills
WARN_RATIO = 1.3        # warn when the estimate is 30% above the assumption (with at least MIN_N fills)
MIN_N = 10

def measure(R):
    """R['costs'] from the demo fills; returns the dict (also used by fulldata as R['costs']['default'])"""
    log = ((R or {}).get("demo") or {}).get("slipLog") or []
    slip = [float(x["slipPct"]) / 100 for x in log if isinstance(x, dict) and x.get("slipPct") is not None and np.isfinite(float(x["slipPct"]))]
    n = len(slip); fees = C.COST_FEES
    measured_rt = fees + float(np.median(slip)) if n else None            # entry slippage as measured; exit assumed filled at the stop/target price
    prior = C.FEE
    est = prior if not n else (PRIOR_N * prior + n * measured_rt) / (PRIOR_N + n)
    per = {}
    for x in log:
        if isinstance(x, dict) and x.get("slipPct") is not None:
            c = str(x.get("open", ""))[:-4] if str(x.get("open", "")).endswith("USDT") else str(x.get("open", ""))
            per.setdefault(c, []).append(float(x["slipPct"]))
    out = {"assumed": C.FEE, "fees": fees, "measuredFills": n, "medianEntrySlipPct": round(float(np.median(slip)) * 100, 3) if n else None,
           "measuredRoundTrip": round(measured_rt, 5) if n else None, "estimate": round(est, 5), "default": round(est, 5),
           "warn": bool(n >= MIN_N and est > WARN_RATIO * C.FEE),
           "coins": {c: {"fills": len(v), "slipPct": round(float(np.median(v)), 3)} for c, v in per.items()},
           "note": f"estimate = {PRIOR_N} x assumed {C.FEE:.2%} + {n} measured fills, blended; FEE is changed only by the owner"}
    if R is not None: R["costs"] = out
    return out
