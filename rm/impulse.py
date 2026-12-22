"""LIQUIDATION IMPULSE (paper only, forward only): four triggers from forced closing of positions, each traded in three shapes.
Nothing here can open a Blitz trade, a demo trade or a real trade. All numbers below were fixed before any result and are not tuned on outcomes.

WHAT IS MEASURED (per coin, at the close of each 5-minute bar, using only that bar and earlier ones)
  S6 / L6 = dollars of short / long positions liquidated in the last 30 minutes.
  normal  = the average 30-minute figure over the 7 days that end 1 hour before now (at least 48 hours of recording, else no signal; never below $1,000).
  xS / xL = S6 or L6 divided by its normal.  share = that side's part of all liquidations in the 30 minutes.
  r6      = price change over 30 minutes.  tb6 = part of the 30-minute volume that was aggressive buying.
  imb     = average order-book imbalance of the last 3 bars (above 0 = more bids; a missing bar counts as 0).

THE FOUR TRIGGERS (entry at the OPEN of the next 5-minute bar; the same trigger waits 2 hours on a coin before it fires again)
  SQZ_LONG    shorts are squeezed: xS >= 10, share >= 90%, S6 >= $100,000, price up, tb6 >= 55%, imb above 0. Buy.
  SNAP_SHORT  the squeeze is used up: within 6 hours of the last bar of a squeeze (xS >= 10, share >= 90%, S6 >= $100,000), S6 has fallen to 20% of
              that squeeze's peak or less, price is at least 2% above where the squeeze started, tb6 below 48%, imb below 0. Sell short. Once per squeeze.
  FLUSH_SHORT longs are flushed: xL >= 10, share >= 90%, L6 >= $100,000, price down, tb6 <= 45%, imb below 0. Sell short.
  BOUNCE_LONG the flush is used up: within 6 hours of a flush, L6 at 20% of the flush's peak or less, price at least 2% below where the flush started,
              tb6 above 52%, imb above 0. Buy. Once per flush.
  CHAIR_LONG / CHAIR_SHORT: calls handed in by another module (add_calls); entry at the open of the first bar starting at or after the decision.

THE THREE SHAPES (every entry is traded in all three; each trigger x shape is its own $500 paper account)
  vol = typical 1-hour price move (spread of 5-minute moves over the last 24 hours, at least 12 hours of them, x square root of 12).
  MICRO   take profit +0.6%; stop 1.5 x vol, kept between 0.35% and 1.2%; closed after 2 hours.
  MID     take profit +2.5%; stop 3 x vol, kept between 0.8% and 3%; closed after 48 hours.
  RUNNER  take profit +5%; same stop as MID; at the close of the first bar whose best gain reaches +1.5% the stop moves to +0.3%; from the next bar
          close on it also keeps at least half of the best gain; closed after 72 hours.
  A bar that touches both stop and target counts as the stop. Exits fill at the level (a stop that the bar opens beyond fills at that worse open).
  Result = price move in the trade's favour - 0.14% (taker fee 0.05% + slippage 0.02%, both ways) - funding paid (shorts receive positive funding).
  Each trade uses 30% of the account as margin at 20x, isolated; at most 3 open per account and one per coin (else the entry is skipped); no daily limit.
  Every stop is at most 3%, inside the 4.5% liquidation distance of 20x. A second balance at 15x is kept for comparison.

THE EXAM (fixed in advance): each account is judged only when it has 30, 60, 90 ... closed trades. PASS needs: average result above 0; chance of that by
luck p <= 0.05 (whole weeks resampled, 4000 draws), Holm-corrected over all accounts judged so far; 30%-at-20x compounding above 1; trades in 3 or more
separate weeks. PASS only means "proven on paper" (a Needs-you card is to be built later)."""
import os, time, calendar, numpy as np
from . import config as C
from .calmtrend import funding, paid

