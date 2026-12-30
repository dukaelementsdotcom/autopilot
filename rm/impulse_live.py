"""IMPULSE LIVE LANE (paper only): every 5 minutes, about 30 seconds after a bar closes, on its own branch ("impulse"). It never reads or writes the
memory the hourly run and the real account use, so it cannot collide with them. Rules: rm/impulse.py. Judge: rm/impulse_auto.py.

ENTRY  a signal counts only if this run sees it within 10 minutes of its bar's close; the paper trade then enters at the price that is on the screen NOW:
       live futures ask for a long, bid for a short, plus 0.02% for the delay. Bitget futures stand in for Binance futures, which refuse GitHub's machines. A signal
       seen later is written down as missed and never entered, so no fill is ever taken from the past. The spread is paid in full, and a coin whose spread is wider than 0.30% right then is not traded.
EXIT   on 1-minute futures prices after the entry. Target = a waiting order at the level (maker fee 0.02%). Stop, time limit and ratchet = market orders (taker fee
       0.05% + half the spread + 0.02%), at the level or at the minute's open when it opened beyond it. A minute that touches both counts as the stop.
       The runner's stop is moved at 5-minute marks only. Entry pays the taker fee 0.05%. Funding is added from the recorded settlements.
SIZE   30% of the account as margin at 20x, and the same trades at 15x, each compounding by itself; at most 3 open per arm, one per coin, no daily limit.
       Equity and deepest fall include the open trades at today's price, every 5 minutes."""
import gzip, json, os, sys, time, zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, requests
from . import config as C, impulse as I
from .impulse import H, BAR, DAY, WEEK, MARGIN, LEVS, SHAPES, ARMS

DIR = lambda: os.environ.get("RM_IMPULSE_STATE", "impulse_state")
FRESH = 600                                   # a signal older than this is missed, not entered
DELAY = 0.0002; COARSE = 0.003
KEEP_CLOSED, KEEP_BUF = 6000, 26 * H
DATA = "https://data-api.binance.vision/api/v3/"
WEB = requests.Session(); WEB.headers["User-Agent"] = "research-machine/1.0"

# ── state ────────────────────────────────────────────────────────────────────────────────────────────
def load_state(d=None):
    p = os.path.join(d or DIR(), "state.json.gz")
    if not os.path.exists(p): return {}
    with gzip.open(p, "rt") as f: return json.load(f)              # an unreadable file raises: the run stops and the saved record stays as it was

def save_state(S, d=None):
    d = d or DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz")
    with gzip.open(p + ".tmp", "wt") as f: json.dump(S, f, separators=(",", ":"))
    os.replace(p + ".tmp", p)

def new_arm(now):
    lev = lambda: {"eq": I.START, "mtm": I.START, "peak": I.START, "dd": 0.0, "logg": 0.0}
    return {"born": int(now), "n": 0, "wins": 0, "sumR": 0.0, "sumGross": 0.0, "sumFund": 0.0, "blocks": {}, "weeks": [], "how": {}, "skipped": 0, "noInput": 0, "looks": [], "status": "running", "lev": {str(L): lev() for L in LEVS}}

def prepare(S, now):
    S.setdefault("born", int(now)); S.setdefault("sig", {}); A = S.setdefault("arms", {})
    for k, v in (("open", []), ("closed", []), ("signals", []), ("missed", 0), ("seq", 0), ("calls", [])): S.setdefault(k, v)
    for a in ARMS:
        if a not in A: A[a] = new_arm(now)
    return S

def close_dead(S, now):
    """Dec 30: the accounts closed after week 1 (rm/impulse.py archived()) open nothing more; their open trades run out by their own rules"""
    for a in ARMS:
        x = S["arms"][a]; why = I.archived(a)
        if why and x["status"] == "running": x["status"] = "archived"; x["archived"] = {"at": int(now), "n": x["n"], "why": why}

# ── live data ────────────────────────────────────────────────────────────────────────────────────────
def _json(url, timeout=10, **params):
    r = WEB.get(url, params=params, timeout=timeout); r.raise_for_status(); return r.json()

