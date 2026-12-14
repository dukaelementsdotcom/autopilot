"""SHORT CONTESTANTS + SNIPER (owner, Nov 22). Each races live in its own $500 shadow account, one new trade a UTC day, at most 2 open.
Nothing here touches the Arbiter; a contestant takes over only by out-earning it under the judge. Every input is known at the decision hour.

  exhaust-short       buyer exhaustion on a normal coin that ran up 3-20% in 24h (not the 100% pump coins). Needs 3 of 4 green:
                      ORDER FLOW   price at its 24h high but spot / aggressive buyers not following (executed trades, hard to spoof)
                      VOLUME       ultra-high volume that ends in a long upper wick or a narrow body (buyers absorbed)
                      FUNDING      extreme positive funding (0.05% per 8h or 1.5 sigma above the coin's norm) = crowded longs that pay shorts
                      OPEN INTEREST open interest falling while price rises (a squeeze, no new buyers)
                      Full exit at +2%, 48 hours at most.
  exhaust-short-wide  the same signal aiming for +5% with a 2.5-4% stop (the 2-10% moves), 48 hours at most.
  sniper              the Arbiter's own best call (only a side it trusts now) but entered with a LIMIT order resting at the nearest key level
                      (a recent swing high for shorts, swing low for longs, 0.3-2% away). Fills only if price touches the level within 6 hours;
                      otherwise nothing happens. Tests whether better entries beat market entries. Fill is modelled at the level when touched
                      (optimistic: a real order can sit in a queue and miss), no slippage."""
import time, numpy as np, pandas as pd
from . import config as C
from .longs import _daily, _row, _hist

H = 3600; DAY = 86400
KINDS = ("exhaust-short", "exhaust-short-wide", "sniper", "blitz", "blitz-rotate", "blitz-smart")

def _entry_cfg(R, history=False):
    """the Arbiter whose graded calls Blitz takes: the main (champion) Arbiter with its upgrades, as the owner asked (Dec 6).
    Live: the Active Arbiter v2 (owner, Dec 9). history=True (studies on past months): without v2, whose odds and side records come from
    TODAY's live ledger and would leak into the past (review, Dec 9); the relaxed bar is kept so the calls match Blitz's entry rule."""
    from . import challengers as CH
    from .referee import V2_CFG
    if history: return {**CH.cfg_of(R, "champion"), "active": True, "relaxedBar": True}
    return {**CH.cfg_of(R, "champion"), "active": True, **V2_CFG}

def _resistances(d):
    """key levels above: daily swing highs of the last 60 days, yesterday's high, the 20-day high"""
    lv = [float(d.h.iloc[-1]), float(d.h.iloc[-20:].max())]
    Hh = d.h.values[-60:]
    for k in range(3, len(Hh) - 3):
        if Hh[k] >= Hh[k - 3:k + 4].max(): lv.append(float(Hh[k]))
    return sorted(set(lv))

def _stream(J, B, R, rows, S, pos_new, newest, REG):
    """once an hour: publish the active Arbiter's graded calls (A/B/S, best expected value first) as R['blitzStream'] - the single entry stream every Blitz Lab arm shares"""
    from . import referee as RF
    if (R.get("blitzStream") or {}).get("t") == int(newest): return
    K = RF._cands(J, B, R, None, _entry_cfg(R), rows, S, REG); calls = []
    try:
        from . import gatekeeper as GK; GK.record(R, K, J, rows, pos_new, newest)     # phase E (e): one decision record per call (read-only)
    except Exception as e: R.setdefault("gate", {})["error"] = f"{type(e).__name__}: {str(e)[:100]}"
    for side in ("long", "short"):
        if side not in K: continue
        for pos in pos_new:
            if not K[side]["grade"][pos]: continue
            i = int(rows[pos])
            if _real_block(R, J, i, newest): continue                       # owner rule Dec 14: the stream records Blitz's actual choices (Lab arms follow Blitz)
            calls.append({"coin": str(J.coin[i]), "side": side, "grade": str(K[side]["grade"][pos]), "ev": round(float(K[side]["ev"][pos]), 4), "pt": round(float(K[side]["pt"][pos]), 4), "stop": round(float(RF.stop_pct(J.dvol[i])), 5)})
    calls.sort(key=lambda c: -c["ev"]); seen = set(); out = []
    for c in calls:                                                        # one call per coin (its better side)
        if c["coin"] in seen: continue
        seen.add(c["coin"]); out.append(c)
    R["blitzStream"] = {"t": int(newest), "regime": REG.get(newest), "calls": out[:15]}

