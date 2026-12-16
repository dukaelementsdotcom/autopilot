"""FLOW LAB (owner, Dec 10: "build something that identifies when the data collected is enough and uses it ... the bot should be
independent"). Short-horizon trend and order-flow rules that start testing themselves once their data is long enough, and start
paper trading themselves once they pass. Nobody has to press anything.

1. COLLECT (every hourly run): 5-minute bars for a fixed list of liquid coins.
     kl    Binance 1-minute candles incl. AGGRESSIVE (taker) buy volume -> 5-minute open/high/low/close, volume, taker-buy volume
     book  the own server's minute order book -> 5-minute average imbalance near the price
     liq   the own server's minute liquidations -> 5-minute long / short liquidated
     prem  the own server's minute funding feed -> 5-minute premium of the futures price over the index (basis points)
   Kept for 120 days (the server keeps 120). Missing history is back-filled a little each run.
2. READY: a source is ready when at least MIN_COINS coins have MIN_DAYS complete days (80%+ of a day's 288 bars).
3. TEST (when a source becomes ready, then weekly): a battery of rule families WRITTEN DOWN IN ADVANCE (BATTERY below), each with a
   small fixed grid. For every family: the setting is chosen on the OLDER two thirds of the days only, then judged ONCE on the newest
   third, after costs (0.15% round trip for BTC/ETH, 0.25% for the others), entering at the NEXT 5-minute bar (the fast lane's pace).
   PASS only if on the unseen third: 40+ trades, average after costs > 0, the day-bootstrapped lower bound > 0 at 5% split over the
   families tested (several tries must not produce a lucky pass), and positive in each of its three time slices.
4. PROMOTE: a passed family gets a paper account (start $500, one trade per coin at a time, position = the account) and the fast lane
   trades it with live 1-minute data. RETIRE: after 40 live trades with an average below zero, it stops by itself.
Nothing here touches the real account or the Arbiter: a lab rule has to win the normal race first.
"""
import os, json, time, datetime as dt
import numpy as np, pandas as pd, requests
from . import config as C

