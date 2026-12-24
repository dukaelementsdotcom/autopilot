"""BLITZ LAB v4 = the ARBITER's exit/stop contestants (owner, Dec 13: exits and stops belong to the Arbiter; Blitz is size only).
(Built Dec 12 as "the Blitz lane".) Every arm takes Blitz's own entries (the Arbiter's best graded call, published each
hour as R['blitzStream']), trades Blitz's FIXED size (30% margin at 20x, owner rule Dec 11: size is never tested) and changes ONE exit rule:
target, stop or hold. So the results say which exit works on identical entries.
  wide          +5% target, Blitz's stop, 48 h
  two48         +2% target, Blitz's stop, 48 h (owner, Dec 24)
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
    "two48":       {"label": "Blitz with a +2% target (Blitz's stop, 48 h limit)", "kind": "lane", "tgt": 0.02, "stopx": 1.0, "hold": 48},   # owner yes, Dec 24: same calls earned more with this exit in studies/arbiter_wide_2026-12-24 (seen after the exam, so only this forward race counts)
    "flash_scalp": {"label": "Flash scalp: +5% target, fixed 1.5% stop, 24 h limit (owner's original)", "kind": "lane", "tgt": 0.05, "sl": 0.015, "hold": 24},
    "vol_target":  {"label": "Volatility target: target = one normal daily move of the coin (stop / 1.25: about 1.2%-3.2%), Blitz's stop and session limit", "kind": "lane", "tgt": "vol", "stopx": 1.0, "hold": "session"},
}
RETIRED_WHY = "owner rule, Dec 11-12: the Blitz lane never tests size; the v3 arms traded other margins or leverage (records kept)"

def _session_hold(t):
    from .shorts import _session_cap; return _session_cap(int(t))

def _mtm(pos, cl):
    return pos["margin"] * (1.0 + pos["lev"] * (pos["sd"] * (cl / pos["entry"] - 1.0) - C.FEE))

def _new_state(cfg, t_now):
    return {"label": cfg["label"], "cash": START, "start": START, "equity": START, "peak": START, "maxDD": 0.0, "open": [], "closed": [], "lastT": t_now}

def _close_if(state, pos, hi, lo, cl, bt, timed):
    """one bar (hourly or 1-minute) against one open trade: stop first, then target, then the time limit; books the trade and returns True when it closed"""
    sd, ent = pos["sd"], pos["entry"]
    sl_px = ent * (1.0 - sd * pos["sl"]); tp_px = ent * (1.0 + sd * pos["tgt"])
    hit_sl = (lo <= sl_px) if sd > 0 else (hi >= sl_px); hit_tp = (hi >= tp_px) if sd > 0 else (lo <= tp_px)
    if not (hit_sl or hit_tp or timed): return False
    raw, why = (-pos["sl"], "SL") if hit_sl else ((pos["tgt"], "TP") if hit_tp else (sd * (cl / ent - 1.0), "TIME"))
    net = max(-1.0, pos["lev"] * (raw - C.FEE)); pnl = pos["margin"] * net; state["cash"] += pos["margin"] + pnl
    state["closed"].append({"coin": pos["coin"], "side": "LONG" if sd > 0 else "SHORT", "t_in": pos["t"], "t_out": bt, "margin": round(pos["margin"], 2), "lev": pos["lev"], "ret_pct": round(net * 100, 2), "pnl": round(pnl, 2), "why": why, **({"ref": pos["ref"], "move15_pct": pos["move15"], "moves": pos.get("moves"), "entry": ent} if "move15" in pos else {})})   # wait_see only: reference price and signed % move to the minute-15 entry (+ = our way)
    return True

def _step_arm(key, cfg, state, candles, signals, t_now):
    if state is None: state = _new_state(cfg, t_now)
    # 1. replay the bars since each open trade was last looked at
    still = []
    for pos in state["open"]:
        df = candles.get(pos["coin"]); closed = False
        if df is None: still.append(pos); continue
        for _, bar in df[(df["t"] > pos["lastCheck"]) & (df["t"] <= t_now)].iterrows():
            hi, lo, cl, bt = float(bar["H"]), float(bar["L"]), float(bar["Cl"]), int(bar["t"]); pos["lastCheck"] = bt
            if _close_if(state, pos, hi, lo, cl, bt, (bt - pos["t"]) >= pos["hold"] * HOUR): closed = True; break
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
    return _finish(state, cfg, candles, t_now)

def _finish(state, cfg, candles, t_now):
    # 3. equity marked to the latest close (unrealised included), drawdown
    eq = state["cash"]
    for p in state["open"]:
        df = candles.get(p["coin"]); eq += _mtm(p, float(df["Cl"].iloc[-1])) if df is not None and len(df) else p["margin"]
    state["equity"] = round(eq, 2); state["peak"] = round(max(state.get("peak", START), eq), 2)
    state["maxDD"] = round(max(state.get("maxDD", 0.0), (1.0 - eq / state["peak"]) * 100.0 if state["peak"] > 0 else 0.0), 2)
    state["closed"] = state["closed"][-200:]; state["lastT"] = t_now; state["label"] = cfg["label"]
    return state

# ---- Dec 14: "wait_see" (owner's idea: every real losing short went against us within minutes; calls move about +0.37% our way in the first 15 min).
# TIMESTAMP CONVENTION: candle 't' = the hour's OPEN time in seconds (Binance open_time // 1000), so the newest completed hour t_now closes at t_now + 3600.
# Blitz/blitz_control enter "at the close of hour t_now" with reference price = that close; for wait_see that moment is E = t_now + 3600.
# At the NEXT hourly run the arm fetches Binance FUTURES 1-minute bars from E; the minute bar opening at E + 14 min closes at E + 15 min: its close is the
# "price at +15 min". Moved our way vs the reference -> ENTER there (entry time E + 15 min); else SKIP. The session hold is counted from the signal hour t_now.
WAIT_MIN = 15
KLINES_URL = "https://fapi.binance.com/fapi/v1/klines"
SPOT_KLINES_URL = "https://data-api.binance.vision/api/v3/klines"
WAIT_ARMS = {
    "wait_see": {"label": "Wait and see: Blitz's entry, but only if the first 15 minutes move our way (enter at minute 15, else skip); Blitz's target, stop and session limit", "kind": "lane", "tgt": 0.01125, "stopx": 1.0, "hold": "session", "wait": WAIT_MIN},
}
SKIP_KEEP = 200

def fetch_1m(coin, start_s, end_s):
    """closed 1-minute bars [(open_s, o, h, l, c)] of the Binance futures perp COIN+'USDT' (same symbol as rm/fetch.py: 1000PEPE is already the perp name) in [start_s, end_s); None on failure (10 s timeout, one retry)"""
    import requests
    spot = (coin[4:] if coin.startswith("1000") else coin) + "USDT"          # GitHub's US runners get HTTP 451 from fapi.binance.com: fall back to Binance spot (data-api.binance.vision)
    for url, sym in ((KLINES_URL, f"{coin}USDT"), (SPOT_KLINES_URL, spot)):
        prm = {"symbol": sym, "interval": "1m", "startTime": int(start_s) * 1000, "endTime": int(end_s) * 1000 - 1, "limit": 1000}
        for _ in range(2):
            try:
                r = requests.get(url, params=prm, timeout=10); r.raise_for_status()
                rows = [(int(x[0]) // 1000, float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in r.json()]
                if rows: return rows
            except Exception: pass
    return None

def _wait_resolve(state, cfg, pend, t_now, fetch, log):
    """one pending entry -> entered (open position), skipped, or dropped. Never raises past the caller's try/except."""
    E = pend["t"] + HOUR; m15 = E + (WAIT_MIN - 1) * 60; end = t_now + HOUR
    rows = fetch(pend["coin"], E - 60, end)
    by = {r[0]: r for r in (rows or [])}
    if (E - 60) in by and by[E - 60][4] > 0:                                # put the minute bars on the reference's price scale (spot vs futures basis): the bar closing at the entry moment = ref
        k = pend["ref"] / by[E - 60][4]; by = {t: (t, o * k, h * k, l * k, c * k) for t, (_, o, h, l, c) in by.items()}
    if m15 not in by:
        state["dropped"] = (state.get("dropped") or [])[-(SKIP_KEEP - 1):] + [{"coin": pend["coin"], "t": pend["t"], "why": "no minute data"}]; state["nDropped"] = state.get("nDropped", 0) + 1
        log(f"blitz lab: wait_see dropped {pend['coin']}: no minute data"); return
    px, ref, sd = by[m15][4], pend["ref"], pend["sd"]; move = sd * (px / ref - 1.0)
    moves = {f"m{k}": (round(sd * (by[E + (k - 1) * 60][4] / ref - 1.0) * 100, 3) if E + (k - 1) * 60 in by else None) for k in (5, 10, 15, 30)}   # record only: signed % move at minutes 5/10/15/30 (+ = our way; None = minute missing). The rule stays minute 15
    if not move > 0:
        state["skipped"] = (state.get("skipped") or [])[-(SKIP_KEEP - 1):] + [{"coin": pend["coin"], "side": "LONG" if sd > 0 else "SHORT", "t": pend["t"], "ref": ref, "px15": px, "move_pct": round(move * 100, 3), "moves": moves}]; state["nSkipped"] = state.get("nSkipped", 0) + 1
        return
    margin = state["cash"] * FIXED_MARGIN
    if state["cash"] <= 10.0 or margin < 5.0: return
    state["cash"] -= margin
    pos = {"coin": pend["coin"], "sd": sd, "t": pend["t"], "tIn": E + WAIT_MIN * 60, "lastCheck": pend["t"], "entry": float(px), "margin": margin, "prob": pend.get("prob"), "lev": FIXED_LEV,
           "tgt": pend["tgt"], "sl": pend["sl"], "hold": pend["hold"], "ref": ref, "move15": round(move * 100, 3), "moves": moves}
    state["open"].append(pos)
    # replay the 1-minute bars after the entry minute, up to the end of hour t_now (the hourly bars take over from there). Time limit = the hourly rule: the hour bar opening at t+hold closes at t+(hold+1)h
    last = pos["tIn"]
    for r in sorted(by.values()):
        if r[0] < pos["tIn"] or r[0] + 60 > end: continue
        last = r[0] + 60
        if _close_if(state, pos, r[2], r[3], r[4], r[0], (r[0] + 60) >= pos["t"] + (pos["hold"] + 1) * HOUR): state["open"].remove(pos); return
    pos["lastCheck"] = max(E, (last // HOUR) * HOUR - HOUR)         # last fully covered hourly bar (never inside the entry hour's earlier minutes)

def _step_wait(key, cfg, state, candles, signals, t_now, fetch=None, log=print):
    fetch = fetch or fetch_1m
    if state is None: state = _new_state(cfg, t_now)
    state.setdefault("pending", []); state.setdefault("skipped", []); state.setdefault("nSkipped", 0)
    keep = []
    for pend in state["pending"]:
        if pend["t"] >= t_now: keep.append(pend); continue        # same hour: the minutes after the entry moment are not all in yet
        try: _wait_resolve(state, cfg, pend, t_now, fetch, log)
        except Exception as e:
            log(f"blitz lab: wait_see dropped {pend.get('coin')}: {type(e).__name__}")
            state["dropped"] = (state.get("dropped") or [])[-(SKIP_KEEP - 1):] + [{"coin": pend.get("coin"), "t": pend.get("t"), "why": "no minute data"}]; state["nDropped"] = state.get("nDropped", 0) + 1
    state["pending"] = keep
    state = _step_arm(key, cfg, state, candles, [], t_now)          # hourly replay of any open trade; never takes a signal itself
    if not state["open"] and not state["pending"] and state["cash"] > 10.0:
        for sg in signals:
            df = candles.get(sg["coin"])
            if df is None or len(df) == 0 or state["cash"] * FIXED_MARGIN < 5.0: continue
            sl = float(np.clip(sg["stop"] * cfg.get("stopx", 1.0), 0.004, 0.04))
            state["pending"].append({"coin": sg["coin"], "sd": sg["sd"], "stop": sg["stop"], "ref": float(df["Cl"].iloc[-1]), "t": t_now, "prob": sg.get("prob"),
                                     "tgt": float(cfg["tgt"]), "sl": round(sl, 5), "hold": _session_hold(t_now)})
            break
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
    need = {s["coin"] for s in signals + fade} | {p["coin"] for a in blitz["arms"].values() for p in a.get("open", []) + a.get("pending", [])}
    candles = {}
    for coin in need:
        try:
            T, O, Hh, Ll, Cc = J._bars(coin); m = T >= t_now - 72 * HOUR
            candles[coin] = pd.DataFrame({"t": T[m], "O": O[m], "H": Hh[m], "L": Ll[m], "Cl": Cc[m]})
        except Exception as e: log(f"blitz lab: no bars for {coin}: {e}")
    summary = []
    arms = dict(ARMS); arms.update(WAIT_ARMS)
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
        if cfg.get("wait"):                                                # the whole arm is isolated: a failure here leaves its old state and every other arm untouched
            try:
                import copy; blitz["arms"][key] = _step_wait(key, cfg, copy.deepcopy(blitz["arms"].get(key)), candles, sg, t_now, log=log)
            except Exception as e: log(f"blitz lab: {key} skipped: {type(e).__name__}: {str(e)[:100]}")
            continue
        blitz["arms"][key] = _step_arm(key, cfg, blitz["arms"].get(key), candles, sg, t_now)
        if cfg.get("sig"): blitz["arms"][key]["sig"] = cfg["sig"]
    for key, a in blitz["arms"].items():
        n = len(a["closed"]); w = sum(1 for x in a["closed"] if x["pnl"] > 0); summary.append(f"{key} ${a['equity']:.0f} ({n}t/{w}w)")
    blitz["updatedAt"] = now_iso; blitz["stream"] = {"t": st.get("t"), "n": len(st.get("calls") or [])}
    log("blitz lab: " + " | ".join(summary))