def _real_block(R, J, i, newest=None):
    """owner rule (Dec 14): None = Blitz may pick this call; else a dict (why, wallet, need) when the coin is in realcopy.REAL_TOO_SMALL_CHECK and the
    real account cannot open it. Reads R['real'] only (cached wallet and symbol info); never changes an order."""
    from . import realcopy as RC
    coin = str(J.coin[i])
    if coin not in RC.REAL_TOO_SMALL_CHECK: return None
    ok, why, need, wallet = RC.real_check(R, coin, float(J.O[i]), time.time())
    return None if ok else {"reason": why, "wallet": wallet, "need": need}

def _real_status(R, J, newest):
    """once an hour: is the BTC rule on, for the dashboard line (R['btcRule'])"""
    try:
        from . import realcopy as RC
        for coin in sorted(RC.REAL_TOO_SMALL_CHECK):
            ix = np.flatnonzero((np.asarray(J.coin) == coin) & (np.asarray(J.t) == newest)); old = (R.get("btcRule") or {}).get(coin) or {}
            px = float(J.O[int(ix[0])]) if len(ix) else old.get("px")          # no row this hour: the last known price (the rule is still evaluated every hour)
            ok, why, need, wallet = RC.real_check(R, coin, px, time.time())
            R.setdefault("btcRule", {})[coin] = {"t": int(newest), "on": not ok, "reason": why, "wallet": wallet, "need": need, "px": px}
    except Exception as e: R["btcRule"] = {"error": f"{type(e).__name__}: {str(e)[:80]}"}

def _note_skip(R, J, i, side, prob, blk, log=print):
    L = R.setdefault("blitzSkipReal", []); t = int(J.t[i]); coin = str(J.coin[i])
    if any(x.get("t") == t and x.get("coin") == coin and x.get("side") == side for x in L[-20:]): return
    L.append({"t": t, "coin": coin, "side": side, "prob": round(float(prob), 4), "reason": blk["reason"], "wallet": blk["wallet"], "need": blk["need"]})
    del L[:-100]
    log(f"blitz: skipped {coin} {side}: the real account cannot open it ({blk['reason']}); takes the next qualifying call")

def trade(kind, J, B, R, A, rows, S, pos_new, now_iso, newest, REG, ctx):
    if kind in ("blitz", "blitz-rotate", "blitz-smart"):
        try: _stream(J, B, R, rows, S, pos_new, newest, REG)
        except Exception as e: R["blitzStream"] = {"t": int(newest), "calls": [], "error": f"{type(e).__name__}: {str(e)[:100]}"}
    if kind in ("blitz", "blitz-rotate", "blitz-smart"): _real_status(R, J, int(newest))           # every hourly run, whether or not BTC has a row
    if kind in ("blitz", "blitz-rotate", "blitz-smart"): return _blitz(J, B, R, A, rows, S, pos_new, now_iso, newest, REG, ctx, kind)
    if kind == "sniper": return _sniper(J, B, R, A, rows, S, pos_new, now_iso, newest, REG, ctx)
    return _exhaust(kind, J, B, R, A, rows, S, pos_new, now_iso, newest, ctx)

