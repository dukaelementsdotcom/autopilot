"""BLITZ LAB v4 = the ARBITER's exit/stop contestants (owner, Dec 13: exits and stops belong to the Arbiter; Blitz is size only).
(Built Dec 12 as "the Blitz lane".) Every arm takes Blitz's own entries (the Arbiter's best graded call, published each
hour as R['blitzStream']), trades Blitz's FIXED size (30% margin at 20x, owner rule Dec 11: size is never tested) and changes ONE exit rule:
target, stop or hold. So the results say which exit works on identical entries.
  wide          +5% target, Blitz's stop, 48 h
  flash_scalp   the owner's original: +5% target, fixed 1.5% stop, 24 h
  vol_target    target = one normal daily move of the coin (was the 'vol-target' contestant), Blitz's stop and session limit
  search_best   the risk search's pick (rm/risklab.py: exits only, at the fixed size), once it beat Blitz's settings on unseen months
Entries at the close of the newest completed hour; exits replay the next real hourly highs/lows (same bar: stop first); a loss never exceeds the margin.
An arm that beats Blitz per trade over 20+ trades NOTIFIES the owner under "Needs you" (rm/risklab.graduation); it never switches itself in.
Older arms (v1, v3: other margins and leverages) are parked in mem['blitz']['parked'] with their records."""
import numpy as np, pandas as pd
from . import config as C

START = 500.0
HOUR = 3600
FIXED_MARGIN, FIXED_LEV = 0.30, 20   # owner rule (Dec 11): Blitz's size is FIXED - every arm trades exactly 30% margin at 20x; only exits differ
VERSION = 4
STOP_K = 1.25                        # rm/referee.py: stop = 1.25 x the coin's normal daily move -> daily move = stop / 1.25

# Dec 12 (two lanes): the Blitz lane tests ONLY entries, exits, take-profit and stops. Every arm takes Blitz's own entry (the Arbiter's best graded
# call), trades Blitz's fixed size, and changes ONE exit rule. An arm that beats Blitz notifies the owner (risklab.graduation); it never switches itself in.
ARMS = {
    "blitz_control": {"label": "Control: Blitz's own exits (+1.125% target, its stop, session limit), simulated the same way as the arms", "kind": "lane", "tgt": 0.01125, "stopx": 1.0, "hold": "session"},
    "wide":        {"label": "Blitz with a +5% target (Blitz's stop, 48 h limit)", "kind": "lane", "tgt": 0.05, "stopx": 1.0, "hold": 48},
    "flash_scalp": {"label": "Flash scalp: +5% target, fixed 1.5% stop, 24 h limit (owner's original)", "kind": "lane", "tgt": 0.05, "sl": 0.015, "hold": 24},
    "vol_target":  {"label": "Volatility target: target = one normal daily move of the coin (stop / 1.25: about 1.2%-3.2%), Blitz's stop and session limit", "kind": "lane", "tgt": "vol", "stopx": 1.0, "hold": "session"},
}
RETIRED_WHY = "owner rule, Dec 11-12: the Blitz lane never tests size; the v3 arms traded other margins or leverage (records kept)"

def _session_hold(t):
    from .shorts import _session_cap; return _session_cap(int(t))

def _mtm(pos, cl):
    return pos["margin"] * (1.0 + pos["lev"] * (pos["sd"] * (cl / pos["entry"] - 1.0) - C.FEE))

