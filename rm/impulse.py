"""LIQUIDATION IMPULSE: the rules (paper only, forward only). This file only MEASURES and SIGNALS and lists the registered paper accounts ("arms").
rm/impulse_live.py trades them on paper every 5 minutes; rm/impulse_auto.py judges, promotes and retires them.
Nothing here can open a Blitz trade, a demo trade or a real trade. Every number was fixed on Dec 23 2026, before the first scored trade.

WHAT IS MEASURED (per coin, at the close of each 5-minute bar, using only that bar and earlier ones)
  S6 / L6 = dollars of short / long positions liquidated in the last 30 minutes (15 minutes in the variant W15).
  normal  = the average of the same figure over the 7 days that end 1 hour before now (at least 48 hours of recording, never below $1,000).
  xS / xL = S6 or L6 divided by its normal.  share = that side's part of all liquidations in the window.
  r6      = price change over the window.  tb6 = part of the window's volume that was aggressive buying.
  imb     = average order-book imbalance of the last 3 bars (above 0 = more bids; a missing bar counts as 0).

THE FOUR TRIGGERS (the same trigger waits 2 hours on a coin before it fires again)
  SQZ_LONG    shorts are squeezed: xS >= 10, share >= 90%, S6 >= $100,000, price up, tb6 >= 55%, imb above 0. Buy.
  SNAP_SHORT  the squeeze is used up: within 6 hours of the last bar of a squeeze, S6 has fallen to 20% of that squeeze's peak or less, price is at
              least 2% above where the squeeze started, tb6 below 48%, imb below 0. Sell short. Once per squeeze.
  FLUSH_SHORT longs are flushed: xL >= 10, share >= 90%, L6 >= $100,000, price down, tb6 <= 45%, imb below 0. Sell short.
  BOUNCE_LONG the flush is used up: within 6 hours of a flush, L6 at 20% of its peak or less, price at least 2% below where the flush started,
              tb6 above 52%, imb above 0. Buy. Once per flush.
  CHAIR_LONG / CHAIR_SHORT: calls unlocked by the shadow chair gate (rm/chairs.py).

THE EXIT SHAPES
  vol = typical 1-hour price move (spread of 5-minute moves over the last 24 hours, at least 12 hours of them, x square root of 12).
  MICRO   take profit +0.6%; stop 1.5 x vol, kept between 0.35% and 1.2%; closed after 2 hours.  MICRO04 / MICRO10 = the same with +0.4% / +1.0%.
  MID     take profit +2.5%; stop 3 x vol, kept between 0.8% and 3%; closed after 48 hours.
  RUNNER  take profit +5%; same stop as MID; once the best gain reaches +1.5% the stop moves to +0.3%, then keeps at least half of the best gain; 72 hours.
  RUNFIX  the same as RUNNER without the moving stop (is the ratchet worth it?).

THE ARMS (one paper account each; 136 in week 1, 152 since Dec 30, when 16 of generation 2 joined and Fuel, Spring and the small targets were closed, see archived(); the first 90 are unchanged since Dec 23 00:00 UTC, the 46 "physics" arms joined the same morning, before any arm had been judged)
  base        4 triggers x MICRO, MID, RUNNER (12)                          chair calls  2 x MICRO, MID, RUNNER (6)
  challengers 4 triggers x MICRO, MID, RUNNER with ONE thing changed: X6 (6x normal), X15 (15x), W15 (15-minute window) (36)
              4 triggers x MICRO04, MICRO10, RUNFIX (12)
  combos      a base trigger taken only when newer data agrees, x MICRO, MID, RUNNER (24): see COMBOS below.
  physics     12 new triggers x MICRO, MID, RUNNER (36) and the Hurst router (10): rm/physics.py explains each one."""
import time, numpy as np
from . import config as C