def _exhaust(kind, J, B, R, A, rows, S, pos_new, now_iso, newest, ctx):
    from . import referee as RF
    if "short" not in B["sides"]: return
    if any(int(x["t"] // DAY) == newest // DAY for x in A["open"] + A["closed"][-10:]) or len(A["open"]) >= 2: return
    wide = kind == "exhaust-short-wide"; best = None; notes = {}
    for pos in pos_new:
        i = int(rows[pos]); coin = str(J.coin[i])
        if any(x["coin"] == coin for x in A["open"]): continue
        T, O, Hh, Ll, Cc = J._bars(coin); j = int(np.searchsorted(T, newest))
        if j < 24 * 5 or j >= len(T) + 1: continue
        r24 = float(Cc[j - 1] / Cc[j - 25] - 1)
        if not (0.03 <= r24 <= 0.20): continue                               # a normal run-up, not a 100% pump
        hi24 = float(Hh[j - 24:j].max()); near_high = bool(Cc[j - 1] >= 0.99 * hi24)
        tk1, si = _row(J, i, "tk1"), _row(J, i, "stimb24"); fr, frz, oi1, vr = _row(J, i, "w_x_fr"), _row(J, i, "w_x_frz"), _row(J, i, "w_x_oi1"), _row(J, i, "vr")
        rng = Hh[j - 2:j] - Ll[j - 2:j]; ok = rng > 0
        upper = np.where(ok, (Hh[j - 2:j] - np.maximum(O[j - 2:j], Cc[j - 2:j])) / np.where(ok, rng, 1), 0.0)
        body = np.where(ok, np.abs(Cc[j - 2:j] - O[j - 2:j]) / np.where(ok, rng, 1), 1.0)
        g = {"orderFlow": near_high and ((np.isfinite(si) and si < 0) or (np.isfinite(tk1) and tk1 < 0)),
             "volume": bool(np.isfinite(vr) and vr >= 1.5 and (upper.max() >= 0.4 or body.min() <= 0.35)),
             "funding": bool((np.isfinite(fr) and fr >= 0.0005) or (np.isfinite(frz) and frz >= 1.5)),
             "openInterest": bool(np.isfinite(oi1) and oi1 < 0)}
        n = sum(bool(v) for v in g.values()); notes[coin] = {"green": n, "r24": round(r24, 3), **{k: bool(v) for k, v in g.items()}}
        if n < 3: continue
        score = n + (max(0.0, frz) / 10 if np.isfinite(frz) else 0.0)
        if best is None or score > best[0]: best = (score, pos, i, n, r24)
    R.setdefault("shortsNow", {})[kind] = {"at": now_iso, "checked": notes if notes else None}
    if not best: return
    _, pos, i, n, r24 = best; pr = float(S["short"]["prob"][pos]); stp = float(RF.stop_pct(J.dvol[i]))
    if wide: stp = float(min(0.04, max(stp, 0.025))); T_ = 0.05
    else: T_ = RF.TARGET
    be = float((stp + C.FEE) / (T_ + stp)); n0 = len(A["open"])
    RF._open(J, B, A, i, ("short", "A", pr, 0.0), stp, be, S, pos, [], now_iso, R, {"spec": kind}, T=T_, Hz=48, ctx=ctx)
    if len(A["open"]) > n0:
        A["open"][-1].update(why=f"buyer exhaustion {n}/4 green after a {r24:+.1%} run in 24h", fullExit=True, maxHold=48)

def _sniper(J, B, R, A, rows, S, pos_new, now_iso, newest, REG, ctx):
    from . import referee as RF
    pend = A.setdefault("pending", [])
    keep = []                                                                  # 1) orders already resting: fill, expire or keep
    for p in pend:
        if newest >= p["t"] + 6 * H + H: continue                              # expired unfilled
        T, O, Hh, Ll, Cc = J._bars(p["coin"]); filled = None
        for k in np.flatnonzero((T >= p["t"]) & (T < newest)):
            if (p["side"] == "short" and Hh[k] >= p["level"]) or (p["side"] == "long" and Ll[k] <= p["level"]): filled = int(T[k]) + H; break
        if filled is None: keep.append(p); continue
        m = np.flatnonzero((J.coin == p["coin"]) & (J.t == filled))
        pp = [int(q) for q in pos_new if str(J.coin[int(rows[q])]) == p["coin"]]
        if not len(m) or not pp or p["side"] not in B["sides"]: continue
        i = int(m[0]); px = float(J.O[i]); lv = p["level"]; stp = p["stp"]
        if (p["side"] == "short" and px >= lv * (1 + stp)) or (p["side"] == "long" and px <= lv * (1 - stp)): continue    # the price ran through the stop before we could be managed
        n0 = len(A["open"])
        RF._open(J, B, A, i, (p["side"], "A", p["prob"], 0.0), stp, float(RF.breakeven(stp)), S, pp[0], [], now_iso, R, {"spec": "sniper", "_entry": lv}, T=RF.TARGET, Hz=RF.HORIZON, ctx=ctx)
        if len(A["open"]) > n0: A["open"][-1]["why"] = f"limit order filled at the key level {lv:.6g}"
    A["pending"] = keep
    if len(A["open"]) >= 2 or len(keep) >= 2: return                           # 2) place a new order (one a UTC day)
    if any(int(x["t"] // DAY) == newest // DAY for x in A["open"] + A["closed"][-10:] + keep): return
    reg = REG.get(newest) or ""; best = None
    for side in ("long", "short"):
        if side not in B["sides"] or not RF.side_live(R, side, B["sides"][side], reg): continue
        base = B["sides"][side]["base"]
        for pos in pos_new:
            pr = float(S[side]["prob"][pos])
            if pr < base: continue
            i = int(rows[pos]); coin = str(J.coin[i])
            if any(x["coin"] == coin for x in A["open"] + keep): continue
            d = _daily(J, coin, newest)
            if d is None or len(d) < 60: continue
            px = float(J.O[i])
            lv = [x for x in _resistances(d) if px * 1.003 <= x <= px * 1.02] if side == "short" else [x for x in _supports_below(d, px) if px * 0.98 <= x <= px * 0.997]
            if not lv: continue
            level = min(lv) if side == "short" else max(lv)                      # the nearest key level
            if best is None or pr - base > best[0]: best = (pr - base, side, coin, level, pr, float(RF.stop_pct(J.dvol[i])))
    R.setdefault("shortsNow", {})["sniper"] = {"at": now_iso, "resting": len(A["pending"]), "candidate": best[2] if best else None}
    if best:
        _, side, coin, level, pr, stp = best
        A["pending"].append({"coin": coin, "side": side, "level": float(level), "t": int(newest), "prob": round(pr, 3), "stp": stp, "placed": now_iso})

def _supports_below(d, px):
    L = d.l.values[-60:]; lv = [float(d.l.iloc[-1]), float(d.l.iloc[-20:].min())]
    for k in range(3, len(L) - 3):
        if L[k] <= L[k - 3:k + 4].min(): lv.append(float(L[k]))
    return sorted(set(lv))

BLITZ_MARGIN, BLITZ_LEV, BLITZ_ROE = 0.30, 20, 0.225          # owner's design (Nov 22, margin cap 30% from Nov 25): 30% of the account as margin, 20x, exit fully at +22.5% on the margin (= +1.125% price)

SMART_BANK_ROE = 15.0      # blitz-smart: a trade at +15% on margin or more is a candidate to bank
SMART_NEW_P = 0.55         # ...and the new trade must have at least a 55% chance of reaching its target
ROTATE_MIN_ROE = 5.0        # blitz-rotate only considers rotating once the open trade shows at least +5% on margin
ROTATE_EDGE = 3.0           # ...and only if the new trade beats staying by at least 3 points of margin (a swap is not free)

def _session_cap(t):
    """hold limit in hours, tied to the market sessions (UTC): a trade may run until the next session change (Asia 00, London 07, New York 13, late 21), never less than 4h, never more than 12h.
    A hypothesis from the owner (Nov 25), raced live - not proven."""
    hr = (t // 3600) % 24; nxt = next(b for b in (7, 13, 21, 24) if b > hr)
    return int(min(12, max(4, nxt - hr)))

SMART_P = {"bank": 15.0, "giveback": 0.5, "stall_h": 3, "small_roe": 8.0}   # thresholds; walk-forward tested by rm/smart_study.py before any change

def smart_reason(p, Cc, j, P=None):
    """per-hour exits for blitz-smart while a trade is open (owner, Dec 2). Returns the reason to close now, or None.
    Uses only closes up to bar j (known at that hour). The bigger trend is built from real 4-hour closes (every 4th hourly close back from now)."""
    P = P or SMART_P; sd = p["sd"]; lev = p.get("lev") or BLITZ_LEV; roe = sd * (float(Cc[j]) / p["entry"] - 1) * lev * 100
    peak = float(p.get("mfe", 0)) * lev * 100
    if peak > p.get("peakSeen", 0): p["peakSeen"] = peak; p["peakJ"] = j
    if peak >= P["bank"] and roe <= peak * P["giveback"] and roe > 0:                 # (3) do not give back more than the set share of a good peak
        return f"smart exit: gave back {P['giveback']:.0%} of the peak (+{roe:.1f}% now, peak +{peak:.1f}% on margin)"
    if peak >= P["bank"] and j - p.get("peakJ", j) >= P["stall_h"]:                    # (4) the move has stalled: no new high for N hours
        return f"smart exit: stalled, no new high for {P['stall_h']} hours (+{roe:.1f}% now, peak +{peak:.1f}%)"
    lo = max(0, j - 500); cl = pd.Series(np.asarray(Cc[lo:j + 1], dtype=float))
    if len(cl) < 200: return None
    c = float(cl.iloc[-1])
    c4 = cl.iloc[::-1].iloc[::4].iloc[::-1]                                             # real 4-hour closes ending now
    e4 = c4.ewm(span=20).mean()
    big_against = bool((sd < 0 and c > e4.iloc[-1] and e4.iloc[-1] > e4.iloc[-2]) or (sd > 0 and c < e4.iloc[-1] and e4.iloc[-1] < e4.iloc[-2]))  # plain bool: numpy bools cannot be saved to memory.json
    e6, e24 = cl.ewm(span=6).mean(), cl.ewm(span=24).mean()
    small_against = bool((sd < 0 and e6.iloc[-1] > e24.iloc[-1] and c > e6.iloc[-1]) or (sd > 0 and e6.iloc[-1] < e24.iloc[-1] and c < e6.iloc[-1]))
    # (2) a SHIFT: the trend has to turn against the trade after it was opened (shorts usually open after a run-up, so "already above the EMA" is not a shift)
    turn_big = big_against and p.get("prevBig") is False; turn_small = small_against and p.get("prevSmall") is False
    p["prevBig"], p["prevSmall"] = big_against, small_against
    if turn_big: return f"smart exit: bigger trend turned against the trade (4h trend, +{roe:.1f}% on margin)"
    if turn_small and roe >= P["small_roe"]: return f"smart exit: lower trend turned against the trade at +{roe:.1f}% on margin"
    return None

def _blitz(J, B, R, A, rows, S, pos_new, now_iso, newest, REG, ctx, kind="blitz"):
    """hardcoded: ONE trade at a time with 30% of the account as margin at 20x, the Arbiter's stop distance, a FULL exit at +22.5% on the margin
    (+1.125% price), no trailing, no add-on, no half exit; the moment it closes, look for the next one (no daily limit). Entry = the Arbiter's own
    best call among the sides it trusts right now. Only the 8% per-trade risk ceiling is lifted, and only for this paper shadow account."""
    from . import referee as RF
    held = A["open"][0] if A["open"] else None
    if held and kind not in ("blitz-rotate", "blitz-smart"): return
    reg = REG.get(newest) or ""; best = None
    K = RF._cands(J, B, R, None, _entry_cfg(R), rows, S, REG)       # v2 (Nov 25): entries are the ACTIVE Arbiter's graded calls (A/B/S), best expected value first - no more "any call above break-even"
    for side in ("long", "short"):
        if side not in K: continue
        for pos in pos_new:
            if held and str(J.coin[int(rows[pos])]) == held["coin"]: continue
            if not K[side]["grade"][pos]: continue
            ev = float(K[side]["ev"][pos]); pr = float(K[side]["pt"][pos])
            if kind == "blitz":                                              # owner rule Dec 14: never pick a coin the real account cannot open (BTC at a small wallet)
                blk = _real_block(R, J, int(rows[pos]))
                if blk:
                    if not held: _note_skip(R, J, int(rows[pos]), side, pr, blk)
                    continue
            if best is None or ev > best[0]: best = (ev, side, pos, pr)
    note = {"at": now_iso, "candidate": best[1] if best else None}
    if held:
        # ROTATION (owner's idea): stay for the rest of the 22.5%, or bank what we have and take the best trade the Arbiter offers now?
        # both sides in points of margin, with the same stop-based loss; q = the exit model's continuation odds for the held trade, pn = the Arbiter's odds for the new one
        # (its odds are for a +2% target, we aim for +1.125%, so pn is a little pessimistic). A swap must beat staying by ROTATE_EDGE points. No candidate -> stay.
        roe = float(held.get("roe") or 0.0); q = held.get("cont"); tgt_roe = BLITZ_ROE * 100
        note["held"] = {"coin": held["coin"], "roe": roe, "cont": q}
        if kind == "blitz-smart":                                                  # (2b) the Arbiter's regime label flips against the trade
            reg_now = str(REG.get(newest) or ""); against = reg_now.startswith("up") if held["sd"] < 0 else reg_now.startswith("down")
            was = held.get("regAgainst", False); held["regAgainst"] = against
            if against and not was and roe >= SMART_P["small_roe"]:
                px = float(ctx.get("live", {}).get(held["coin"]) or held.get("mark") or held["entry"])
                RF._close(A, held, px, f"smart exit: market regime turned to {reg_now} against the trade (+{roe:.1f}% on margin)", int(time.time())); held = None; note["regime"] = reg_now
        if held and kind == "blitz-smart" and best and q is not None and roe >= SMART_BANK_ROE and best[3] >= SMART_NEW_P:
            # smart exit 1 (owner): a good profit is in hand and a new graded trade has a high chance of beating what staying can still make
            i2 = int(rows[best[2]]); stp2 = float(RF.stop_pct(J.dvol[i2])); cost = C.FEE * BLITZ_LEV * 100
            ev_stay = q * (BLITZ_ROE * 100 - roe) - (1 - q) * (roe + held["stopPct"] * BLITZ_LEV * 100)
            ev_new = best[3] * BLITZ_ROE * 100 - (1 - best[3]) * stp2 * BLITZ_LEV * 100 - cost
            note["evStay"], note["evNew"] = round(ev_stay, 1), round(ev_new, 1)
            if ev_new - ev_stay >= ROTATE_EDGE:
                px = float(ctx.get("live", {}).get(held["coin"]) or held.get("mark") or held["entry"])
                RF._close(A, held, px, f"smart exit: banked +{roe:.0f}% on margin, a better trade was available (new {ev_new:+.1f} vs staying {ev_stay:+.1f} points)", int(time.time()))
                A.setdefault("rotations", []).append({"at": now_iso, "from": held["coin"], "roe": roe, "evStay": round(ev_stay, 1), "evNew": round(ev_new, 1)}); note["rotated"] = True; held = None
        if kind == "blitz-rotate" and best and q is not None and roe >= ROTATE_MIN_ROE:
            i2 = int(rows[best[2]]); stp2 = float(RF.stop_pct(J.dvol[i2])); cost = C.FEE * BLITZ_LEV * 100
            ev_stay = q * (tgt_roe - roe) - (1 - q) * (roe + held["stopPct"] * BLITZ_LEV * 100)
            ev_new = best[3] * tgt_roe - (1 - best[3]) * stp2 * BLITZ_LEV * 100 - cost
            note["evStay"], note["evNew"] = round(ev_stay, 1), round(ev_new, 1)
            if ev_new - ev_stay >= ROTATE_EDGE:
                px = float(ctx.get("live", {}).get(held["coin"]) or held.get("mark") or held["entry"])
                RF._close(A, held, px, f"rotated: banked {roe:+.0f}% on margin, a better trade was available (new {ev_new:+.1f} vs staying {ev_stay:+.1f} points)", int(time.time()))
                A.setdefault("rotations", []).append({"at": now_iso, "from": held["coin"], "roe": roe, "evStay": round(ev_stay, 1), "evNew": round(ev_new, 1)}); note["rotated"] = True; held = None
        if held: R.setdefault("shortsNow", {})[kind] = note; return
    R.setdefault("shortsNow", {})[kind] = note
    if not best: return
    _, side, pos, pr = best; i = int(rows[pos]); stp = float(RF.stop_pct(J.dvol[i])); T_ = BLITZ_ROE / BLITZ_LEV
    be = float((stp + C.FEE) / (T_ + stp))
    RF._open(J, B, A, i, (side, "A", pr, 0.0), stp, be, S, pos, [], now_iso, R, {"spec": kind, "_risk": 10.0, "_nocap": True, "_lev": BLITZ_LEV, "_budget": BLITZ_MARGIN}, T=T_, Hz=48, ctx=ctx)
    if A["open"] and A["open"][-1]["t"] == int(J.t[i]):
        A["open"][-1].update(why=f"{kind}: {BLITZ_MARGIN:.0%} margin at {BLITZ_LEV}x, full exit at +{BLITZ_ROE:.1%} on the margin" + (", smart exits" if kind == "blitz-smart" else ""),
                             fullExit=True, noadd=True, maxHold=_session_cap(int(J.t[i])), **({"smart": True} if kind == "blitz-smart" else {}))