def _step_arm(key, cfg, state, candles, signals, t_now):
    if state is None:
        state = {"label": cfg["label"], "cash": START, "start": START, "equity": START, "peak": START, "maxDD": 0.0, "open": [], "closed": [], "lastT": t_now}
    # 1. replay the bars since each open trade was last looked at
    still = []
    for pos in state["open"]:
        df = candles.get(pos["coin"]); closed = False
        if df is None: still.append(pos); continue
        for _, bar in df[(df["t"] > pos["lastCheck"]) & (df["t"] <= t_now)].iterrows():
            sd, ent = pos["sd"], pos["entry"]; hi, lo, cl, bt = float(bar["H"]), float(bar["L"]), float(bar["Cl"]), int(bar["t"]); pos["lastCheck"] = bt
            sl_px = ent * (1.0 - sd * pos["sl"]); tp_px = ent * (1.0 + sd * pos["tgt"])
            hit_sl = (lo <= sl_px) if sd > 0 else (hi >= sl_px); hit_tp = (hi >= tp_px) if sd > 0 else (lo <= tp_px)
            timed = (bt - pos["t"]) >= pos["hold"] * HOUR
            if hit_sl or hit_tp or timed:
                raw, why = (-pos["sl"], "SL") if hit_sl else ((pos["tgt"], "TP") if hit_tp else (sd * (cl / ent - 1.0), "TIME"))
                net = max(-1.0, pos["lev"] * (raw - C.FEE)); pnl = pos["margin"] * net; state["cash"] += pos["margin"] + pnl
                state["closed"].append({"coin": pos["coin"], "side": "LONG" if sd > 0 else "SHORT", "t_in": pos["t"], "t_out": bt, "margin": round(pos["margin"], 2), "lev": pos["lev"], "ret_pct": round(net * 100, 2), "pnl": round(pnl, 2), "why": why})
                closed = True; break
        if not closed: still.append(pos)
    state["open"] = still
    # 2. new entry from the shared stream (one trade at a time) - never the same coin twice
    if not state["open"] and state["cash"] > 10.0:
        for sg in signals:
            df = candles.get(sg["coin"])
            if df is None or len(df) == 0: continue
            sl = float(cfg["sl"]) if cfg.get("sl") else float(np.clip(sg["stop"] * cfg.get("stopx", 1.0), 0.004, 0.04))
            tgt = float(np.clip(sg["stop"] / STOP_K, 0.004, 0.08)) if cfg["tgt"] == "vol" else float(cfg["tgt"])
            hold = _session_hold(t_now) if cfg["hold"] == "session" else int(cfg["hold"])
            lev = FIXED_LEV; margin = state["cash"] * FIXED_MARGIN           # FIXED (owner rule): never cfg-driven
            if margin < 5.0: continue
            state["cash"] -= margin
            state["open"].append({"coin": sg["coin"], "sd": sg["sd"], "t": t_now, "lastCheck": t_now, "entry": float(df["Cl"].iloc[-1]), "margin": margin, "prob": sg.get("prob"), "lev": lev, "tgt": round(tgt, 5), "sl": round(sl, 5), "hold": hold})
            break
    # 3. equity marked to the latest close (unrealised included), drawdown
    eq = state["cash"]
    for p in state["open"]:
        df = candles.get(p["coin"]); eq += _mtm(p, float(df["Cl"].iloc[-1])) if df is not None and len(df) else p["margin"]
    state["equity"] = round(eq, 2); state["peak"] = round(max(state.get("peak", START), eq), 2)
    state["maxDD"] = round(max(state.get("maxDD", 0.0), (1.0 - eq / state["peak"]) * 100.0 if state["peak"] > 0 else 0.0), 2)
    state["closed"] = state["closed"][-200:]; state["lastT"] = t_now; state["label"] = cfg["label"]
    return state