H, BAR, DAY, WEEK = 3600, 300, 86400, 7 * 86400
MARGIN, LEVS = 0.30, (20, 15)                     # owner's non-negotiable: 30% margin at 20x and 15x
MAINT = 0.005; LIQ_DIST = 1 / max(LEVS) - MAINT
START, MAX_OPEN = 500.0, 3
N6 = 6; NORM_BARS = 7 * 288; NORM_MIN = 2 * 288; NORM_LAG = 12; NORM_FLOOR = 1000.0
X_MIN, SHARE_MIN, SIZE_MIN = 10.0, 0.90, 100_000.0
TB_SQZ, TB_FLUSH, TB_SNAP, TB_BOUNCE = 0.55, 0.45, 0.48, 0.52
EXH_FRAC, EXH_MOVE, EPISODE = 0.20, 0.02, 6 * H
COOLDOWN = 2 * H; CATCHUP = 48 * H
SIG_BARS, SIG_MIN = 288, 144
ARM, FIRST_LOCK, KEEP_FRAC = 0.015, 0.003, 0.5
_M = {"k": 1.5, "lo": 0.0035, "hi": 0.012, "hold": 2 * H}; _W = {"k": 3.0, "lo": 0.008, "hi": 0.030}
SHAPES = {"MICRO": {"tp": 0.006, **_M}, "MICRO04": {"tp": 0.004, **_M}, "MICRO10": {"tp": 0.010, **_M}, "MID": {"tp": 0.025, **_W, "hold": 48 * H},
          "RUNNER": {"tp": 0.050, **_W, "hold": 72 * H, "ratchet": True}, "RUNFIX": {"tp": 0.050, **_W, "hold": 72 * H},
          "LOCK": {"tp": 0.050, **_W, "hold": 72 * H, "ratchet": True, "arm": 0.012, "first": 0.003, "keep": 0.8},                                # Dec 30, generation 2 (rm/gen2.py)
          "TRAIL": {"tp": 0.100, **_W, "hold": 72 * H, "ratchet": True, "armVol": 2.0, "first": 0.0015, "keep": 0.0, "trailVol": 2.0}}
MOVING = ("RUNNER", "LOCK", "TRAIL")               # exits with a moving stop
assert max(s["hi"] for s in SHAPES.values()) < LIQ_DIST          # every stop sits inside the liquidation distance
PHYSICS = {"HAWKES_LONG": 1, "HAWKES_SHORT": -1, "COOL_SHORT": -1, "COOL_LONG": 1, "KYLE_LONG": 1, "KYLE_SHORT": -1, "FUEL_LONG": 1, "FUEL_SHORT": -1,
           "ISING_LONG": 1, "ISING_SHORT": -1, "SPRING_LONG": 1, "SPRING_SHORT": -1}
GEN2 = {"SQZ5_LONG": 1, "SQZ10_LONG": 1, "SNAP5_SHORT": -1, "SNAP10_SHORT": -1, "DIPSQZ_LONG": 1, "CROWDFLUSH_SHORT": -1}      # rm/gen2.py
TRIGGERS = {"SQZ_LONG": 1, "SNAP_SHORT": -1, "FLUSH_SHORT": -1, "BOUNCE_LONG": 1, "CHAIR_LONG": 1, "CHAIR_SHORT": -1, **PHYSICS, **GEN2}
VARIANTS = {"BASE": {"xmin": X_MIN, "n": N6}, "X6": {"xmin": 6.0, "n": N6}, "X15": {"xmin": 15.0, "n": N6}, "W15": {"xmin": X_MIN, "n": 3}}
CORE = ("MICRO", "MID", "RUNNER"); LIQ_TRIGGERS = tuple(TRIGGERS)[:4]
COMBOS = {  # name: (trigger, plain rule). The checks themselves are in impulse_live.Context
    "CBGAP": ("SQZ_LONG", "Coinbase premium (BTC, last 30 min) above its 24-hour average AND the coin's funding gap between exchanges wider than 6 hours ago"),
    "SKEWUP": ("SQZ_LONG", "BTC options paying more for upside than 24 hours ago (7-day 25-delta skew rising)"),
    "PERPLOW": ("SQZ_LONG", "the coin's futures trade below spot (middle exchange of OKX, Bitget, Gate, Hyperliquid): shorts are still crowded"),
    "CBSELL": ("FLUSH_SHORT", "Coinbase premium below its 24-hour average AND the BTC options skew falling"),
    "PERPHIGH": ("FLUSH_SHORT", "the coin's futures still trade above spot: longs are still crowded"),
    "OIOUT_S": ("SNAP_SHORT", "open interest over the exchanges fell 2% or more in the last hour: the positions are really closed"),
    "OIOUT_L": ("BOUNCE_LONG", "open interest over the exchanges fell 2% or more in the last hour: the positions are really closed"),
    "DOLLAR": ("BOUNCE_LONG", "the dollar fell against the euro over the last hour")}

ROUTES = {"HTREND": (("SQZ_LONG", "FLUSH_SHORT"), ("MID", "RUNNER")), "HFADE": (("SNAP_SHORT", "BOUNCE_LONG"), ("MICRO04", "MICRO", "MICRO10"))}      # the tape decides which exit a base signal gets