H, BAR, DAY, WEEK = 3600, 300, 86400, 7 * 86400
SLIP = 0.0002; COST = 2 * (C.FEE_TAKER + SLIP)
MARGIN, LEV, LEV2 = 0.30, 20, 15                  # owner's non-negotiable: 30% margin, 20x (15x only as a shadow balance)
MAINT = 0.005; LIQ_DIST = 1 / LEV - MAINT
START, MAX_OPEN = 500.0, 3
N6 = 6; NORM_BARS = 7 * 288; NORM_MIN = 2 * 288; NORM_LAG = 12; NORM_FLOOR = 1000.0
X_MIN, SHARE_MIN, SIZE_MIN = 10.0, 0.90, 100_000.0
TB_SQZ, TB_FLUSH, TB_SNAP, TB_BOUNCE = 0.55, 0.45, 0.48, 0.52
EXH_FRAC, EXH_MOVE, EPISODE = 0.20, 0.02, 6 * H
COOLDOWN = 2 * H; CATCHUP = 48 * H; MAX_ENTRY_GAP = H
SIG_BARS, SIG_MIN = 288, 144
ARM, FIRST_LOCK, KEEP_FRAC = 0.015, 0.003, 0.5
SHAPES = {"MICRO": {"tp": 0.006, "k": 1.5, "lo": 0.0035, "hi": 0.012, "hold": 2 * H},
          "MID": {"tp": 0.025, "k": 3.0, "lo": 0.008, "hi": 0.030, "hold": 48 * H},
          "RUNNER": {"tp": 0.050, "k": 3.0, "lo": 0.008, "hi": 0.030, "hold": 72 * H, "ratchet": True}}
assert max(s["hi"] for s in SHAPES.values()) < LIQ_DIST
TRIGGERS = {"SQZ_LONG": 1, "SNAP_SHORT": -1, "FLUSH_SHORT": -1, "BOUNCE_LONG": 1, "CHAIR_LONG": 1, "CHAIR_SHORT": -1}
NEED_N, NEED_P, NEED_WEEKS, DRAWS, SEED = 30, 0.05, 3, 4000, 7
KEEP_CLOSED = 3000
RULES = ("Paper only, forward only. SQZ_LONG: buy a short squeeze (30-min short liquidations 10x normal, 90%+ of all, $100k+, price up, buyers and bids ahead). "
         "SNAP_SHORT: short it when it dies out (liquidations down 80% from the peak, price still 2%+ up, sellers and asks ahead). FLUSH_SHORT and BOUNCE_LONG are "
         "the mirror for long liquidations. Each entry runs as MICRO (+0.6%, 2 h), MID (+2.5%, 48 h) and RUNNER (+5% with a profit lock, 72 h), 30% margin at 20x, "
         "at most 3 open per account. Judged at 30, 60, 90 trades; a PASS opens nothing by itself.")

def _epoch(x):
    if isinstance(x, (int, float)): return int(x)
    try: return calendar.timegm(time.strptime(str(x)[:16].replace("T", " "), "%Y-%m-%d %H:%M"))
    except Exception: return int(time.time())

# ── data ─────────────────────────────────────────────────────────────────────────────────────────────
def _read(name, cols, lo):
    import pandas as pd
    p = f"{C.STATE_DIR}/collect/{name}.parquet"
    if not os.path.exists(p): return pd.DataFrame(columns=cols)
    try: return pd.read_parquet(p, columns=cols, filters=[("t", ">=", int(lo))])
    except Exception: return pd.DataFrame(columns=cols)

def load(lo_kl, lo_flow):
    """(klines per coin as arrays, liquidation rows, book rows). buf wins over kl for the same bar."""
    import pandas as pd
    cols = ["coin", "t", "o", "h", "l", "c", "v", "tb"]
    parts = [d for d in (_read("rec5m_kl", cols, lo_kl), _read("rec5m_buf", cols, lo_kl)) if len(d)]
    K = {}
    if parts:
        d = pd.concat(parts).drop_duplicates(["coin", "t"], keep="last").dropna().sort_values(["coin", "t"])
        d = d[(d.o > 0) & (d.c > 0) & (d.t % BAR == 0)]
        for c, g in d.groupby("coin", sort=True):
            if c not in C.DEAD: K[str(c)] = {q: g[q].to_numpy("int64" if q == "t" else "float64") for q in cols[1:]}
    return K, _read("rec5m_liq", ["coin", "t", "liqL", "liqS"], lo_flow), _read("rec5m_book", ["coin", "t", "imb"], lo_flow)

