"""SQUEEZE GUARD and FED WINDOW (owner, Dec 9, after the HBAR short was squeezed). Both only stop NEW SHORTS of the Active Arbiter v2
(and so Blitz and the real copy); open trades keep their own stops, targets and time limits.

  squeeze wave: market-wide SHORT liquidations of the last 3 complete hours >= 4x their normal (median 3-hour sum of the previous 7
     days) AND shorts are >= 75% of all liquidations. Tested Dec 9 on 30 days of the own recorder, measured fairly (review: the wave must be
     known BEFORE the entry hour): shorts entered after a wave averaged -0.35% (161 calls) vs +0.64% for all others, about 1 point worse.
     (The first count, -1.35% vs +0.81%, wrongly included the squeeze hour's own jump.) Few episodes: re-tested monthly (retest).
  Fed window: no new shorts in the 8 hours before a Fed RATE DECISION (not minutes or speeches; review Dec 9). Tested Dec 9 on Fed events
     since 2020: BTC shorts opened 1-8 h before were stopped out 21% of the time vs 8% normally. Jobs reports: no effect (not used).
Time rule: the liquidation hour t (t..t+1h) is known from t+1h; a candidate row t (bar t..t+1h) is entered after t+1h."""
import os, time, numpy as np, pandas as pd
from . import config as C

H = 3600
WAVE_X, WAVE_SHARE, NORM_H, MIN_NORM_H = 4.0, 0.75, 168, 48
FED_BEFORE_H = 8
STALE_H = 3
STATE_MAX_AGE = 2 * H        # a guard state older than this (the update failed) is ignored: it never keeps blocking on old news

def _read(name, cols=None):
    p = f"{C.STATE_DIR}/collect/{name}"
    try: return pd.read_parquet(p, columns=cols) if os.path.exists(p) else None
    except Exception: return None

def wave_series(liq):
    """per complete hour: (short-liquidation multiple vs normal, short share, wave flag), market-wide"""
    g = liq.groupby("t")[["liqL", "liqS"]].sum().sort_index()
    idx = np.arange(int(g.index.min()), int(g.index.max()) + H, H); g = g.reindex(idx).fillna(0.0)
    s3 = g.liqS.rolling(3).sum(); l3 = g.liqL.rolling(3).sum()
    norm = s3.shift(1).rolling(NORM_H, min_periods=MIN_NORM_H).median()
    x = (s3 / norm.replace(0, np.nan)); share = s3 / (s3 + l3).replace(0, np.nan)
    return pd.DataFrame({"liqx": x, "share": share, "wave": (x >= WAVE_X) & (share >= WAVE_SHARE)}, index=idx)

def update(R, now=None, log=print):
    """the guard's state for this run, in R['squeeze'] (newest complete hour only, the same rule as tested)"""
    now = int(now or time.time()); old = R.get("squeeze") or {}
    out = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)), "atT": now, "wave": False, "fed": []}
    if old.get("record"): out["record"] = old["record"]          # the monthly re-test result is kept between runs
    R["squeeze"] = dict(out)                                     # reset FIRST: a failure below leaves "no wave", never an old wave
    liq = _read("rec_liq.parquet", ["t", "liqL", "liqS"])
    if liq is not None and len(liq): liq = liq[liq.t + H <= now]  # complete hours only
    if liq is not None and len(liq):
        W = wave_series(liq); last = int(W.index.max()); w = W.loc[last]
        out.update(hour=last, liqx=(round(float(w.liqx), 2) if np.isfinite(w.liqx) else None), share=(round(float(w.share), 2) if np.isfinite(w.share) else None))
        if now - (last + H) > STALE_H * H: out["note"] = f"liquidation record is {(now - last - H) / H:.0f} h old: the squeeze guard is off until it is fresh"
        else: out["wave"] = bool(w.wave)
        rec = W[W.wave & (W.index > last - 14 * 86400)]; out["waves14d"] = int(len(rec))
    else: out["note"] = "no liquidation record yet: the squeeze guard is off"
    fr = _read("rec_funding.parquet", ["t", "coin", "fr"])
    if fr is not None and len(fr):
        f = fr[fr.t == fr.t.max()]; out["fundingMedian"] = round(float(f.fr.median()) * 100, 4); out["crowded"] = bool(f.fr.median() < 0)
    ev = _read("events.parquet", ["t", "kind", "name"])
    if ev is not None and len(ev):
        e = ev[(ev.kind == "fomc") & (ev.name.astype(str).str.lower() == "fed rate decision") & (ev.t > now - H) & (ev.t <= now + 3 * 86400)]
        out["fed"] = sorted({int(t) for t in e.t})
    out["why"] = (("SQUEEZE WAVE: short liquidations of the last 3 hours at " + f"{out.get('liqx')}x normal, {int((out.get('share') or 0) * 100)}% shorts: no new shorts"
                   + (" (shorts are also crowded: funding below zero)" if out.get("crowded") else "")) if out["wave"] else "no squeeze wave")
    R["squeeze"] = out
    if out["wave"]: log(f"   squeeze guard: {out['why']}")
    return out

def blocked_shorts(R, t_rows):
    """per candidate row (bar start): True where a NEW short must not open (squeeze wave now, or a Fed decision within 8 h of entry)"""
    S = R.get("squeeze") or {}; t_rows = np.asarray(t_rows, np.int64); entry = t_rows + H
    if not S.get("atT") or time.time() - S["atT"] > STATE_MAX_AGE: return np.zeros(len(t_rows), bool)   # stale or missing state: guard off
    out = np.full(len(t_rows), bool(S.get("wave")), bool)
    for T in S.get("fed") or []:
        out |= (T - entry > 0) & (T - entry <= FED_BEFORE_H * H)
    return out

def retest(R, calls, log=print):
    """monthly record (dashboard): short calls entered during waves vs others, on the newest 30 days (re-checks the rule on fresh data)"""
    liq = _read("rec_liq.parquet", ["t", "liqL", "liqS"])
    if liq is None or not len(liq): return None
    W = wave_series(liq); t_new = int(W.index.max()) - 30 * 86400
    # fair: the wave must be known before the call's outcome starts (outcomes are measured from the start of hour t) -> wave of hour t-1
    d = [x for x in calls if x.get("side") == "short" and x.get("ret") is not None and x["t"] >= t_new and (x["t"] - H) in W.index]
    a = [x["ret"] for x in d if bool(W.loc[x["t"] - H, "wave"])]; b = [x["ret"] for x in d if not bool(W.loc[x["t"] - H, "wave"])]
    rec = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "inWave": len(a), "waveAvg": round(float(np.mean(a)) * 100, 2) if a else None,
           "others": len(b), "othersAvg": round(float(np.mean(b)) * 100, 2) if b else None,
           "waveDays": len({x["t"] // 86400 for x in d if bool(W.loc[x["t"] - H, "wave"])})}
    R.setdefault("squeeze", {})["record"] = rec
    return rec