def arms():
    """{arm id: {trigger, variant, combo, shape, tier}}; the id is trigger|variant or combo|shape"""
    out = {}
    def add(tr, var, combo, shape, tier): out[f"{tr}|{combo or var}|{shape}"] = {"trigger": tr, "variant": var, "combo": combo, "shape": shape, "tier": tier, "side": "LONG" if TRIGGERS[tr] > 0 else "SHORT"}
    for tr in LIQ_TRIGGERS:
        for s in CORE: add(tr, "BASE", None, s, "base")
        for v in ("X6", "X15", "W15"):
            for s in CORE: add(tr, v, None, s, "challenger")
        for s in ("MICRO04", "MICRO10", "RUNFIX"): add(tr, "BASE", None, s, "challenger")
    for tr in ("CHAIR_LONG", "CHAIR_SHORT"):
        for s in CORE: add(tr, "BASE", None, s, "challenger")
    for c, (tr, _) in COMBOS.items():
        for s in CORE: add(tr, "BASE", c, s, "challenger")
    for tr in PHYSICS:
        for s in CORE: add(tr, "BASE", None, s, "physics")
    for r, (trs, shapes) in ROUTES.items():
        for tr in trs:
            for s in shapes: add(tr, "BASE", r, s, "physics")
    for tr in GEN2:                                                    # Dec 30: generation 2, 16 accounts
        for s in ("LOCK", "TRAIL"): add(tr, "BASE", None, s, "gen2")
    for tr in ("SQZ_LONG", "SNAP_SHORT"):                              # the same W15 signals as the first generation, with the new exits: a fair duel of exits
        for s in ("LOCK", "TRAIL"): add(tr, "W15", None, s, "gen2")
    return out
ARMS = arms()

# ── closed after week 1 (Dec 30 2026, docs_audit/studies/week1_2026-12-30) ──
# They open nothing more; open trades run out; records stay; they still count in every "how many were tested". Their signals are still written down for the learning record.
DEAD_TRIGGERS = ("FUEL_LONG", "FUEL_SHORT", "SPRING_LONG", "SPRING_SHORT"); DEAD_FAMILIES = ("Fuel", "Spring"); DEAD_SHAPES = ("MICRO", "MICRO04", "MICRO10")
def archived(arm):
    """why an account was closed after week 1, or None"""
    x = ARMS[arm]
    if x["tier"] == "gen2": return None
    if x["trigger"].startswith("FUEL"): return "Fuel: 3,638 signals picked coins no better than a lot (+0.004% a signal); every trade then paid about 0.12% in costs"
    if x["trigger"].startswith("SPRING"): return "Spring: 472 signals did worse than coins drawn by lot (-0.07% a signal); its longs also lost in the six weeks before (-0.45% a trade)"
    if x["shape"] in DEAD_SHAPES: return "Small target: wins +0.5%, loses 0.9%, so it must win 64 of 100 and won 52; it lost on 8,851 signals in both periods (-0.13% and -0.18% a trade)"
    return None

# ── measures ─────────────────────────────────────────────────────────────────────────────────────────
def features(K, liq, book, upto, n=N6):
    """all measures on one common 5-minute grid, {name: array (bars, coins)}; n = bars in the burst window. Every column uses bars <= its own only."""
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
    S6 = wide(liq, "liqS").fillna(0.0).rolling(n).sum(); L6 = wide(liq, "liqL").fillna(0.0).rolling(n).sum()
    norm = lambda x: x.shift(NORM_LAG).rolling(NORM_BARS, min_periods=NORM_MIN).mean().clip(lower=NORM_FLOOR)
    tot = (S6 + L6).where(S6 + L6 > 0)
    v6 = v.rolling(n).sum()
    F = {"S6": S6, "L6": L6, "xS": S6 / norm(S6), "xL": L6 / norm(L6), "shareS": S6 / tot, "shareL": L6 / tot, "c": c,
         "r6": c / c.shift(n) - 1, "tb6": tb.rolling(n).sum() / v6.where(v6 > 0), "imb": wide(book, "imb").fillna(0.0).rolling(3, min_periods=1).mean()}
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
def scan(M, K, S, born, cap=CATCHUP, xmin=X_MIN):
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
                big = bool(xv >= xmin and share >= SHARE_MIN and Q >= SIZE_MIN)            # NaN compares False: no history, no signal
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