H, STEP, DAY = 3600, 300, 86400
BARS_DAY = DAY // STEP
COINS = ("BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "ADA", "LINK", "AVAX", "SUI", "LTC", "TRX")
MIN_DAYS, MIN_COINS, KEEP_DAYS = 30, 8, 120
COST = {"BTC": 0.0015, "ETH": 0.0015}; COST_OTHER = 0.0025
KL_PAGES_PER_RUN = 240                 # Binance 1-minute pages (1000 minutes each) per run: the back-fill finishes in a few runs
SERVER_DAYS_PER_RUN = 6                # server day-files per kind per run
RETEST_DAYS = 7
S = requests.Session()
KEEP = lambda name: f"{C.STATE_DIR}/collect/{name}"
cost_of = lambda coin: COST.get(coin, COST_OTHER)

# ── 1. collect ───────────────────────────────────────────────────────────────────────────────────────
def _load(kind):
    p = KEEP(f"rec5m_{kind}.parquet")
    try: return pd.read_parquet(p)
    except Exception: return pd.DataFrame()

def _store(kind, new, now):
    p0 = KEEP(f"rec5m_{kind}.parquet")
    if os.path.exists(p0):
        old = pd.read_parquet(p0)                     # an unreadable file raises: it is never silently replaced by the new rows alone
    else: old = pd.DataFrame()
    df = pd.concat([old, new]) if len(old) else new
    if not len(df): return 0
    df = df.drop_duplicates(["coin", "t"], keep="last")
    for c in df.columns:
        if c not in ("coin", "t") and df[c].dtype.kind == "f": df[c] = df[c].astype("float32")         # half the size on the state branch
    df["t"] = df.t.astype("int64"); df = df[df.t >= now - KEEP_DAYS * DAY].sort_values(["coin", "t"]).reset_index(drop=True)
    os.makedirs(KEEP(""), exist_ok=True); p = KEEP(f"rec5m_{kind}.parquet"); df.to_parquet(p + ".tmp", index=False); os.replace(p + ".tmp", p)
    return len(new)

def kl_5m(rows):
    """1-minute candles [t, o, h, l, c, v, takerbuy] -> closed 5-minute bars"""
    if not len(rows): return pd.DataFrame(columns=["t", "o", "h", "l", "c", "v", "tb"])
    a = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c", "v", "tb"]); a["b"] = a.t // STEP * STEP
    g = a.groupby("b").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum"), tb=("tb", "sum"), n=("t", "size")).reset_index()
    g = g[g.n == 5].drop(columns="n").rename(columns={"b": "t"})            # only complete bars
    return g

def spot_sym(coin): return (coin[4:] if coin.startswith("1000") else coin) + "USDT"

FETCH = {"deadline": None, "fails": 0}            # one run's Binance budget (review, Dec 11): a hanging API never holds the hourly run

def _klines(coin, start, end, pages):
    out = []; s = int(start); used = 0
    if FETCH["deadline"] and (time.time() > FETCH["deadline"] or FETCH["fails"] >= 3): return out, 0
    while s < end and used < pages:
        try:
            k = S.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": spot_sym(coin), "interval": "1m", "startTime": s * 1000, "endTime": int(end) * 1000 - 1, "limit": 1000}, timeout=20).json()
        except Exception: FETCH["fails"] += 1; used += 1; break
        used += 1
        if not isinstance(k, list) or not k: break
        out += [[int(x[0]) // 1000, float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5]), float(x[9])] for x in k]
        s = out[-1][0] + 60
    return out, used

def collect_kl(now, log=print, pages=KL_PAGES_PER_RUN):
    FETCH.update(deadline=time.time() + 120, fails=0)
    try: return _collect_kl(now, log, pages)
    finally: FETCH.update(deadline=None, fails=0)

def _collect_kl(now, log=print, pages=KL_PAGES_PER_RUN):
    old = _load("kl"); last = old.groupby("coin").t.max().to_dict() if len(old) else {}; new = []; used = 0
    end = int(now) // STEP * STEP                                            # up to the last closed 5-minute bar
    for coin in COINS:
        start = max(int(last.get(coin, 0)) + STEP, end - KEEP_DAYS * DAY)
        if start >= end or used >= pages: continue
        rows, u = _klines(coin, start, end, pages - used); used += u
        g = kl_5m(rows); g["coin"] = coin; new.append(g)
    n = _store("kl", pd.concat(new) if new else pd.DataFrame(), now) if new else 0
    return {"bars": n, "pages": used}

def agg_server(kind, rows):
    """the own server's minute rows -> 5-minute bars for COINS"""
    df = pd.DataFrame(rows)
    if not len(df) or "c" not in df: return pd.DataFrame()
    df = df[df.c.isin(set(COINS) | set(scan_coins()))].copy()             # Dec 11: every coin the Arbiter scans (the bridge needs them all)
    if not len(df): return pd.DataFrame()
    df["t5"] = (df.t // STEP * STEP).astype("int64")
    if kind == "book":
        for c in ("b1", "a1"): df[c] = pd.to_numeric(df.get(c), errors="coerce")
        df["imb"] = (df.b1 - df.a1) / (df.b1 + df.a1).replace(0, np.nan)
        g = df.groupby(["c", "t5"]).agg(imb=("imb", "mean")).reset_index()
    elif kind == "liq":
        for c in ("long", "short"): df[c] = pd.to_numeric(df.get(c), errors="coerce").fillna(0)
        g = df.groupby(["c", "t5"]).agg(liqL=("long", "sum"), liqS=("short", "sum")).reset_index()
    else:
        for c in ("mark", "index"): df[c] = pd.to_numeric(df.get(c), errors="coerce")
        df["prem"] = (df["mark"] / df["index"] - 1) * 1e4
        g = df.groupby(["c", "t5"]).agg(prem=("prem", "last")).reset_index()
    return g.rename(columns={"c": "coin", "t5": "t"})

SERVER_KINDS = {"book": "depth", "liq": "liq", "prem": "funding"}

def _srvfill():
    try: return json.load(open(KEEP("rec5m_srvfill.json")))
    except Exception: return {}

def _srvfill_set(kind, v):
    d = _srvfill(); d[kind] = v if v else ""                     # "" = done (a later new coin starts a new pass only when the key is missing)
    os.makedirs(KEEP(""), exist_ok=True)
    with open(KEEP("rec5m_srvfill.json"), "w") as fh: json.dump(d, fh)
SERVER_START = dt.date(2026, 11, 9)                                         # the recorder's first day

def collect_server(now, log=print, days_per_run=SERVER_DAYS_PER_RUN):
    from .collect import _rec_get
    url = os.environ.get("RM_OWN_RELAY", ""); key = os.environ.get("RM_RELAY_KEY", "")
    if not url or not key: return {"skipped": "no own server configured"}
    base = url.split("/api/")[0]; out = {}; today = dt.datetime.utcfromtimestamp(now).date()
    for kind, skind in SERVER_KINDS.items():
        try:
            old = _load(kind); last = int(old.t.max()) if len(old) else 0
            fill = _srvfill().get(kind)
            if fill is None and len(old) and not set(scan_coins()) <= set(old.coin): fill = SERVER_START.isoformat()    # new coins: one re-fill pass
            if fill:
                d0 = max(dt.date.fromisoformat(fill), today - dt.timedelta(days=KEEP_DAYS - 1))
                days = [d0 + dt.timedelta(days=i) for i in range((today - d0).days + 1)][:days_per_run]; new = []
                for d in days:
                    r = _rec_get(base + "/rec/get", {"day": d.isoformat(), "kind": skind, "since": 0}, key)
                    if r.status_code != 200 or not r.text.strip(): continue
                    rows = []
                    for l in r.text.splitlines():
                        try: rows.append(json.loads(l))
                        except Exception: pass
                    g = agg_server(kind, rows)
                    if len(g): new.append(g[g.t + STEP <= int(now) // STEP * STEP])
                out[kind] = _store(kind, pd.concat(new), now) if new else 0
                nxt = days[-1] + dt.timedelta(days=1) if days else today + dt.timedelta(days=1)
                _srvfill_set(kind, None if nxt > today else nxt.isoformat()); continue
            first = max(SERVER_START, today - dt.timedelta(days=KEEP_DAYS - 1), dt.datetime.utcfromtimestamp(last).date() if last else SERVER_START)
            days = [first + dt.timedelta(days=i) for i in range((today - first).days + 1)][:days_per_run]
            new = []
            for d in days:
                r = _rec_get(base + "/rec/get", {"day": d.isoformat(), "kind": skind, "since": last}, key)
                if r.status_code != 200 or not r.text.strip(): continue
                rows = []
                for l in r.text.splitlines():
                    try: rows.append(json.loads(l))
                    except Exception: pass
                g = agg_server(kind, rows)
                if len(g): new.append(g)
            closed = int(now) // STEP * STEP
            if new:
                g = pd.concat(new); g = g[g.t + STEP <= closed]                        # only closed bars
                out[kind] = _store(kind, g, now)
            else: out[kind] = 0
        except Exception as e: out[kind] = {"error": f"{type(e).__name__}: {str(e)[:100]}"}
    return out

def collect(R, log=print, now=None):
    now = int(now or time.time()); L = R.setdefault("flowlab", {})
    out = {"kl": collect_kl(now, log)}; out.update(collect_server(now, log))
    try: out["readings"] = collect_readings(now, log)
    except Exception as e: out["readings"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
    L["collected"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)), **{k: v for k, v in out.items()}}
    L["ready"] = readiness(now)
    rd = out.get("readings") or {}
    if "read" in L["ready"] and (not isinstance(rd, dict) or rd.get("error") or rd.get("behind", 1) > 0):          # every coin caught up first
        L["ready"]["read"]["ready"] = False; L["ready"]["read"]["need"] += f"; back-fill still running ({rd.get('behind', '?')} coins behind)"
    log(f"flow lab: collected {out}; ready: { {k: v['ready'] for k, v in L['ready'].items()} }")
    return out

# ── 1b. hourly readings for EVERY coin the Arbiter scans (Dec 11, owner: widen the lab; the bridge's evidence) ────────────────────
# Only what the bridge reads is kept: at each hour's open t, the readings of the 5-minute bar that closed at t. A 2-day buffer of
# 5-minute bars per coin carries the rolling windows from run to run, so the numbers are the same as frame() over the full history.
DEAD = set(C.DEAD)                                                # kept in the research panel for crash history only; not traded
READ_COLS = ("z3", "z6", "z12", "flc6")
BUF_DAYS = 2
READ_PAGES_PER_RUN = 500                # ~110 s a run; all coins back-filled in ~18 hourly runs

def scan_coins():
    return [c for c in C.COINS if c not in DEAD]

def hourly_readings(coin, bars, new_from):
    """readings at every hour t whose closing bar (t - 5 min) is new (bar start >= new_from)"""
    f = frame(coin, bars.assign(coin=coin))
    if not len(f): return pd.DataFrame()
    f = _with_derived(f); t_close = f.index.values + STEP
    keep = (t_close % H == 0) & (f.index.values >= new_from)
    r = f.loc[keep, list(READ_COLS)].copy(); r.insert(0, "t", t_close[keep].astype("int64")); r.insert(0, "coin", coin)
    return r.reset_index(drop=True)

READ_SECONDS = 150                                 # at most this long fetching per run

def _nospot():
    try: return json.load(open(KEEP("rec5m_nospot.json")))
    except Exception: return {}

def collect_readings(now, log=print, pages=READ_PAGES_PER_RUN, coins=None, seconds=READ_SECONDS):
    end = int(now) // STEP * STEP; buf = _load("buf"); bufs = []; reads = []; used = 0; behind = []; ns = _nospot(); ns0 = dict(ns)
    FETCH.update(deadline=time.time() + seconds, fails=0)
    try:
        for coin in coins or scan_coins():
            b = buf[buf.coin == coin].drop(columns="coin") if len(buf) else pd.DataFrame()
            if not len(b) and now - ns.get(coin, 0) < 7 * DAY: continue          # no spot market (KAS, TON): retried weekly
            start = int(b.t.max()) + STEP if len(b) else end - KEEP_DAYS * DAY
            if start < end and used < pages:
                rows, u = _klines(coin, start, end, pages - used); used += u
                if not rows and not len(b) and u and FETCH["fails"] == 0: ns[coin] = int(now)
                g = kl_5m(rows)
                if len(g):
                    b = pd.concat([b, g]) if len(b) else g
                    b = b.drop_duplicates("t", keep="last").sort_values("t").astype({"t": "int64", **{c: "float64" for c in ("o", "h", "l", "c", "v", "tb")}})
                    reads.append(hourly_readings(coin, b, start))
            if (len(b) and int(b.t.max()) + STEP < end - H) or (not len(b) and coin not in ns): behind.append(coin)
            if len(b): bufs.append(b[b.t >= int(b.t.max()) - BUF_DAYS * DAY].assign(coin=coin))
    finally: FETCH.update(deadline=None, fails=0)
    n = _store("read", pd.concat(reads), now) if reads and any(len(r) for r in reads) else 0      # readings first: if this fails, the buffer
    if bufs: _store_all("buf", pd.concat(bufs))                                                   # does not move on and they are recomputed
    if ns != ns0:
        os.makedirs(KEEP(""), exist_ok=True)
        with open(KEEP("rec5m_nospot.json"), "w") as fh: json.dump(ns, fh)
    return {"hours": n, "pages": used, "behind": len(behind), "behindCoins": behind[:12], "noSpot": sorted(ns)}

def _store_all(kind, df):
    """replace the whole file (the buffer is rebuilt every run)"""
    for c in df.columns:
        if c not in ("coin", "t") and df[c].dtype.kind == "f": df[c] = df[c].astype("float32")
    df = df.astype({"t": "int64"}); os.makedirs(KEEP(""), exist_ok=True); p = KEEP(f"rec5m_{kind}.parquet")
    df.reset_index(drop=True).to_parquet(p + ".tmp", index=False); os.replace(p + ".tmp", p)

def reading_frames(read=None, book=None, prem=None, cols=None):
    """per coin: a frame indexed like frame() (bar start = t - 5 min) holding the bridge's readings. cols: only these (live use)"""
    want = set(cols) if cols else set(READ_COLS) | {"imbz", "premz"}
    read = _load("read") if read is None else read
    if not len(read): return {}
    need_srv = {"imbz": ("book", "imb"), "premz": ("prem", "prem")}
    srv = {}
    for name, (kind, col) in need_srv.items():
        if name in want or (name == "premz" and "premn" in want):
            src = (_load(kind) if (book if kind == "book" else prem) is None else (book if kind == "book" else prem))
            srv[name] = {c: g.set_index("t")[col].astype(float) for c, g in src.groupby("coin")} if len(src) else {}
    out = {}; rc = [c for c in READ_COLS if c in want]
    for coin, r in read.groupby("coin"):
        f = pd.DataFrame({c: r[c].values.astype(float) for c in rc}, index=(r.t.values - STEP).astype("int64"))
        for name, per in srv.items():
            sv = per.get(coin)
            if sv is None or not len(sv): continue
            idx = np.arange(sv.index.min(), sv.index.max() + STEP, STEP); sv = sv.reindex(idx)
            wk = 7 * BARS_DAY; z = (sv - sv.rolling(wk, min_periods=BARS_DAY).mean().shift(1)) / sv.rolling(wk, min_periods=BARS_DAY).std().shift(1)
            f[name] = z.reindex(f.index).values
        out[coin] = _with_derived(f)
    return out

# ── 2. ready ─────────────────────────────────────────────────────────────────────────────────────────
def readiness(now=None, frames=None):
    out = {}
    for kind in ("kl", "book", "liq", "prem", "read"):
        df = (frames or {}).get(kind) if frames else _load(kind)
        if df is None or not len(df): out[kind] = {"ready": False, "coins": 0, "days": 0, "need": f"{MIN_DAYS} complete days for {MIN_COINS} coins"}; continue
        if kind == "read": df = df[np.isfinite(df.z3.astype(float))]                 # an hour with no usable reading does not count
        d = df.assign(day=df.t // DAY).groupby(["coin", "day"]).size()
        if kind == "liq":                                                            # rows exist only when something was liquidated: a coin-day counts
            klf = (frames or {}).get("kl") if frames else _load("kl")                # when its 5-minute kline day is complete (frame() zero-fills the rest)
            if klf is None or not len(klf): d = d.iloc[0:0]
            else:                                                                    # and the coin has liquidation rows on or before that day
                kd = klf.assign(day=klf.t // DAY).groupby(["coin", "day"]).size(); kd = kd[kd >= 0.8 * BARS_DAY]
                first = df.groupby("coin").t.min() // DAY
                keep = [(c, dy) for c, dy in kd.index if c in first.index and dy >= first[c]]
                d = pd.Series(BARS_DAY, index=pd.MultiIndex.from_tuples(keep, names=["coin", "day"]), dtype="int64") if keep else d.iloc[0:0]
        full = d[d >= 0.8 * (24 if kind == "read" else BARS_DAY)].groupby(level=0).size()      # readings: one per hour
        ok = int((full >= MIN_DAYS).sum()); best = int(full.sort_values(ascending=False).iloc[min(MIN_COINS, len(full)) - 1]) if len(full) else 0
        out[kind] = {"ready": ok >= MIN_COINS, "coins": ok, "days": best, "need": f"{MIN_DAYS} complete days for {MIN_COINS} coins"}
    return out

# ── 3. test ──────────────────────────────────────────────────────────────────────────────────────────
def frame(coin, kl, book=None, liq=None, prem=None):
    """one coin's 5-minute frame with every feature, using only what was known at each bar's close"""
    f = kl[kl.coin == coin].sort_values("t").set_index("t")[["o", "h", "l", "c", "v", "tb"]].copy()
    if not len(f): return f
    idx = np.arange(f.index.min(), f.index.max() + STEP, STEP); f = f.reindex(idx)
    lr = np.log(f.c).diff(); f["sd"] = lr.rolling(BARS_DAY, min_periods=BARS_DAY // 2).std().shift(1)      # normal 5-minute move (the day before)
    f["vbar"] = f.v.rolling(BARS_DAY, min_periods=BARS_DAY // 2).mean().shift(1)
    for N in (3, 6, 12):
        f[f"z{N}"] = np.log(f.c / f.c.shift(N)) / (f.sd * np.sqrt(N))
        vs = f.v.rolling(N).sum(); f[f"vr{N}"] = vs / (N * f.vbar); f[f"fl{N}"] = f.tb.rolling(N).sum() / vs.replace(0, np.nan)
    wk = 7 * BARS_DAY
    for name, src, col in (("imbz", book, "imb"), ("premz", prem, "prem")):
        if src is not None and len(src):
            s = src[src.coin == coin].set_index("t")[col].reindex(idx)
            f[name] = (s - s.rolling(wk, min_periods=BARS_DAY).mean().shift(1)) / s.rolling(wk, min_periods=BARS_DAY).std().shift(1)
    if liq is not None and len(liq):
        q = liq[liq.coin == coin].set_index("t")[["liqL", "liqS"]].reindex(idx).fillna(0)
        for side in ("liqL", "liqS"):
            f[side + "b"] = q[side].rolling(3).sum() / (3 * q[side].rolling(wk, min_periods=BARS_DAY).mean().shift(1)).replace(0, np.nan)
    return f

# the battery, written down in advance (owner, Dec 10). Each family: its data, its grid, its rule. Exits: hold 12 bars (1 h),
# hold 48 bars (4 h), or a trailing stop 2x the normal hourly move (at most 24 h).
EXITS = (("hold", 12), ("hold", 48), ("trail", 288))
BATTERY = {
    "ignition": {"needs": ("kl",), "what": "a sudden move (z x the normal move) with a volume surge and aggressive flow agreeing: follow it",
                 "grid": [{"N": N, "z": z, "f": f} for N in (3, 6, 12) for z in (3, 4, 5) for f in (0.05, 0.10)]},
    "book":     {"needs": ("kl", "book"), "what": "the order book far more lopsided than usual (imbalance z): trade in the heavy side's direction",
                 "grid": [{"z": z} for z in (2.0, 3.0)]},
    "liq-fade": {"needs": ("kl", "liq"), "what": "a liquidation burst (k x the usual 15 minutes): trade against the forced selling / buying",
                 "grid": [{"k": k} for k in (5, 10)]},
    "liq-follow": {"needs": ("kl", "liq"), "what": "a liquidation burst: trade with it (a cascade)",
                 "grid": [{"k": k} for k in (5, 10)]},
    "prem-fade": {"needs": ("kl", "prem"), "what": "futures far above / below the index (premium z): trade against the stretch",
                 "grid": [{"z": z} for z in (2.5, 3.5)]},
}

def signal(family, f, p):
    """+1 long / -1 short / 0 at each bar close"""
    s = np.zeros(len(f))
    if family == "ignition":
        N = p["N"]; z, vr, fl = f[f"z{N}"].values, f[f"vr{N}"].values, f[f"fl{N}"].values
        s[(z >= p["z"]) & (vr >= 2) & (fl >= 0.5 + p["f"])] = 1; s[(z <= -p["z"]) & (vr >= 2) & (fl <= 0.5 - p["f"])] = -1
    elif family == "book" and "imbz" in f:
        z = f.imbz.values; s[z >= p["z"]] = 1; s[z <= -p["z"]] = -1
    elif family in ("liq-fade", "liq-follow") and "liqLb" in f:
        L_, S_ = f.liqLb.values, f.liqSb.values; long_burst = L_ >= p["k"]; short_burst = S_ >= p["k"]
        d = 1 if family == "liq-fade" else -1                                    # longs liquidated = forced selling: fade it -> long
        s[long_burst & ~short_burst] = d; s[short_burst & ~long_burst] = -d
    elif family == "prem-fade" and "premz" in f:
        z = f.premz.values; s[z >= p["z"]] = -1; s[z <= -p["z"]] = 1
    return np.nan_to_num(s)

def simulate(f, sig, exit_, cost, lo=None, hi=None):
    """enter at the NEXT bar's open; one trade at a time; returns [(entry time, net return)]"""
    o, h, l, c, sd = f.o.values, f.h.values, f.l.values, f.c.values, f.sd.values; t = f.index.values
    kind, K = exit_; out = []; i = 0; n = len(f)
    lo = lo if lo is not None else t[0]; hi = hi if hi is not None else t[-1] + 1
    while i < n - 2:
        if sig[i] == 0 or not (lo <= t[i] < hi) or not np.isfinite(o[i + 1]) or not np.isfinite(sd[i]): i += 1; continue
        d = int(sig[i]); e = o[i + 1]; j_end = min(n - 1, i + K); x = None; j = i + 1
        if kind == "hold":
            x = c[j_end] if np.isfinite(c[j_end]) else None; j = j_end
        else:
            dist = max(0.004, 2 * sd[i] * np.sqrt(12)); best = e
            for j in range(i + 1, j_end + 1):
                if not np.isfinite(l[j]): continue
                stop = best * (1 - d * dist)
                if (d > 0 and l[j] <= stop) or (d < 0 and h[j] >= stop):
                    x = min(o[j], stop) if d > 0 else max(o[j], stop); break           # a gap fills at the open
                best = max(best, h[j]) if d > 0 else min(best, l[j])
            if x is None: x = c[j_end] if np.isfinite(c[j_end]) else None; j = j_end
        if x is not None and t[i] + STEP < hi: out.append((int(t[i]), d * (x / e - 1) - cost))
        i = max(j, i + 1)
    return out

def _t(v): v = np.asarray(v); return float(v.mean() / (v.std() / np.sqrt(len(v)))) if len(v) > 5 and v.std() > 0 else 0.0

def _boot_low(trades, q, n=2000, seed=0):
    days = {}
    for t, r in trades: days.setdefault(t // DAY, []).append(r)
    D = list(days.values()); rng = np.random.default_rng(seed)
    if len(D) < 3: return -1.0
    bs = [np.mean([x for k in rng.integers(0, len(D), len(D)) for x in D[k]]) for _ in range(n)]
    return float(np.quantile(bs, q))

def run_battery(frames_by_coin, families, ready, log=print):
    """choose on the older two thirds, judge once on the newest third. Returns {family: verdict}"""
    allt = sorted({int(t) for f in frames_by_coin.values() for t in f.index[np.isfinite(f.c.values)]})
    if not allt: return {}
    d0, d1 = allt[0] // DAY, allt[-1] // DAY; cut = (d0 + (d1 - d0 + 1) * 2 // 3) * DAY
    tested = [fam for fam in families if all(ready.get(k, {}).get("ready") for k in BATTERY[fam]["needs"])]
    alpha = 0.05 / max(1, len(tested)); out = {}
    for fam in tested:
        best = None
        for p in BATTERY[fam]["grid"]:
            for ex in EXITS:
                tr = []
                for coin, f in frames_by_coin.items(): tr += simulate(f, signal(fam, f, p), ex, cost_of(coin), hi=cut)
                if len(tr) >= 40:
                    sc = _t([r for _, r in tr])
                    if best is None or sc > best[0]: best = (sc, p, ex, len(tr), float(np.mean([r for _, r in tr])))
        if best is None: out[fam] = {"verdict": "not enough trades to choose a setting", "passed": False}; continue
        _, p, ex, n_tr, m_tr = best; te = []
        for coin, f in frames_by_coin.items(): te += simulate(f, signal(fam, f, p), ex, cost_of(coin), lo=cut)
        r = np.array([x for _, x in te]); n = len(r)
        slices = [float(np.mean([x for t, x in te if a <= t < b])) if any(a <= t < b for t, _ in te) else -1.0 for a, b in
                  zip(np.linspace(cut, allt[-1] + STEP, 4)[:-1], np.linspace(cut, allt[-1] + STEP, 4)[1:])]
        low = _boot_low(te, alpha) if n else -1
        ok = n >= 40 and r.mean() > 0 and low > 0 and all(s > 0 for s in slices)
        out[fam] = {"passed": bool(ok), "params": p, "exit": list(ex), "train": {"trades": n_tr, "avgPct": round(m_tr * 100, 3)},
                    "test": {"trades": n, "avgPct": round(float(r.mean()) * 100, 3) if n else None, "lowPct": round(low * 100, 3), "slices": [round(s * 100, 3) for s in slices]},
                    "verdict": "PASSED: paper trading starts" if ok else "not proven: " + ("too few unseen trades" if n < 40 else "loses after costs on unseen days" if r.mean() <= 0 else
                                                                                       "could be luck (the day-bootstrap lower bound is below zero)" if low <= 0 else "not positive in every part of the unseen period")}
    return out

def load_frames():
    kl = _load("kl"); book, liq, prem = _load("book"), _load("liq"), _load("prem")
    return {c: frame(c, kl, book if len(book) else None, liq if len(liq) else None, prem if len(prem) else None) for c in COINS if len(kl) and c in set(kl.coin)}

def maybe_test(R, log=print, now=None, time_left=1e9):
    now = int(now or time.time()); L = R.setdefault("flowlab", {}); ready = L.get("ready") or readiness(now)
    try: maybe_confirm(R, log, now, time_left)                                # the bridge has its own schedule (review, Dec 11)
    except Exception as e: log(f"flow lab bridge exam failed: {str(e)[:160]}")
    newly = sorted(k for k, v in ready.items() if k != "read" and v.get("ready") and not (L.get("wasReady") or {}).get(k))
    due = not L.get("testedAt") or now - int(L.get("testedT") or 0) >= RETEST_DAYS * DAY or newly
    if not due or not any(v.get("ready") for k, v in ready.items() if k != "read"): return None
    if time_left < 10 * 60: log("flow lab: test postponed (not enough time this run)"); return None
    t0 = time.time(); fr = load_frames(); res = run_battery(fr, list(BATTERY), ready, log)
    L["tests"] = res; L["testedAt"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)); L["testedT"] = now; L["wasReady"] = {k: v.get("ready") for k, v in ready.items()}
    L["testSecs"] = round(time.time() - t0, 1)
    for fam, v in res.items():
        if v.get("passed") and fam not in (L.get("rules") or {}):
            L.setdefault("rules", {})[fam] = {"family": fam, "params": v["params"], "exit": v["exit"], "passedAt": L["testedAt"], "test": v["test"], "what": BATTERY[fam]["what"],
                                             "acct": {"start": 500.0, "cash": 500.0, "equity": 500.0, "open": {}, "closed": [], "born": L["testedAt"], "lastBar": {}}}
            log(f"flow lab: {fam} PASSED on unseen days -> paper trading starts")
    log(f"flow lab tests ({L['testSecs']}s): { {k: v.get('verdict') for k, v in res.items()} }")
    return res

# ── 4. paper trading of passed rules (fast lane) ─────────────────────────────────────────────────────
def _server_recent(kinds, since, now):
    """the newest minutes from the own server (only rows after `since`), as 5-minute bars"""
    from .collect import _rec_get
    url = os.environ.get("RM_OWN_RELAY", ""); key = os.environ.get("RM_RELAY_KEY", ""); out = {}
    if not url or not key: return out
    base = url.split("/api/")[0]; today = dt.datetime.utcfromtimestamp(now).date()
    days = sorted({dt.datetime.utcfromtimestamp(since).date(), today}) if since else [today]
    for kind in kinds:
        rows = []
        for d in days:
            try: r = _rec_get(base + "/rec/get", {"day": d.isoformat(), "kind": SERVER_KINDS[kind], "since": int(since)}, key)
            except Exception: continue
            if r.status_code == 200:
                for l in r.text.splitlines():
                    try: rows.append(json.loads(l))
                    except Exception: pass
        g = agg_server(kind, rows)
        if len(g): out[kind] = g[g.t + STEP <= int(now) // STEP * STEP]
    return out

class Live:
    """live data for one fast-lane run: each coin's candles fetched once, the server's newest minutes fetched once"""
    def __init__(self, now, kinds):
        self.now = int(now); self.kl = {}; self.srv = {}
        for k in kinds:
            st = _load(k); last = int(st.t.max()) if len(st) else self.now - 8 * DAY
            fresh = _server_recent([k], last, self.now).get(k)
            self.srv[k] = pd.concat([st, fresh]).drop_duplicates(["coin", "t"], keep="last") if fresh is not None and len(st) else (st if len(st) else fresh)
    def __call__(self, coin, rule):
        if coin not in self.kl:
            end = self.now // STEP * STEP; rows, _ = _klines(coin, end - 2 * DAY, end, 4)
            kl = kl_5m(rows); kl["coin"] = coin; self.kl[coin] = (kl, rows)
        kl, rows = self.kl[coin]
        g = lambda k: self.srv.get(k) if self.srv.get(k) is not None and len(self.srv.get(k)) else None
        return frame(coin, kl, g("book"), g("liq"), g("prem")), rows

def trade(R, log=print, now=None, fetch=None):
    """open / manage / close the paper trades of every passed rule. Exits are judged on 1-minute prices after the entry."""
    now = int(now or time.time()); L = R.get("flowlab") or {}; out = []
    active = {f: r for f, r in (L.get("rules") or {}).items() if not r.get("retired")}
    if not active: return out
    fetch = fetch or Live(now, sorted({k for f in active for k in BATTERY[f]["needs"] if k != "kl"}))
    for fam, rule in (L.get("rules") or {}).items():
        A = rule["acct"]
        if rule.get("retired"): continue
        for coin in COINS:
            try: f, mins = fetch(coin, rule)
            except Exception as e: out.append({"rule": fam, "coin": coin, "error": str(e)[:80]}); continue
            if f is None or not len(f) or not mins: continue
            p = A["open"].get(coin)
            if p:                                                                  # manage: minute prices after the last check
                d = p["side"]; seen = [m for m in mins if m[0] >= p["checked"]]; x = None; why = None
                for m in seen:
                    t_, o_, h_, l_, c_ = m[0], m[1], m[2], m[3], m[4]
                    if p["exit"][0] == "trail":
                        stop = p["best"] * (1 - d * p["dist"])
                        if (d > 0 and l_ <= stop) or (d < 0 and h_ >= stop): x, why = (min(o_, stop) if d > 0 else max(o_, stop)), "trailing stop"; break
                        p["best"] = max(p["best"], h_) if d > 0 else min(p["best"], l_)
                    if t_ + 60 >= p["t0"] + p["exit"][1] * STEP: x, why = c_, f"time ({p['exit'][1] * 5} min)"; break
                if seen: p["checked"] = seen[-1][0] + 60
                if x is not None:
                    r = d * (x / p["entry"] - 1) - cost_of(coin); pnl = round(A["cash"] * r, 2); A["cash"] = round(A["cash"] + pnl, 2)
                    A["closed"] = (A["closed"] + [{**p, "exit": x, "how": why, "pct": round(r * 100, 3), "usd": pnl, "closedAt": int(t_ + 60)}])[-500:]
                    A["open"].pop(coin); out.append({"rule": fam, "close": coin, "pct": round(r * 100, 3)})
                continue
            sig = signal(fam, f, rule["params"]); last = int(f.index[-1])
            if last <= int(A["lastBar"].get(coin) or 0): continue
            A["lastBar"][coin] = last
            if sig[-1] == 0 or not np.isfinite(f.sd.values[-1]): continue
            e = float(mins[-1][4]); d = int(sig[-1])                               # the live price now (the next bar's open in the test)
            A["open"][coin] = {"coin": coin, "side": d, "entry": e, "t0": int(mins[-1][0]) + 60, "checked": int(mins[-1][0]) + 60, "best": e, "exit": rule["exit"],
                               "dist": max(0.004, 2 * float(f.sd.values[-1]) * np.sqrt(12)), "bar": last}
            out.append({"rule": fam, "open": coin, "side": d, "entry": e})
        unreal = 0.0
        A["equity"] = round(A["cash"] + unreal, 2)
        cl = A["closed"]
        if len(cl) >= 40 and np.mean([c["pct"] for c in cl]) < 0:
            rule["retired"] = f"{time.strftime('%Y-%m-%d', time.gmtime(now))}: {len(cl)} live trades, average {np.mean([c['pct'] for c in cl]):+.3f}% after costs"
            out.append({"rule": fam, "retired": rule["retired"]})
    return out

# ── 5. THE BRIDGE TO THE ARBITER (owner, Dec 10: "do not create anything without thinking of the pipeline of connecting it to the
#    Arbiter") ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
# A flow reading as a CONFIRMATION of the Arbiter's own calls: skip a call when the short-term flow points clearly against it.
# A filter only removes trades, so it adds no trading costs. Path: (a) EXAM on every scored call the Arbiter made on these coins
# (archive + ledger), the reading taken from the 5-minute bars that had CLOSED by the call's hour (the call is priced at that hour's
# open; nothing later is used), judged WITHIN the same side and day (the day itself decides most of the outcome, Dec 10 study), setting
# chosen on the older two thirds of the days, judged once on the newest third; (b) a pass admits the contestant "flow-confirm" to the
# normal race (rm/challengers.py): the Arbiter's grades with those calls removed, scored on the same live calls; (c) the race's own
# promotion test (and the owner's Approve) decides whether it becomes the Arbiter. A later exam that fails takes it out of the race.
# Each candidate reading, signed so that + means "agrees with the call" (long: up / buying; short: down / selling):
CONFIRM = {
    "trend15": ("z3", (0.5, 1.0, 2.0), "the last 15 minutes' move (in normal moves)"),
    "trend30": ("z6", (0.5, 1.0, 2.0), "the last 30 minutes' move"),
    "trend60": ("z12", (0.5, 1.0, 2.0), "the last hour's move"),
    "flow30": ("flc6", (0.02, 0.05, 0.10), "aggressive buying vs selling over 30 minutes"),
    "book": ("imbz", (1.0, 2.0), "order-book tilt (vs its normal)"),
    "premium": ("premn", (1.0, 2.0), "futures premium (vs its normal; a stretched premium counts against the stretched side)"),
}
CONFIRM_NEEDS = {"book": "book", "premium": "prem"}
CONFIRM_MIN = {"calls": 300, "kept": 40, "skipped": 20, "maxSkip": 0.6}
EMBARGO_DAYS = 2                       # a call's result takes up to 48 h: the first 2 days after the cut are left out of the unseen part

def _confirm_val(f, col, t):
    """the reading for a call priced at the open of hour t: the bar that closed at t (it started at t - 5 min)"""
    if f is None or not len(f) or col not in f: return np.nan
    try: return float(f.at[int(t) - STEP, col])
    except KeyError: return np.nan

def _with_derived(f):
    if f is None or not len(f): return f
    if "fl6" in f: f["flc6"] = f["fl6"] - 0.5
    if "premz" in f: f["premn"] = -f["premz"]                # a high premium (crowded longs) counts AGAINST longs, for shorts
    return f

def scored_calls(R):
    """the calls the Arbiter could take (review, Dec 10): scored, on every coin the lab reads (Dec 11: all scanned coins), familiar, and within 10 points of its bar (the same
    evidence set rm/referee.adapt uses). Not every scanned candidate: most of those are never near a trade."""
    from . import archive
    sc = set(scan_coins())
    return [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None and x.get("coin") in sc and not x.get("unf")
            and x.get("ret") is not None and np.isfinite(float(x["ret"])) and float(x.get("prob", 0)) >= float(x.get("need", 1)) - 0.10]

def confirm_rows(calls, frames, feats=None):
    """[(t, side, ret, {feature: signed reading})]; a call with no reading for any tested feature is dropped (it would only fill days)"""
    feats = feats or list(CONFIRM); out = []
    for x in calls:
        f = frames.get(x["coin"]); r = x.get("ret")
        if f is None or r is None or not np.isfinite(float(r)): continue
        s = 1 if x["side"] == "long" else -1
        v = {k: s * _confirm_val(f, CONFIRM[k][0], x["t"]) for k in feats}
        if any(np.isfinite(a) for a in v.values()): out.append((int(x["t"]), x["side"], float(r), v))
    return out

def _gain_days(rows, feat, thr):
    """per DAY (both sides together: a coin-hour's long and short are mirror images): what not taking the skipped calls changes,
    = minus the sum of their returns (the race's own measure: the profit of the calls taken). And counts."""
    D = {}; kept = skipped = 0
    for t, side, r, v in rows:
        x = v.get(feat); skip = x is not None and np.isfinite(x) and x <= -thr
        D[t // DAY] = D.get(t // DAY, 0.0) - (r if skip else 0.0); skipped += skip; kept += not skip
    return sorted((d * DAY, g) for d, g in D.items()), kept, skipped

def confirm_exam(calls, frames, ready, log=print, looks=1):
    feats = [k for k in CONFIRM if not CONFIRM_NEEDS.get(k) or (ready.get(CONFIRM_NEEDS[k]) or {}).get("ready")]
    rows = confirm_rows(calls, frames, feats)
    if len(rows) < CONFIRM_MIN["calls"]: return {"passed": False, "verdict": f"waiting: {len(rows)} of the Arbiter's near-the-bar calls have a reading (needs {CONFIRM_MIN['calls']})", "calls": len(rows)}
    days = sorted({t // DAY for t, *_ in rows}); cut = days[len(days) * 2 // 3] * DAY; t_te = cut + EMBARGO_DAYS * DAY
    tr = [x for x in rows if x[0] < cut]; te = [x for x in rows if x[0] >= t_te]; best = None
    alpha = 0.05 / max(1, looks)                                             # every exam is one more look: the bar tightens with each
    for k in feats:
        for thr in CONFIRM[k][1]:
            g, kept, sk = _gain_days(tr, k, thr)
            if sk < 10 or sk > CONFIRM_MIN["maxSkip"] * (kept + sk): continue
            v = np.array([x for _, x in g]); sc = float(v.mean() / (v.std(ddof=1) / np.sqrt(len(v)))) if len(v) > 5 and v.std(ddof=1) > 0 else 0.0
            if best is None or sc > best[0]: best = (sc, k, thr, kept, sk, float(v.mean()))
    base = {"calls": len(rows), "trainDays": sum(1 for d in days if d * DAY < cut), "testDays": sum(1 for d in days if d * DAY >= t_te), "tested": feats, "looks": looks, "alpha": round(alpha, 4)}
    if best is None: return {**base, "passed": False, "verdict": "no reading skipped a sensible share of calls on the older days"}
    _, k, thr, kn, skn, m = best
    g, kept, sk = _gain_days(te, k, thr); v = np.array([x for _, x in g]); share = sk / max(1, kept + sk)
    rng = np.random.default_rng(0); bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(4000)] if len(v) >= 3 else [-1]
    low = float(np.quantile(bs, alpha)); edges = np.linspace(t_te, (days[-1] + 1) * DAY, 4)
    sl = [float(np.mean([x for t, x in g if a <= t < b])) if any(a <= t < b for t, _ in g) else -1.0 for a, b in zip(edges[:-1], edges[1:])]
    mean = float(v.mean()) if len(v) else -1.0
    ok = kept >= CONFIRM_MIN["kept"] and sk >= CONFIRM_MIN["skipped"] and share <= CONFIRM_MIN["maxSkip"] and mean > 0 and low > 0 and all(s_ > 0 for s_ in sl)
    why = ("PASSED: the contestant 'flow-confirm' joins the race" if ok else "not proven: " + (
        "too few calls on the unseen days" if kept < CONFIRM_MIN["kept"] or sk < CONFIRM_MIN["skipped"] else "skips too many calls" if share > CONFIRM_MIN["maxSkip"] else
        "the skipped calls did not lose money on the unseen days" if mean <= 0 else "could be luck (the day-bootstrap lower bound is below zero)" if low <= 0 else "did not help in every part of the unseen period"))
    return {**base, "passed": bool(ok), "rule": {"feat": k, "col": CONFIRM[k][0], "thr": thr, "what": CONFIRM[k][2]},
            "train": {"kept": kn, "skipped": skn, "gainPctPerDay": round(m * 100, 3)},
            "test": {"kept": kept, "skipped": sk, "gainPctPerDay": round(mean * 100, 3), "lowPct": round(low * 100, 3), "slices": [round(s_ * 100, 3) for s_ in sl]}, "verdict": why}

def maybe_confirm(R, log=print, now=None, time_left=1e9):
    """the bridge exam: once the readings for every scanned coin are complete (ready), then weekly while not admitted"""
    now = int(now or time.time()); L = R.setdefault("flowlab", {})
    if admitted(R) or not ((L.get("ready") or {}).get("read") or {}).get("ready"): return None
    last = int(L.get("confirmT") or 0)
    if last and now - last < RETEST_DAYS * DAY: return None
    if time_left < 5 * 60: return None
    res = run_confirm(R, log, now); L["confirmT"] = now; return res

def admitted(R):
    return bool((R.get("flowlab") or {}).get("confirmAdmitted"))

def run_confirm(R, log=print, now=None, frames=None):
    """exam until it passes once; from then on the RACE decides (its futility rule removes it, like every contestant), so the exam does not
    flip it in and out (that would lose its record) nor get unlimited tries (each look tightens the bar)"""
    now = int(now or time.time()); L = R.setdefault("flowlab", {})
    if admitted(R): log("flow lab -> Arbiter bridge: flow-confirm is in the race; the race decides"); return L.get("confirm")
    L["confirmLooks"] = int(L.get("confirmLooks") or 0) + 1
    res = confirm_exam(scored_calls(R), frames if frames is not None else reading_frames(), L.get("ready") or {}, log, looks=L["confirmLooks"])
    res["at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)); L["confirm"] = res
    if res["passed"]: L["confirmAdmitted"] = res["at"]
    if "waiting" in res["verdict"]: L["confirmLooks"] -= 1                    # not enough calls yet: no look was taken
    log(f"flow lab -> Arbiter bridge: {res['verdict']}")
    return res

# live use by the contestant (rm/referee.py _cands): one load per run, only the rule's column, the same reading the exam used
_LIVE = {"key": None, "col": None, "frames": {}}
def _live_frames(col):
    key = tuple(os.path.getmtime(KEEP(f"rec5m_{k}.parquet")) if os.path.exists(KEEP(f"rec5m_{k}.parquet")) else 0 for k in ("read", "book", "prem"))
    if (key, col) != (_LIVE["key"], _LIVE["col"]):
        _LIVE.update(key=key, col=col, frames={})                           # a failed load is not retried within the run (same files)
        _LIVE["frames"] = {c: f[[col]] for c, f in reading_frames(cols=[col]).items() if col in f}
    return _LIVE["frames"]

def confirm_skip(R, coins, ts, side, frames=None):
    """True where the rule says: skip this call (the flow points clearly against it). No rule, or no reading: never skip."""
    c_ = (R.get("flowlab") or {}).get("confirm") or {}; rule = c_.get("rule"); n = len(coins)
    if not rule or not admitted(R): return np.zeros(n, bool)
    fr = frames if frames is not None else _live_frames(rule["col"]); s = 1 if side == "long" else -1
    v = np.array([s * _confirm_val(fr.get(str(c)), rule["col"], int(t)) for c, t in zip(coins, ts)])
    return np.isfinite(v) & (v <= -rule["thr"])