def step(mem, J, now_iso, log=print):
    P = J.P
    if P is None or len(P) == 0: return
    t_now = int(J.t.max()); blitz = mem.setdefault("blitz", {"arms": {}, "updatedAt": now_iso})
    if blitz.get("ver") != VERSION:                                        # park the v1 arms (record kept), start clean
        old = blitz.get("arms") or {}
        if old: blitz.setdefault("parked", {})[f"v{blitz.get('ver') or 1} arms (until {now_iso[:10]}): " + (RETIRED_WHY if blitz.get("ver") == 3 else "percentile-unit bug, Kelly on the wrong probability, fixed stops")] = {k: {"label": a.get("label"), "equity": a.get("equity"), "start": a.get("start"), "maxDD": a.get("maxDD"), "closed": (a.get("closed") or [])[-60:]} for k, a in old.items()}
        blitz["arms"] = {}; blitz["ver"] = VERSION; log(f"blitz lab: older arms parked, v{VERSION} starts clean")
    latest = P[P.t == t_now]
    if len(latest) == 0: return
    st = (mem.get("referee") or {}).get("blitzStream") or {}
    signals = []
    if st.get("t") == t_now:                                               # only a stream from THIS hour (never trade on a stale one)
        for c in (st.get("calls") or [])[:8]: signals.append({"arm": "grid", "coin": c["coin"], "sd": 1 if c["side"] == "long" else -1, "prob": c.get("pt"), "stop": c["stop"]})
    fade = []
    if "p_hlfund24" in latest.columns and "p_r4" in latest.columns:        # p_* columns are percentile ranks (0-1) against the coin's own past 90 days
        for _, row in latest.iterrows():
            fr, r4 = row.get("p_hlfund24"), row.get("p_r4")
            if np.isfinite(fr) and np.isfinite(r4):
                if fr >= 0.95 and r4 >= 0.95: fade.append({"arm": "fade", "coin": row["coin"], "sd": -1, "prob": None, "stop": 0.015})
                elif fr <= 0.05 and r4 <= 0.05: fade.append({"arm": "fade", "coin": row["coin"], "sd": 1, "prob": None, "stop": 0.015})
    need = {s["coin"] for s in signals + fade} | {p["coin"] for a in blitz["arms"].values() for p in a.get("open", [])}
    candles = {}
    for coin in need:
        try:
            T, O, Hh, Ll, Cc = J._bars(coin); m = T >= t_now - 72 * HOUR
            candles[coin] = pd.DataFrame({"t": T[m], "O": O[m], "H": Hh[m], "L": Ll[m], "Cl": Cc[m]})
        except Exception as e: log(f"blitz lab: no bars for {coin}: {e}")
    summary = []
    arms = dict(ARMS)
    try:                                                                   # owner, Dec 9: the risk search's pick races live once it beat Blitz's settings on unseen months
        from .risklab import arm_cfg
        sc = arm_cfg(mem.get("referee"))
        if sc:
            old = blitz["arms"].get("search_best")
            if old and old.get("sig") != sc["sig"]:                       # a new pick: the old one's record is kept, the new one starts fresh
                blitz.setdefault("parked", {})[f"search_best until {now_iso[:10]}"] = {k: old.get(k) for k in ("label", "equity", "start", "maxDD", "closed")}; blitz["arms"].pop("search_best")
            arms["search_best"] = sc
    except Exception as e: log(f"blitz lab: search arm skipped: {e}")
    for key in [k for k in blitz["arms"] if k not in arms]:            # retired arms keep their record in the parked list
        a = blitz["arms"].pop(key); a["parkedWhy"] = RETIRED_WHY; a["parkedAt"] = now_iso
        blitz.setdefault("parked", {})[f"{key} (retired Dec 9)"] = {k: a.get(k) for k in ("label", "equity", "start", "maxDD", "closed", "parkedWhy", "parkedAt")}
    for key, cfg in arms.items():
        sg = signals[:3] if key == "flash_scalp" else signals
        blitz["arms"][key] = _step_arm(key, cfg, blitz["arms"].get(key), candles, sg, t_now)
        if cfg.get("sig"): blitz["arms"][key]["sig"] = cfg["sig"]
    for key, a in blitz["arms"].items():
        n = len(a["closed"]); w = sum(1 for x in a["closed"] if x["pnl"] > 0); summary.append(f"{key} ${a['equity']:.0f} ({n}t/{w}w)")
    blitz["updatedAt"] = now_iso; blitz["stream"] = {"t": st.get("t"), "n": len(st.get("calls") or [])}
    log("blitz lab: " + " | ".join(summary))