def features(K, liq, book, upto):
    """all measures on one common 5-minute grid, {name: array (bars, coins)}. Every column uses bars <= its own only."""
    import pandas as pd
    coins = list(K)
    firsts = [int(x.t.min()) for x in (liq,) if len(x)]
    if not coins or not firsts: return None
    g0 = firsts[0]                                                    # the liquidation recording starts here: nothing before it counts as "quiet"
    if upto < g0: return None
    grid = np.arange(g0, upto + 1, BAR, dtype="int64")
    def wide(d, col):
        if not len(d): return pd.DataFrame(np.nan, index=grid, columns=coins)
        s = d.drop_duplicates(["coin", "t"], keep="last").set_index(["t", "coin"])[col]
        return s.unstack("coin").reindex(index=grid, columns=coins).astype("float64")
    kl = pd.concat([pd.DataFrame(K[c]).assign(coin=c) for c in coins])
    c, v, tb = wide(kl, "c"), wide(kl, "v"), wide(kl, "tb")
    S6 = wide(liq, "liqS").fillna(0.0).rolling(N6).sum(); L6 = wide(liq, "liqL").fillna(0.0).rolling(N6).sum()
    norm = lambda x: x.shift(NORM_LAG).rolling(NORM_BARS, min_periods=NORM_MIN).mean().clip(lower=NORM_FLOOR)
    tot = (S6 + L6).where(S6 + L6 > 0)
    v6 = v.rolling(N6).sum()
    F = {"S6": S6, "L6": L6, "xS": S6 / norm(S6), "xL": L6 / norm(L6), "shareS": S6 / tot, "shareL": L6 / tot, "c": c,
         "r6": c / c.shift(N6) - 1, "tb6": tb.rolling(N6).sum() / v6.where(v6 > 0), "imb": wide(book, "imb").fillna(0.0).rolling(3, min_periods=1).mean()}
    out = {k: x.to_numpy() for k, x in F.items()}; out["t"] = grid; out["coins"] = coins
    return out

def vol_at(k, t):
    """about 1-hour volatility from the coin's 5-minute closes of the 24 h up to the bar starting at t; None = not enough history"""
    j = int(np.searchsorted(k["t"], t, side="right")); i = int(np.searchsorted(k["t"], t - SIG_BARS * BAR))
    T, c = k["t"][i:j], k["c"][i:j]
    if len(T) < 2 or T[-1] != t: return None
    r = np.diff(np.log(c))[np.diff(T) == BAR]
    return float(np.std(r, ddof=1) * np.sqrt(12)) if len(r) >= SIG_MIN else None

# ── signals ──────────────────────────────────────────────────────────────────────────────────────────
def scan(M, K, S, born, cap=CATCHUP):
    """walk every bar not yet seen (per coin), keep the squeeze / flush episodes, return the new orders. Bars before born never fire."""
    out = []
    if M is None: return out
    T = M["t"]; upto = int(T[-1]); seen = S.setdefault("seen", {}); eps = S.setdefault("episodes", {}); fired = S.setdefault("fired", {}); counts = S.setdefault("counts", {})
    for i, coin in enumerate(M["coins"]):
        k = K[coin]; end = min(upto, int(k["t"][-1]))
        start = int(seen[coin]) + BAR if coin in seen else born - DAY
        if cap is not None: start = max(start, end - cap + BAR)
        a, b = int(np.searchsorted(T, start)), int(np.searchsorted(T, end, side="right"))
        if b <= a: continue
        col = {n: M[n][:, i] for n in ("S6", "L6", "xS", "xL", "shareS", "shareL", "c", "r6", "tb6", "imb")}
        for j in range(a, b):
            t = int(T[j]); c, tb, imb, r6 = (col[n][j] for n in ("c", "tb6", "imb", "r6"))
            for liqn, x, sh, ride, rsd, exh in (("S6", "xS", "shareS", "SQZ_LONG", 1, "SNAP_SHORT"), ("L6", "xL", "shareL", "FLUSH_SHORT", -1, "BOUNCE_LONG")):
                Q, xv, share = col[liqn][j], col[x][j], col[sh][j]; key = f"{coin}|{ride}"; e = eps.get(key)
                if e and t - e["last"] > EPISODE: e = None; eps.pop(key)
                big = bool(xv >= X_MIN and share >= SHARE_MIN and Q >= SIZE_MIN)            # NaN compares False: no history, no signal
                if big:
                    if e is None: e = eps[key] = {"start": t, "last": t, "peak": float(Q), "px0": None, "fired": False}
                    e["last"] = t; e["peak"] = max(e["peak"], float(Q))
                    if e["px0"] is None and np.isfinite(c): e["px0"] = float(c)
                if not np.isfinite(c): continue
                hit = []
                if big and rsd * r6 > 0 and (tb >= TB_SQZ if rsd > 0 else tb <= TB_FLUSH) and rsd * imb > 0: hit.append(ride)
                if e and not e["fired"] and e["px0"] and Q <= EXH_FRAC * e["peak"] and rsd * (c / e["px0"] - 1) >= EXH_MOVE - 1e-12 \
                        and (tb < TB_SNAP if rsd > 0 else tb > TB_BOUNCE) and rsd * imb < 0: hit.append(exh)
                for trig in hit:
                    fk = f"{coin}|{trig}"
                    if t - fired.get(fk, -10**12) < COOLDOWN: continue
                    if trig == exh: e["fired"] = True                                        # also before born: that episode is spent
                    fired[fk] = t
                    if t < born: continue
                    counts[trig] = counts.get(trig, 0) + 1
                    num = lambda z: round(float(z), 4) if np.isfinite(z) else None
                    out.append({"trigger": trig, "coin": coin, "te": t + BAR,
                                "m": {"x": num(xv), "share": num(share), "tb6": num(tb), "imb": num(imb), "r6": num(r6), "liq6": num(Q), "peak6": num(e["peak"]) if e else None}})
        seen[coin] = int(T[b - 1])
    for key in [k for k, e in eps.items() if upto - e["last"] > EPISODE]: eps.pop(key)
    return out

