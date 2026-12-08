"""Extra free data the machine can 'see' beyond Binance (all public, no keys). Each source is optional:
if one fails, the machine simply runs without it that day.
  fng   : Crypto Fear & Greed index (daily, alternative.me)
  cb    : Coinbase BTC-USD hourly candles -> the 'Coinbase premium' (are US buyers paying more than the rest?)
  dvol  : Deribit DVOL (the options market's expected volatility = 'fear gauge') for BTC and ETH, hourly
  stab  : total stablecoin supply (new money arriving in crypto), daily (DefiLlama)"""
import os, json, time, datetime as dt
import numpy as np, pandas as pd, requests
from . import config as C

S = requests.Session(); S.headers["User-Agent"] = "research-machine/1.0"
EXT = lambda name: f"{C.DATA_DIR}/ext/{name}.parquet"

def _save(name, df):
    p = EXT(name)
    if os.path.exists(p): df = pd.concat([pd.read_parquet(p), df])
    df = df.drop_duplicates("t", keep="last").sort_values("t").reset_index(drop=True); df.to_parquet(p, index=False); return len(df)

def _last(name):
    p = EXT(name)
    return int(pd.read_parquet(p).t.max()) if os.path.exists(p) else None

# owner, Dec 8: every fetch retries with backoff, and a failed window is never silently an empty answer; holes in the stored hourly
# series are refilled (bounded per run) so a middle gap is not permanent. INFO carries the counts for the freshness file / health.
INFO = {}
TRIES = 4; GAP_DAYS = 60; MAX_GAP_WINDOWS = 6; SLEEP = time.sleep

def _fetch(url, params, tries=TRIES):
    """GET json with retries and backoff (429 / 5xx / network errors); None when every try failed (never an empty list that looks like 'no data')"""
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 429 or r.status_code >= 500: SLEEP(min(2 ** i, 20) + 1); continue
            if not r.ok: SLEEP(min(2 ** i, 20)); continue
            return r.json()
        except Exception: SLEEP(min(2 ** i, 20))
    return None

def _gaps(name, step=3600, days=GAP_DAYS, now=None, chunk=300):
    """holes inside the stored hourly series over the last `days` days, as (from, to) windows of at most `chunk` steps; the tail after the last row is the normal resume's job"""
    p = EXT(name)
    if not os.path.exists(p): return []
    t = np.sort(pd.read_parquet(p, columns=["t"]).t.unique().astype("int64")); now = int(now or time.time())
    t = t[t >= now - days * 86400]
    if len(t) < 2: return []
    miss = np.setdiff1d(np.arange(t[0], t[-1] + 1, step), t)
    out = []
    for m in miss:
        if out and m - out[-1][1] <= step and (out[-1][1] - out[-1][0]) < chunk * step: out[-1][1] = int(m)
        else: out.append([int(m), int(m)])
    return [(a, b) for a, b in out]

def fng():
    r = S.get("https://api.alternative.me/fng/?limit=0&format=json", timeout=60).json()["data"]
    return _save("fng", pd.DataFrame({"t": [int(x["timestamp"]) for x in r], "fg": [float(x["value"]) for x in r]}))

def _cb_window(product, t, e):
    r = _fetch(f"https://api.exchange.coinbase.com/products/{product}/candles",
               {"granularity": 3600, "start": dt.datetime.utcfromtimestamp(t).isoformat() + "Z", "end": dt.datetime.utcfromtimestamp(e).isoformat() + "Z"})
    return r if isinstance(r, list) else None

def coinbase(product="BTC-USD", name="cb_BTC"):
    now = int(time.time()); rows = []; failed = 0
    wins = []; t = _last(name) or int(pd.Timestamp(C.START).timestamp())
    while t < now - 3600: wins.append((t, min(t + 300 * 3600, now))); t = wins[-1][1]
    gaps = [(a, b + 3600) for a, b in _gaps(name, 3600, now=now)][:MAX_GAP_WINDOWS]       # holes in the last 60 days, refetched only there
    for t, e in wins + gaps:
        r = _cb_window(product, t, e)
        if r is None: failed += 1
        else: rows += r
        SLEEP(0.15)
    INFO[name] = {"failedWindows": failed, "gapWindowsTried": len(gaps), "gapsOpenBefore": len(_gaps(name, 3600, now=now))}
    if not rows: return 0
    df = pd.DataFrame(rows, columns=["t", "l", "h", "o", "c", "v"])[["t", "c"]].astype({"t": "int64", "c": float})
    n = _save(name, df); INFO[name]["gapsOpenAfter"] = len(_gaps(name, 3600, now=now)); return n

def _dv_window(cur, t, e):
    r = _fetch("https://www.deribit.com/api/v2/public/get_volatility_index_data", {"currency": cur, "start_timestamp": t * 1000, "end_timestamp": e * 1000, "resolution": 3600})
    if not isinstance(r, dict): return None
    return (r.get("result") or {}).get("data") or []

