"""Re-grade of past paper records (owner, Dec 10: "huge problem, fix it").

Until Dec 10 every paper account judged a trade's ENTRY hour on that hour's whole high and low, including the minutes BEFORE a live
entry. Stops and targets reached before the fill were booked as if they happened after it (NEAR Dec 9: +$128 booked, never
happened; JUP Dec 10: +$137). The live code is fixed (referee._manage). This walks every closed trade of every running account
once:

  only trades filled at the live price whose exit was booked inside the entry hour by a stop or a target are affected
  -> 1-minute prices from the fill on: was the booked level really reached after the fill?
     yes -> confirmed, unchanged
     no  -> replay the trade on 1-minute prices from the fill: stop first, then target, else the time limit's close
            (approximate: break-even moves, adds and evidence exits are not replayed; the trade size is kept)
            the difference goes into the account's cash, and the record keeps what was booked before.

Later trades were sized from the uncorrected cash; that is not replayed. Work is limited per run (MAX_FETCH) and resumes next run.
"""
import time
import numpy as np

H = 3600
MAX_FETCH = 120
TOL = 0.0005             # spot vs futures: a level within 0.05% counts as reached
DONE_KEY = "regradeDec10"


def _klines(coin, t0, t1):
    """1-minute [open time s, high, low, close] from t0 to t1 (spot, Binance public data); None if not reachable"""
    import requests
    sym, mul = (coin[4:], 1000.0) if coin.startswith("1000") else (coin, 1.0)
    out = []; s = int(t0)
    while s < t1 and len(out) < 2000:                                 # at most 2 pages (33 hours) per trade
        try:
            r = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": f"{sym}USDT", "interval": "1m", "startTime": s * 1000,
                             "endTime": int(t1) * 1000 - 1, "limit": 1000}, timeout=15)
            k = r.json() if r.ok else None
        except Exception: k = None
        if not isinstance(k, list): return None
        if not k: break
        out += [(int(x[0]) // 1000, float(x[2]) * mul, float(x[3]) * mul, float(x[4]) * mul) for x in k]
        s = out[-1][0] + 60
    return out


def affected(c):
    """closed in its entry hour by a stop or a target, after a live-price fill"""
    if c.get("fill") != "live price" or c.get("regraded") or c.get("ft"): return False
    if int(c.get("exitT") or 0) != int(c["t"]) + 2 * H: return False
    how = str(c.get("how") or "")
    if "to the minute" in how: return False                     # booked by the server watching live: already after the fill
    return how == "stop" or (how.startswith("target") and "full exit" in how)     # two-part exits (half, then the rest) are left as booked


def replay(c, mins, ft):
    """the trade on 1-minute prices from the fill: (exit price, how)"""
    sd = 1 if c.get("side") == "LONG" else -1; stop, tgt = float(c["stop"]), float(c["target"])
    mh = float(c.get("maxHold") or 72); t_end = int(c["t"]) + int(mh * H)
    last = None
    for t, hi, lo, cl in mins:
        if t < ft: continue
        if t >= t_end: break
        if (sd > 0 and lo <= stop) or (sd < 0 and hi >= stop): return stop, "stop"
        if (sd > 0 and hi >= tgt) or (sd < 0 and lo <= tgt): return tgt, f"target +{abs(tgt / float(c['entry']) - 1) * 100:.1f}%"
        last = cl
    return (last, f"time ({mh:g}h)") if last is not None else (None, None)


def two_part(c):
    """half at the target, the rest later: not re-graded (when the half was booked is not recorded)"""
    return c.get("fill") == "live price" and not c.get("ft") and bool(c.get("half")) and int(c.get("exitT") or 0) >= int(c["t"]) + 2 * H

def run(R, log=print, max_fetch=MAX_FETCH, fetch=_klines, now=None, budget_s=120):
    from .referee import fill_time
    t_start = time.time()
    st = R.setdefault(DONE_KEY, {"started": time.strftime("%Y-%m-%d %H:%M"), "accounts": {}})
    if st.get("finished"): return st
    accts = [("champion", R.get("acct"))] + [(n, c.get("acct")) for n, c in (R.get("chal") or {}).items()]
    now = now or time.time(); left = max_fetch; pending = 0
    for name, A in accts:
        if not A: continue
        S = st["accounts"].setdefault(name, {"checked": 0, "confirmed": 0, "phantom": 0, "usd": 0.0, "unpriced": 0})
        S["twoPart"] = sum(1 for c in A.get("closed") or [] if two_part(c))
        for c in A.get("closed") or []:
            if not affected(c): continue
            ft = fill_time(c, A); end = int(c["t"]) + int(float(c.get("maxHold") or 72) * H)
            if end > now: pending += 1; continue                       # its time limit has not passed yet: grade it later
            if left <= 0 or time.time() - t_start > budget_s: pending += 1; continue
            mins = fetch(c["coin"], (ft // 60 + 1) * 60, end)
            left -= 1
            if mins is None:
                c["regradeTries"] = int(c.get("regradeTries") or 0) + 1
                if c["regradeTries"] >= 5: c["regraded"] = {"result": "no minute prices (5 tries)"}; S["unpriced"] += 1
                else: pending += 1
                continue
            S["checked"] += 1
            if not mins: c["regraded"] = {"result": "no minute prices"}; S["unpriced"] += 1; continue
            sd = 1 if c.get("side") == "LONG" else -1; lvl = float(c.get("exit") or c.get("exitPx"))
            entry_end = int(c["t"]) + 2 * H
            first = [m for m in mins if m[0] < entry_end]
            tg = str(c["how"]).startswith("target"); up, dn = lvl * (1 - TOL), lvl * (1 + TOL)
            hit = any(((hi >= up) if (sd > 0) == tg else (lo <= dn)) for _, hi, lo, _ in first)
            if hit: c["regraded"] = {"result": "confirmed"}; S["confirmed"] += 1; continue
            px, how = replay(c, mins, (ft // 60 + 1) * 60)
            if px is None: c["regraded"] = {"result": "no minute prices after the fill"}; S["unpriced"] += 1; continue
            if abs(px - lvl) <= lvl * 1e-9 and how.split(" ")[0] == str(c["how"]).split(" ")[0]:
                c["regraded"] = {"result": "confirmed later (same price, after the entry hour)"}; S["confirmed"] += 1; continue
            notional = float(c.get("notional") or (float(c.get("margin") or 0) * float(c.get("lev") or 20)))
            delta = round(notional * sd * (px - lvl) / float(c["entry"]), 2)
            c["regraded"] = {"result": "phantom", "was": {"exit": lvl, "how": c["how"], "usd": c.get("usd")}, "delta": delta}
            c["exit"] = c["exitPx"] = px; c["how"] = f"{how} (re-graded Dec 10: the booked {str(c['how']).split(' ')[0]} came before the fill)"
            c["usd"] = round(float(c.get("usd") or 0) + delta, 2); c["pct"] = round(sd * (px / float(c["entry"]) - 1) * 100, 2)
            c["roe"] = round(c["usd"] / max(1e-9, float(c.get("margin") or 0)) * 100, 1) if c.get("margin") else c.get("roe")
            A["cash"] = round(A["cash"] + delta, 2); A["equity"] = round(float(A.get("equity") or A["cash"]) + delta, 2)
            S["phantom"] += 1; S["usd"] = round(S["usd"] + delta, 2)
            log(f"regrade {name}: {c['coin']} {c.get('side')} {c['regraded']['was']['how']} -> {c['how'][:40]} ({delta:+.2f} USD)")
    st["pending"] = pending
    if not pending: st["finished"] = time.strftime("%Y-%m-%d %H:%M")
    return st
