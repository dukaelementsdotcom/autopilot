"""Real trading costs, measured (owner, Dec 8).
config.FEE is the cost every exam, account and break-even uses (0.25% per round trip). This module checks that assumption
against reality every hour. Each Binance demo entry records in demo.log how far its fill was from the paper price ("slipPct").
Those fills are copied into R["costFills"] (a growing record: demo.log is trimmed and cleared on resets), and the estimate
blends them with the 0.25% starting estimate (which counts as PRIOR_N fills), so a handful of fills cannot swing it and a
long record takes over. It never changes FEE by itself: if the measured cost runs clearly above the assumption, health shows
a warning and the owner decides. The measurement is ENTRY-only (exit slippage and funding are not measured yet)."""
import numpy as np
from . import config as C

PRIOR_N = 20            # the starting estimate weighs like 20 measured fills
WARN_RATIO = 1.3        # warn when the estimate is 30% above the assumption (with at least MIN_N fills)
MIN_N = 10
KEEP = 2000             # fills kept in R["costFills"]

def _num(v):
    try:
        v = float(v); return v if np.isfinite(v) else None
    except (TypeError, ValueError): return None

def _collect(R):
    """new demo fills (entries with "open" and a numeric "slipPct", from demo.log and the legacy demo.slipLog) -> R["costFills"]"""
    D = (R or {}).get("demo") or {}
    seen = {(f["at"], f["open"]) for f in R.get("costFills", [])}
    for x in list(D.get("slipLog") or []) + list(D.get("log") or []):
        if not isinstance(x, dict) or not x.get("open") or _num(x.get("slipPct")) is None: continue
        key = (str(x.get("at", "")), str(x["open"]))
        if key in seen: continue
        seen.add(key); R.setdefault("costFills", []).append({"at": key[0], "open": key[1], "slipPct": _num(x["slipPct"])})
    R["costFills"] = sorted(R.get("costFills", []), key=lambda f: f["at"])[-KEEP:]
    return R["costFills"]

def measure(R):
    """R['costs'] from the measured fills. 'default' (used by the full-data Arbiter's exam) never drops below config.FEE."""
    if R is None: R = {}
    fills = _collect(R)
    slip = [f["slipPct"] / 100 for f in fills]
    n = len(slip); fees = C.COST_FEES
    measured_rt = fees + float(np.median(slip)) if n else None            # entry-only: fees + median entry slippage
    est = C.FEE if not n else (PRIOR_N * C.FEE + n * measured_rt) / (PRIOR_N + n)
    per = {}
    for f in fills:
        c = f["open"][:-4] if f["open"].endswith("USDT") else f["open"]
        per.setdefault(c, []).append(f["slipPct"])
    out = {"assumed": C.FEE, "fees": fees, "measuredFills": n, "medianEntrySlipPct": round(float(np.median(slip)) * 100, 3) if n else None,
           "measuredRoundTripEntryOnly": round(measured_rt, 5) if n else None, "estimate": round(est, 5), "default": round(max(est, C.FEE), 5),
           "warn": bool(n >= MIN_N and est > WARN_RATIO * C.FEE),
           "coins": {c: {"fills": len(v), "slipPct": round(float(np.median(v)), 3)} for c, v in per.items()},
           "note": f"estimate = {PRIOR_N} x assumed {C.FEE:.2%} + {n} measured entry fills, blended; exit slippage and funding not measured yet; FEE is changed only by the owner"}
    R["costs"] = out
    return out