def dvol(cur="BTC"):
    name = f"dvol_{cur}"; now = int(time.time()); rows = []; failed = 0
    wins = []; t = _last(name) or int(pd.Timestamp("2021-03-01").timestamp())
    while t < now: wins.append((t, min(t + 40 * 86400, now))); t = wins[-1][1]
    gaps = [(a, b + 3600) for a, b in _gaps(name, 3600, now=now, chunk=960)][:MAX_GAP_WINDOWS]
    for t, e in wins + gaps:
        r = _dv_window(cur, t, e)
        if r is None: failed += 1
        else: rows += r
        SLEEP(0.1)
    INFO[name] = {"failedWindows": failed, "gapWindowsTried": len(gaps), "gapsOpenBefore": len(_gaps(name, 3600, now=now, chunk=960))}
    if not rows: return 0
    df = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c"]); df["t"] = (df.t // 1000).astype("int64")
    n = _save(name, df[["t", "c"]].rename(columns={"c": "dvol"})); INFO[name]["gapsOpenAfter"] = len(_gaps(name, 3600, now=now, chunk=960)); return n

def stablecoins():
    r = S.get("https://stablecoins.llama.fi/stablecoincharts/all", timeout=60).json()
    v = [(x.get("totalCirculatingUSD") or {}).get("peggedUSD") for x in r]          # owner, Dec 8: a missing value is NaN, not 0
    return _save("stab", pd.DataFrame({"t": [int(x["date"]) for x in r], "stab": [float(y) if y is not None else float("nan") for y in v]}))

FRESH_PATH = lambda: f"{C.DATA_DIR}/ext/freshness.json"
SERIES = {"fng": "fg", "cb_BTC": "c", "dvol_BTC": "dvol", "dvol_ETH": "dvol", "stab": "stab"}

def freshness(now=None):
    """newest stored date per series (and its age in hours), so health can see a feed that has died; the market features go NaN after their hold"""
    now = int(now or time.time()); out = {}
    for name, col in SERIES.items():
        p = EXT(name)
        try:
            d = pd.read_parquet(p); d = d[d[col].notna()] if col in d else d; t = int(d.t.max())
            out[name] = {"newest": str(pd.to_datetime(t, unit="s"))[:16], "ageHours": round((now - t) / 3600, 1), **INFO.get(name, {})}
        except Exception: out[name] = {"newest": None, "ageHours": None, **INFO.get(name, {})}
    return out

def update(log=print):
    os.makedirs(f"{C.DATA_DIR}/ext", exist_ok=True)
    for name, fn in (("fear & greed", fng), ("coinbase BTC", coinbase), ("deribit DVOL BTC", lambda: dvol("BTC")), ("deribit DVOL ETH", lambda: dvol("ETH")), ("stablecoins", stablecoins)):
        try: log(f"extra data: {name}: {fn()} rows")
        except Exception as e: log(f"extra data: {name} skipped ({str(e)[:80]})")
    fr = freshness()
    try: json.dump(fr, open(FRESH_PATH(), "w"))
    except Exception: pass
    log("extra data freshness: " + ", ".join(f"{k} {v['newest']} ({v['ageHours']}h)" for k, v in fr.items()))
    return fr

DAILY_HOLD = 48      # hours a daily value may be carried past the moment it became known (normal refresh is every 24h)

def market_frame(idx, btc_close):
    """hourly, market-wide features; everything shifted so the value at hour t only uses information known before t"""
    M = pd.DataFrame(index=idx)
    def daily(name, col):                     # a daily value becomes known only after that day ends
        p = EXT(name)
        if not os.path.exists(p): return None
        d = pd.read_parquet(p); s = pd.Series(d[col].values, index=d.t.values + 86400).sort_index()
        return s[~s.index.duplicated()].reindex(idx, method="ffill", limit=DAILY_HOLD)      # owner, Dec 8: a dead daily feed goes NaN after ~2 days, it does not repeat its last value forever
    def hourly(name, col):                    # an hourly candle that opened at t is complete at t+1h
        p = EXT(name)
        if not os.path.exists(p): return None
        d = pd.read_parquet(p); s = pd.Series(d[col].values, index=d.t.values + 3600).sort_index()
        return s[~s.index.duplicated()].reindex(idx, method="ffill", limit=3)
    fg = daily("fng", "fg")
    if fg is not None: M["fg"] = fg; M["fg7"] = fg - fg.shift(168)
    cb = hourly("cb_BTC", "c")
    if cb is not None and btc_close is not None:
        b = pd.Series(btc_close.values, index=btc_close.index + 3600).reindex(idx, method="ffill", limit=3)
        prem = (cb / b - 1) * 100; M["cbp"] = prem; M["cbp24"] = prem.rolling(24, min_periods=12).mean()
    for cur in ("BTC", "ETH"):
        v = hourly(f"dvol_{cur}", "dvol")
        if v is not None:
            k = "dvol" if cur == "BTC" else "dvole"; M[k] = v
            if cur == "BTC": M["dvol24"] = v - v.shift(24)
    st = daily("stab", "stab")
    if st is not None: st = st.replace(0, float("nan")); M["stab7"] = (st / st.shift(168) - 1) * 100; M["stab30"] = (st / st.shift(720) - 1) * 100
    for c in list(M.columns): M["p_" + c] = M[c].rolling(2160, min_periods=500).rank(pct=True)
    return M