def add_calls(R, calls):
    """queue calls from another module: [{"src", "coin", "side": "long"/"short", "t": decision epoch}]. Entered by the next step()."""
    S = R.setdefault("impulse", {}); seen = S.setdefault("seenCalls", []); n = 0
    for x in calls or []:
        try: coin, side, t = str(x["coin"]), str(x["side"]).lower(), int(x["t"])
        except Exception: continue
        key = f"{coin}|{side}|{t}"
        if side not in ("long", "short") or key in seen: continue
        seen.append(key); n += 1
        S.setdefault("pending", []).append({"trigger": "CHAIR_" + side.upper(), "coin": coin, "te": (t + BAR - 1) // BAR * BAR, "m": {"src": str(x.get("src", ""))[:20]}})
    del seen[:-2000]
    return n

# ── accounts, trades, exam ───────────────────────────────────────────────────────────────────────────
def _account():
    return {"equity": START, "eq15": START, "peak": START, "maxDD": 0.0, "n": 0, "wins": 0, "sumR": 0.0, "logc": 0.0, "weeks": {}, "skipped": 0}

def open_position(S, order, shape, t, px, sig, regime):
    key = f"{order['trigger']}|{shape}"; A = S["accounts"][key]
    mine = [p for p in S["open"] if p["key"] == key]
    if any(p["coin"] == order["coin"] for p in mine): return None
    if len(mine) >= MAX_OPEN:
        A["skipped"] += 1; S.setdefault("skipped", []).append({"key": key, "coin": order["coin"], "t": t, "why": "skipped: margin full"}); del S["skipped"][:-200]
        return None
    cfg = SHAPES[shape]; sd = TRIGGERS[order["trigger"]]; stp = float(np.clip(cfg["k"] * sig, cfg["lo"], cfg["hi"]))
    assert stp < LIQ_DIST, "stop beyond the liquidation distance"
    p = {"key": key, "trigger": order["trigger"], "shape": shape, "coin": order["coin"], "sd": sd, "side": "LONG" if sd > 0 else "SHORT", "t": int(t), "entry": float(px),
         "next": int(t), "stopPct": round(stp, 5), "lock": -stp, "best": 0.0, "armed": False, "mae": 0.0, "mfe": 0.0, "mark": float(px),
         "margin": MARGIN * A["equity"], "margin15": MARGIN * A["eq15"], "regime": regime, "m": {**order["m"], "sig": round(float(sig), 5)}}
    S["open"].append(p)
    return p

def advance(p, k, upto):
    """walk the completed bars of one trade up to bar `upto`; returns (exit price, exit time, how) or None"""
    cfg = SHAPES[p["shape"]]; T = k["t"]; sd, e = p["sd"], p["entry"]; j = int(np.searchsorted(T, p["next"]))
    while j < len(T) and T[j] <= upto:
        t = int(T[j]); o, h, l, c = k["o"][j], k["h"][j], k["l"][j], k["c"][j]
        if t > p["next"]: p["gap"] = True
        if t >= p["t"] + cfg["hold"]: return float(o), t, "time"                   # only after a hole in the recording
        lo_g, hi_g = (l / e - 1, h / e - 1) if sd > 0 else (1 - h / e, 1 - l / e)   # worst and best gain inside the bar
        stop_px = e * (1 + sd * p["lock"])
        if lo_g <= p["lock"] + 1e-12:
            px = min(stop_px, o) if sd > 0 else max(stop_px, o)
            p["mae"] = min(p["mae"], sd * (px / e - 1)); p["mfe"] = max(p["mfe"], sd * (o / e - 1))
            return float(px), t + BAR, "ratchet" if p["armed"] else "stop"
        p["mae"] = min(p["mae"], float(lo_g))
        if hi_g >= cfg["tp"] - 1e-12:
            p["mfe"] = max(p["mfe"], cfg["tp"])
            return float(e * (1 + sd * cfg["tp"])), t + BAR, "target"
        p["mfe"] = max(p["mfe"], float(hi_g)); p["best"] = max(p["best"], float(hi_g)); p["mark"] = float(c); p["next"] = t + BAR
        if cfg.get("ratchet"):
            if p["armed"]: p["lock"] = max(p["lock"], KEEP_FRAC * p["best"])
            elif p["best"] >= ARM - 1e-12: p["armed"] = True; p["lock"] = FIRST_LOCK
        if t + BAR - p["t"] >= cfg["hold"]: return float(c), t + BAR, "time"
        j += 1
    return None

def close_position(S, F, p, px, t, how):
    r = float(p["sd"] * (px / p["entry"] - 1) - COST - p["sd"] * paid(F, p["coin"], p["t"] + 1, t))
    A = S["accounts"][p["key"]]
    A["equity"] += max(p["margin"] * LEV * r, -p["margin"]); A["eq15"] += max(p["margin15"] * LEV2 * r, -p["margin15"])     # isolated: never more than the margin
    A["peak"] = max(A["peak"], A["equity"]); A["maxDD"] = max(A["maxDD"], 1 - A["equity"] / A["peak"])
    A["n"] += 1; A["wins"] += int(r > 0); A["sumR"] += r; A["logc"] += float(np.log(max(1 + MARGIN * LEV * r, 1e-12)))
    w = A["weeks"].setdefault(str(p["t"] // WEEK), [0.0, 0]); w[0] += r; w[1] += 1
    S["closed"].append({**{q: p[q] for q in ("trigger", "shape", "side", "coin", "t", "entry", "stopPct", "regime", "m")}, "exitT": int(t), "exit": float(px), "how": how,
                        "r": round(r, 6), "mae": round(p["mae"] * 100, 3), "mfe": round(p["mfe"] * 100, 3), **({"gap": True} if p.get("gap") else {})})
    del S["closed"][:-KEEP_CLOSED]
    S["open"].remove(p)
    if A["n"] % NEED_N == 0: S["exam"][p["key"]] = judge(A); holm(S["exam"])

def judge(A):
    """one account's look: whole weeks resampled, p of 'average result <= 0'"""
    u = [A["weeks"][w] for w in sorted(A["weeks"], key=int)]; s = np.array([x[0] for x in u]); c = np.array([x[1] for x in u], float)
    ix = np.random.default_rng(SEED).integers(0, len(u), (DRAWS, len(u)))
    p = float((1 + (s[ix].sum(1) / c[ix].sum(1) <= 0).sum()) / (DRAWS + 1))
    return {"n": A["n"], "mean": A["sumR"] / A["n"], "p": p, "compound": float(np.exp(min(A["logc"], 50))), "weeks": len(u), "pass": False}

def holm(E):
    """Holm step-down over every account judged so far, then the other three conditions"""
    order = sorted(E, key=lambda k: E[k]["p"]); ok = True
    for i, k in enumerate(order):
        ok = ok and E[k]["p"] <= NEED_P / (len(order) - i)
        e = E[k]; e["pass"] = bool(ok and e["mean"] > 0 and e["compound"] > 1 and e["weeks"] >= NEED_WEEKS)

def execute(S, K, F, regime, newest):
    """in time order: fill waiting orders at the open of their bar, walk open trades bar by bar"""
    due = {}; wait = []
    for o in S["pending"]:
        if o["te"] < S["born"] or newest - o["te"] > CATCHUP: S["dropped"] += 1; continue
        k = K.get(o["coin"]); j = int(np.searchsorted(k["t"], o["te"])) if k else 0
        if not k or j >= len(k["t"]) or k["t"][j] > newest: wait.append(o); continue
        t = int(k["t"][j]); sig = vol_at(k, t - BAR)
        if t - o["te"] > MAX_ENTRY_GAP or sig is None: S["dropped"] += 1; continue
        due.setdefault(t, []).append((o, float(k["o"][j]), sig))
    S["pending"] = wait
    starts = [p["next"] for p in S["open"] if p["coin"] in K] + list(due)
    if starts:
        for b in range(max(min(starts), newest - 7 * DAY), newest + 1, BAR):
            for o, px, sig in sorted(due.pop(b, []), key=lambda x: (-(x[0]["m"].get("x") or 0), x[0]["coin"], x[0]["trigger"])):
                for shape in SHAPES:
                    p = open_position(S, o, shape, b, px, sig, regime)
                    if p: S["entries"] += 1
            for p in list(S["open"]):
                if p["coin"] in K and p["next"] <= b:
                    x = advance(p, K[p["coin"]], b)
                    if x: close_position(S, F, p, *x)
    for p in list(S["open"]):                                                 # a coin whose bars stopped coming: closed at its last price once its time is up
        if newest - p["next"] > CATCHUP and newest - p["t"] >= SHAPES[p["shape"]]["hold"]: close_position(S, F, p, p["mark"], p["next"], "time, no data")

def step(R, J, now_iso, log=print, F=None):
    """hourly: read the 5-minute recordings, fire the new signals, replay the new bars of every trade. J is not used."""
    S = R.setdefault("impulse", {}); now = _epoch(now_iso)
    if not S.get("born"): S["born"] = now
    for k, v in (("open", []), ("closed", []), ("pending", []), ("exam", {}), ("counts", {}), ("episodes", {}), ("dropped", 0), ("entries", 0)): S.setdefault(k, v)
    A = S.setdefault("accounts", {})
    for t in TRIGGERS:
        for s in SHAPES: A.setdefault(f"{t}|{s}", _account())
    S["rules"] = RULES; S["at"] = now_iso
    lo = min([now - 5 * DAY] + [p["next"] - 2 * DAY for p in S["open"]])
    K, liq, book = load(max(lo, now - 14 * DAY), now - 12 * DAY)
    done = now - BAR                                                          # only bars that have finished
    for c in list(K):
        n = int(np.searchsorted(K[c]["t"], done, side="right"))
        if n: K[c] = {q: v[:n] for q, v in K[c].items()}
        else: del K[c]
    if not K: S["note"] = "no 5-minute price bars"; return S
    newest = max(int(k["t"][-1]) for k in K.values())
    if len(liq) and len(book):
        upto = min(newest, int(liq.t.max()), int(book.t.max()))               # a late feed must not read as "quiet": signals wait for it
        for o in scan(features(K, liq, book, upto), K, S, S["born"]): S["pending"].append(o)
        S["lastBar"] = max(int(S.get("lastBar") or 0), upto); S["note"] = "" if newest - upto <= H else "liquidation or book recording is behind: no new signals"
    else: S["note"] = "no liquidation or book recording: no new signals"
    before = len(S["closed"]), S["entries"]
    execute(S, K, funding() if F is None else F, str(R.get("regimeNow") or "unknown"), newest)
    if S["entries"] > before[1]: log(f"impulse (paper): {S['entries'] - before[1]} new paper positions, {len(S['open'])} open")
    return S

def summary(R):
    """small dict for the dashboard"""
    S = R.get("impulse") or {}; acc = {}
    for k, a in (S.get("accounts") or {}).items():
        e = (S.get("exam") or {}).get(k)
        acc[k] = {"n": a["n"], "win": round(100 * a["wins"] / a["n"], 1) if a["n"] else None, "meanR": round(100 * a["sumR"] / a["n"], 3) if a["n"] else None,
                  "equity": round(a["equity"], 2), "eq15": round(a["eq15"], 2), "maxFall": round(100 * a["maxDD"], 1),
                  "exam": "not judged yet" if not e else ("PASS (paper)" if e["pass"] else f"not passed at {e['n']}")}
    return {"born": S.get("born"), "lastBar": S.get("lastBar"), "open": len(S.get("open") or []), "note": S.get("note", ""), "fired": dict(S.get("counts") or {}), "accounts": acc}