def server_rows(kind, since, now):
    """the own recorder's minute rows of one kind since `since`"""
    import datetime as dt
    url, key = os.environ.get("RM_OWN_RELAY", ""), os.environ.get("RM_RELAY_KEY", ""); rows = []
    if not url or not key: raise RuntimeError("no recorder address")
    day = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat()
    for d in sorted({day(since), day(now)}):
        for i in range(2):
            try:
                r = WEB.get(url.split("/api/")[0] + "/rec/get", params={"day": d, "kind": kind, "since": int(since)}, headers={"x-relay-key": key}, timeout=20)
                if r.status_code in (200, 404): break
            except requests.RequestException:
                if i: raise RuntimeError(f"the recorder did not answer ({kind})") from None        # never repeats the address in a public log
        else: raise RuntimeError(f"the recorder answered {r.status_code} ({kind})")
        if r.status_code == 200:
            for l in r.text.splitlines():
                try: rows.append(json.loads(l))
                except ValueError: pass
    return rows

def minutes(coins, since, now, stop):
    """{coin: finished 1-minute bars [t, o, h, l, c, v, takerbuy]}, fetched side by side; a coin that does not answer is left out this time"""
    from .flowlab import spot_sym
    end = int(now) // 60 * 60
    def one(c):
        out, s = [], int(since[c])
        while s < end and time.time() < stop:
            k = _json(DATA + "klines", symbol=spot_sym(c), interval="1m", startTime=s * 1000, endTime=end * 1000 - 1, limit=1000)
            if not k: break
            out += [[int(x[0]) // 1000, *map(float, x[1:6]), float(x[9])] for x in k]; s = out[-1][0] + 60
        return out
    res = {}
    with ThreadPoolExecutor(12) as ex:
        jobs = {c: ex.submit(one, c) for c in coins}
        for c, j in jobs.items():
            try: x = j.result()
            except Exception: continue
            if x: res[c] = np.array(x, float)
    return res

def quotes(coins):
    """{coin: (live futures middle price, half the spread as a fraction, spread too wide?, exchange symbol)}, one call to Bitget"""
    from . import feeds_new as F
    out = {}; want = set(coins)
    for x in F.bitget_rows(time.time() + 8):
        c, b, a = F._coin(x["symbol"][:-4]), F._f(x.get("bidPr")), F._f(x.get("askPr"))
        if x["symbol"].endswith("USDT") and c in want and b > 0 and a >= b: out[c] = ((a + b) / 2, (a - b) / (a + b), (a - b) / b > COARSE, x["symbol"])
    return out

def _patient(url, **q):
    """one second chance: up to 49 coins are asked in a row, close to the exchange's limit"""
    try: return _json(url, **q)
    except requests.RequestException: time.sleep(1.0); return _json(url, **q)

def futures_minutes(open_, now, stop):
    """{coin: finished 1-minute futures candles [t, o, h, l, c]} for the coins with open paper trades; a coin that does not answer is replayed next time"""
    end = int(now) // 60 * 60; need = {}
    for p in open_: need[p["coin"]] = (p["sym"], min(p["next"], need.get(p["coin"], ("", 1 << 40))[1]))
    def one(sym, s):
        out = []
        while s < end and time.time() < stop:
            e = min(end, s + 197 * 60); k = _patient("https://api.bitget.com/api/v2/mix/market/history-candles" if e < end - 7200 else "https://api.bitget.com/api/v2/mix/market/candles", symbol=sym, productType="USDT-FUTURES", granularity="1m", startTime=(s - 60) * 1000, endTime=e * 1000, limit=200)["data"]
            out += [[int(x[0]) // 1000, *map(float, x[1:5])] for x in k if s <= int(x[0]) // 1000 < e]; s = e
        return sorted(out)
    res = {}
    with ThreadPoolExecutor(5) as ex:
        jobs = {c: ex.submit(one, *v) for c, v in need.items()}
        for c, j in jobs.items():
            try: x = j.result()
            except Exception: continue
            if x: res[c] = np.array(x, float)
    return res

class Context:
    """the newer data the combo arms ask about. True / False, or None when an input is missing or old (then the arm does not trade)"""
    def __init__(self, now, buf):
        self.now, self.buf = now, buf; self.cache = {}; self.errors = {}
    def _once(self, name, fn):
        if name not in self.cache:
            try: self.cache[name] = fn()
            except Exception as e: self.cache[name] = None; self.errors[name] = type(e).__name__
        return self.cache[name]
    def _table(self, name): return self._once(name, lambda: pd.read_parquet(f"{C.STATE_DIR}/collect/{name}.parquet"))
    def premium_up(self):
        def f():
            from . import feeds_new as F
            end = int(self.now) // BAR * BAR - BAR; x = F._bars("BTC", end - 287 * BAR, end, time.time() + 12)
            p = {q["t"]: q["prem"] for q in x}; near = [v for t, v in p.items() if t > end - 6 * BAR]
            return None if len(p) < 200 or len(near) < 3 else bool(np.mean(near) > np.mean(list(p.values())))
        return self._once("premium", f)
    def skew_up(self):
        def f():
            d = self._table("deribit_opt"); d = d[(d.cur == "BTC") & d.rr25_7.notna()].sort_values("t"); a = d[d.t >= self.now - 4 * H]; b = d[(d.t <= self.now - 23 * H) & (d.t >= self.now - 30 * H)]
            return None if a.empty or b.empty else bool(a.rr25_7.iloc[-1] > b.rr25_7.iloc[-1])
        return self._once("skew", f)
    def gap_wider(self, coin):
        d = self._table("fund_disp")
        if d is None: return None
        d = d[d.coin == coin].sort_values("t"); a = d[d.t >= self.now - 4 * H]
        if a.empty: return None
        T = a.t.iloc[-1]; b = d[(d.t <= T - 5 * H) & (d.t >= T - 8 * H)]
        return None if b.empty else bool(a.disp.iloc[-1] > b.disp.iloc[-1])
    def basis(self, coin):
        d = self.buf; d = d[(d.coin == coin) & (d.t >= self.now - 900)] if len(d) else d
        if not len(d): return None
        v = d.sort_values("t").iloc[-1][[c for c in d.columns if c.startswith("bs_")]].dropna().astype(float)
        return float(np.median(v)) if len(v) >= 2 else None
    def oi_change(self, coin):
        d = self.buf; d = d[d.coin == coin].sort_values("t") if len(d) else d
        if not len(d) or d.t.iloc[-1] < self.now - 900: return None
        a = d.iloc[-1]; b = d[(d.t <= a.t - 50 * 60) & (d.t >= a.t - 80 * 60)]
        if b.empty: return None
        b = b.iloc[-1]; q = [c for c in d.columns if c.startswith("oi_") and np.isfinite(a[c]) and np.isfinite(b[c]) and b[c] > 0]      # the same exchanges at both times
        return float(sum(a[c] for c in q) / sum(b[c] for c in q) - 1) if len(q) >= 2 else None
    def dollar_down(self):
        def f():
            k = _json(DATA + "klines", symbol="EURUSDT", interval="5m", limit=14)[:-1]
            return bool(float(k[-1][4]) > float(k[-13][4])) if len(k) == 13 and self.now - int(k[-1][0]) / 1000 < 1200 else None
        return self._once("dollar", f)
    def check(self, combo, coin):
        if combo in I.ROUTES:
            from . import physics
            return physics.route_ok(combo, getattr(self, "tape", {}).get(coin))
        both = lambda a, b: None if a is None or b is None else a and b
        no = lambda a: None if a is None else not a
        if combo == "CBGAP": return both(self.premium_up(), self.gap_wider(coin))
        if combo == "SKEWUP": return self.skew_up()
        if combo == "CBSELL": return both(no(self.premium_up()), no(self.skew_up()))
        if combo in ("PERPLOW", "PERPHIGH"):
            b = self.basis(coin); return None if b is None else (b < 0 if combo == "PERPLOW" else b > 0)
        if combo in ("OIOUT_S", "OIOUT_L"):
            x = self.oi_change(coin); return None if x is None else x <= -0.02
        if combo == "DOLLAR": return self.dollar_down()
        raise KeyError(combo)

# ── trades ───────────────────────────────────────────────────────────────────────────────────────────
def enter(S, arm, order, now, quote, sig, regime, tape=None):
    cfg = ARMS[arm]; A = S["arms"][arm]; mine = [p for p in S["open"] if p["arm"] == arm]
    if A["status"] in ("retired", "archived") or any(p["coin"] == order["coin"] for p in mine): return None
    if len(mine) >= I.MAX_OPEN: A["skipped"] += 1; return None
    sh = SHAPES[cfg["shape"]]; sd = I.TRIGGERS[cfg["trigger"]]; mid, half, _, sym = quote; stp = float(np.clip(sh["k"] * sig, sh["lo"], sh["hi"])); first = int(now // 60 + 1) * 60
    p = {"arm": arm, "coin": order["coin"], "sym": sym, "sd": sd, "sid": order["sid"], "t": int(now), "entry": mid * (1 + sd * (half + DELAY)), "half": round(half, 6), "stop": round(stp, 5), "lock": -stp, "armed": False, "best": 0.0,
         "mae": 0.0, "mfe": 0.0, "tMae": 0, "next": first, "end": int(now) + sh["hold"], "mark": mid, "sig": round(float(sig), 5), "hs": [round(float(x), 3) if np.isfinite(x) else None for x in tape] if tape else None, "wx": (S.get("wx") or {}).get(order["coin"]), "regime": regime, "margin": {L: MARGIN * x["eq"] for L, x in A["lev"].items()}}
    S["open"].append(p); return p

def walk(p, M):
    """finished 1-minute bars after the entry; returns (exit price, time, how) or None"""
    sh = p.get("exit") or SHAPES[ARMS[p["arm"]]["shape"]]; sd, e = p["sd"], p["entry"]
    for x in M[np.searchsorted(M[:, 0], p["next"]):]:
        t = int(x[0]); o, h, l, c = map(float, x[1:5]); lo, hi = (l / e - 1, h / e - 1) if sd > 0 else (1 - h / e, 1 - l / e)
        if t >= p["end"]: return o, t, "time"
        if lo <= p["lock"] + 1e-12:
            lev = e * (1 + sd * p["lock"]); px = min(lev, o) if sd > 0 else max(lev, o); g = sd * (px / e - 1)
            if g < p["mae"]: p["mae"], p["tMae"] = g, t
            p["mfe"] = max(p["mfe"], sd * (o / e - 1)); return px, t + 60, "ratchet" if p["armed"] else "stop"
        if lo < p["mae"]: p["mae"], p["tMae"] = lo, t
        if hi >= sh["tp"] - 1e-12: p["mfe"] = max(p["mfe"], sh["tp"]); return e * (1 + sd * sh["tp"]), t + 60, "target"
        p["mfe"] = max(p["mfe"], hi); p["best"] = max(p["best"], hi); p["mark"] = c; p["next"] = t + 60
        if sh.get("ratchet") and (t + 60) % BAR == 0:
            if not p["armed"] and p["best"] >= (sh["armVol"] * p["sig"] if "armVol" in sh else sh.get("arm", I.ARM)) - 1e-12: p["armed"] = True; p["lock"] = sh.get("first", I.FIRST_LOCK)
            elif p["armed"]: p["lock"] = max(p["lock"], sh.get("keep", I.KEEP_FRAC) * p["best"], p["best"] - sh["trailVol"] * p["sig"] if "trailVol" in sh else -1.0)
        if t + 60 >= p["end"]: return c, t + 60, "time"
    return None

def close(S, p, px, t, how, fund):
    """books one trade on its arm: r = price move - fees - funding, as a fraction of the position"""
    A = S["arms"][p["arm"]]; sh = ARMS[p["arm"]]["shape"]; gross = p["sd"] * (px / p["entry"] - 1); out = C.FEE_MAKER if how == "target" else C.FEE_TAKER + p["half"] + DELAY
    f = p["sd"] * fund; r = gross - C.FEE_TAKER - out - f
    from . import impulse_fast as FR
    FR.booked(S, p, r)
    for L, x in A["lev"].items():
        x["eq"] += max(p["margin"][L] * int(L) * r, -p["margin"][L]); x["logg"] += float(np.log(max(1 + MARGIN * max(int(L) * r, -1), 1e-9)))
    A["n"] += 1; A["wins"] += int(r > 0); A["sumR"] += r; A["sumFund"] += f; A["sumGross"] += gross + p["half"] + DELAY       # gross = from the middle price, before every cost
    A["how"][how] = A["how"].get(how, 0) + 1; days = 1 if sh.startswith("MICRO") else 3; b = A["blocks"].setdefault(str(p["t"] // (days * DAY)), [0.0, 0]); b[0] += r; b[1] += 1
    w = p["t"] // WEEK
    if w not in A["weeks"]: A["weeks"].append(w)
    S["closed"].append({"arm": p["arm"], "coin": p["coin"], "side": "LONG" if p["sd"] > 0 else "SHORT", "sid": p["sid"], "t": p["t"], "entry": p["entry"], "exitT": int(t), "exit": float(px), "how": how, "r": round(r, 6), "gross": round(gross, 6),
                        "fund": round(f, 6), "half": p["half"], "stop": p["stop"], "mae": round(p["mae"], 5), "mfe": round(p["mfe"], 5), "minToMae": max(0, (p["tMae"] - p["t"]) // 60) if p["tMae"] else None, "regime": p["regime"], "hs": p.get("hs"), "wx": p.get("wx")})          # wx = the weather forecast at entry: [expected daily-size move over the next 8 h in %, next day against the last month]
    passage(S, p, sh, t, how)
    del S["closed"][:-KEEP_CLOSED]; S["open"].remove(p)

def tape_regime(hs):
    h = (hs or [None])[0]; return "not measured" if h is None else "trending" if h > 0.55 else "fading" if h < 0.45 else "between"

def passage(S, p, sh, t, how):
    """first-passage record per exit, side and Hurst regime: how often the target came first, against the driftless chance and the break-even rate. The same entry traded by several arms
    counts once; exits with a moving stop are left out (no single break-even; RUNFIX is their twin without one)"""
    if sh in I.MOVING or p.get("sig") is None: return
    key = f"{p['coin']}|{p['sd']}|{sh}|{p['t']}"; seen = S.setdefault("fptSeen", [])
    if key in seen: return
    seen.append(key); del seen[:-3000]; tp, st = SHAPES[sh]["tp"], p["stop"]; win = tp - C.FEE_TAKER - C.FEE_MAKER; loss = st + 2 * C.FEE_TAKER + p["half"] + DELAY
    x = S.setdefault("fpt", {}).setdefault(f"{sh}|{'LONG' if p['sd'] > 0 else 'SHORT'}|{tape_regime(p.get('hs'))}", {"n": 0, "hit": 0, "stop": 0, "walk": 0.0, "be": 0.0, "min": 0.0, "minWalk": 0.0})
    x["n"] += 1; x["hit"] += how == "target"; x["stop"] += how == "stop"; x["walk"] += st / (st + tp); x["be"] += loss / (win + loss); x["min"] += (t - p["t"]) / 60; x["minWalk"] += min(60 * tp * st / max(p["sig"], 1e-5) ** 2, SHAPES[sh]["hold"] / 60)

def mark(S):
    """equity with the open trades at the last price, and the deepest fall from the peak"""
    un = {}
    for p in S["open"]:
        r = p["sd"] * (p["mark"] / p["entry"] - 1) - C.FEE_TAKER * 2 - p["half"] - DELAY
        for L in p["margin"]: un[p["arm"], L] = un.get((p["arm"], L), 0.0) + max(p["margin"][L] * int(L) * r, -p["margin"][L])
    for a, A in S["arms"].items():
        for L, x in A["lev"].items(): x["mtm"] = x["eq"] + un.get((a, L), 0.0); x["peak"] = max(x["peak"], x["mtm"]); x["dd"] = max(x["dd"], 1 - x["mtm"] / x["peak"])

# ── one run ──────────────────────────────────────────────────────────────────────────────────────────
def signals(S, K, liq, book, upto, now):
    """new orders of every variant; each has the bar's close time te"""
    out = []; feats = {}
    for v, cfg in I.VARIANTS.items():
        if cfg["n"] not in feats: feats[cfg["n"]] = I.features(K, liq, book, upto, cfg["n"])
        out += [{**o, "variant": v} for o in I.scan(feats[cfg["n"]], K, S["sig"].setdefault(v, {}), S["born"], xmin=cfg["xmin"])]
    S["near"] = _near(feats.get(I.N6)); return out

def _near(M):
    """the coins closest to firing now (for the page)"""
    if M is None: return []
    out = []
    for i, c in enumerate(M["coins"]):
        for s, x, q, sh in (("shorts", "xS", "S6", "shareS"), ("longs", "xL", "L6", "shareL")):
            v, d, w = float(M[x][-1, i]), float(M[q][-1, i]), float(M[sh][-1, i])
            if np.isfinite(v) and d >= 1000: out.append({"coin": c, "who": s, "x": round(v, 1), "usd": round(d), "share": round(w, 2)})
    return sorted(out, key=lambda z: -z["x"])[:6]

def handle(S, orders, now, quote_of, ctx, sig_of, regime):
    """write every order down and enter the arms it belongs to. When more signals fire at once than an account has room for, the strongest burst goes first; signals without a burst size go in an
    order drawn from coin + time (always the same for the same signal, no favourites)"""
    from . import impulse_fast as FR
    n = 0
    for o in sorted(orders, key=lambda o: (o["te"], -(o["m"].get("x") or 0), zlib.crc32(f"{o['coin']}{o['te']}".encode()))):
        late = now - o["te"]; S["seq"] += 1; o["sid"] = S["seq"]; row = {"sid": o["sid"], "t": o["te"], "seen": int(now), "coin": o["coin"], "trigger": o["trigger"], "variant": o["variant"], "m": o["m"], "entered": 0}
        q = quote_of.get(o["coin"]); sig = sig_of(o["coin"])
        if late > o.get("fresh", FRESH): row["why"] = f"missed: seen {late / 60:.0f} min late"; S["missed"] += 1
        elif not q: row["why"] = "no live price"
        elif q[2]: row["why"] = "spread too wide"
        elif sig is None: row["why"] = "not enough price history"
        else:
            row["px"] = q[0]; row["lag"] = int(late); ok = {}; FR.follow(S, o, now, quote_of, sig_of)       # the fast reader's shadow trades: beside the accounts, never in them
            for a, cfg in ARMS.items():
                if cfg["trigger"] != o["trigger"] or cfg["variant"] != o["variant"]: continue
                k = cfg["combo"]
                if k and k not in ok: ok[k] = ctx.check(k, o["coin"])
                if k and ok[k] is None: S["arms"][a]["noInput"] += 1
                if (not k or ok[k]) and enter(S, a, o, now, q, sig, regime, getattr(ctx, "tape", {}).get(o["coin"])): row["entered"] += 1
            if not row["entered"]: row["why"] = "closed after week 1: written down only" if o["trigger"] in I.DEAD_TRIGGERS else "no room: its accounts already hold 3 trades or this coin"
            row["combos"] = {k: v for k, v in ok.items()}; n += row["entered"]
        S["signals"].append(row)
    del S["signals"][:-400]
    return n

def settle(S, M, F, now):
    from .calmtrend import paid
    for p in list(S["open"]):
        m = M.get(p["coin"])
        x = walk(p, m) if m is not None else None
        if x is None and now - p["end"] > 6 * H: x = (p["mark"], p["next"], "time, no data")
        if x: close(S, p, *x, paid(F, p["coin"], p["t"] + 1, x[1]))

def run(now=None, log=print):
    from . import flowlab as FL, feeds_new as FN, impulse_auto as AU, impulse_fast as FR
    from .calmtrend import funding
    t0 = time.time(); now = now or t0; stop = t0 + 100; S = prepare(load_state(), now); close_dead(S, now); err = {}
    coins = [c for c in FL.scan_coins()]; clock = int(now) // BAR * BAR
    # prices: the hourly run's 48 hours of 5-minute bars, then live 1-minute bars up to now
    buf = pd.read_parquet(f"{C.STATE_DIR}/collect/rec5m_buf.parquet"); last = (buf.groupby("coin").t.max() + BAR).to_dict(); Z = FR.prepare(S, now); FM = futures_minutes(S["open"] + Z["probes"], now, t0 + 45)
    coins = [c for c in coins if c in last]; M = minutes(coins, {c: max(last[c], clock - 3 * DAY) for c in coins}, now, stop); K = {}
    for c in coins:
        g = buf[buf.coin == c]; parts = [g[["t", "o", "h", "l", "c", "v", "tb"]]] + ([FL.kl_5m(M[c].tolist())] if c in M else [])
        d = pd.concat(parts).drop_duplicates("t", keep="last").sort_values("t"); K[c] = {q: d[q].to_numpy("int64" if q == "t" else "float64") for q in d.columns}
    settle(S, FM, funding(), now); FR.replay(S, FM, now, walk)
    # the exchanges' open interest and basis, kept 26 hours here and moved to the permanent tables by the hourly run
    bp = os.path.join(DIR(), "venue_buf.parquet")
    try: vb = pd.read_parquet(bp)
    except Exception: vb = pd.DataFrame()
    snap, vi = FN.venue_snapshot(now, time.time() + 12, coins); vb = pd.concat([x for x in (vb, snap) if len(x)]) if len(vb) or len(snap) else vb
    if len(vb): vb = vb.drop_duplicates(["coin", "t"], keep="last"); vb = vb[vb.t >= now - KEEP_BUF].sort_values(["coin", "t"]).reset_index(drop=True); os.makedirs(DIR(), exist_ok=True); vb.to_parquet(bp, index=False)
    # signals: only bars the recorder has finished writing
    orders = []; beat = None; tape = {}
    try:
        liq = pd.read_parquet(f"{C.STATE_DIR}/collect/rec5m_liq.parquet"); liq = liq[liq.t >= now - 12 * DAY]; since = int(liq.t.max())
        dep = pd.DataFrame(server_rows("depth", now - 40 * 60, now)); beat = int(dep.t.max()); fresh = FL.agg_server("liq", server_rows("liq", since, now))
        if len(fresh): liq = pd.concat([liq, fresh]).drop_duplicates(["coin", "t"], keep="last")
        upto = min(clock - BAR, (beat + 60) // BAR * BAR - BAR); book = FL.agg_server("book", dep.to_dict("records"))
        orders = signals(S, K, liq[liq.t <= upto], book[book.t <= upto], upto, now); S["lastBar"] = upto
        try:                                                    # rm/gen2.py: generation 2, forward from its registration on Dec 30
            from . import gen2 as G2
            orders += G2.orders(K, liq[liq.t <= upto], book[book.t <= upto], upto, S.setdefault("gen2", {}), S.setdefault("gen2Born", int(now)), vb)
        except Exception as e: err["gen2"] = f"{type(e).__name__}: {str(e)[:100]}"
        try:                                                    # rm/physics.py: a fault there never stops the first engine
            from . import physics as PH
            M_ = PH.measure(K, liq, dep, vb, upto); tape = PH.router(M_); orders += PH.orders(M_, S.setdefault("phys", {}), S.setdefault("physBorn", int(now)), now, FRESH)
        except Exception as e: err["physics"] = f"{type(e).__name__}: {str(e)[:100]}"
    except Exception as e: err["recorder"] = f"{type(e).__name__}: {str(e)[:100]}"
    # calls handed over by the hourly run (chair gate) and today's market state
    regime = "unknown"
    try:
        x = json.load(open(f"{C.STATE_DIR}/collect/impulse_in.json")); regime = x.get("regime") or "unknown"; wx = x.get("weather") or {}; S["wx"] = wx.get("coins") or {} if now - (wx.get("at") or 0) < 4 * H else {}
        for c in x.get("calls") or []:
            key = f"{c['coin']}|{c['side']}|{c['t']}"
            if key in S["calls"]: continue
            S["calls"].append(key); orders.append({"trigger": "CHAIR_" + c["side"].upper(), "variant": "BASE", "coin": c["coin"], "te": int(x["at"]), "fresh": 45 * 60, "m": {"why": str(c.get("why") or "")[:120]}})
        del S["calls"][:-2000]
    except FileNotFoundError: pass
    except Exception as e: err["hand-over"] = type(e).__name__
    ctx = Context(now, vb); ctx.tape = tape; entered = 0
    if orders:
        q = {}
        try: q = quotes(coins)
        except Exception as e: err["quotes"] = type(e).__name__
        def sig_of(c):
            k = K.get(c); return I.vol_at(k, int(k["t"][-1])) if k is not None and len(k["t"]) and k["t"][-1] >= now - 1800 else None
        entered = handle(S, orders, time.time() if now == t0 else now, q, ctx, sig_of, regime)
    mark(S); FR.update(S, now, log=log); AU.referee(S, now, log=log)
    if ctx.errors: err["combo inputs"] = ctx.errors
    S["tape"] = {k: sum(tape_regime(x) == k for x in tape.values()) for k in ("trending", "between", "fading", "not measured")}; S.update(at=int(now), beat=beat, errors=err, venues=vi, regime=regime, priced=len(M), secs=round(time.time() - t0, 1), runs=(S.get("runs") or 0) + 1); S["ats"] = ((S.get("ats") or []) + [int(now)])[-300:]
    save_state(S); json.dump(AU.view(S), open(os.path.join(DIR(), "live.json"), "w"), separators=(",", ":"))
    log(f"impulse live: bar {time.strftime('%H:%M', time.gmtime(S.get('lastBar') or 0))}, {len(orders)} signals, {entered} paper entries, {len(S['open'])} open, {len(S['closed'])} closed kept, {len(M)} coins priced, exchanges {vi}, errors {err or 'none'}, {S['secs']} s")
    return S

if __name__ == "__main__": run(); sys.exit(0)
