"""NEW RECORDERS (read only by the paper combos of rm/impulse.py; no real decision reads them). Run once an hour, after the recorder and the OKX collector.
  collect/hl_ctx.parquet     Hyperliquid perps: funding (per 8 h), open interest USD, premium, mark
  collect/fund_disp.parquet  funding on Binance / OKX / Hyperliquid per coin and hour, the spread between them and Hyperliquid's lead
  collect/cb_prem5.parquet   Coinbase vs Binance spot price, 5-minute bars, BTC / ETH / SOL
  collect/venue5.parquet     open interest (USD) and futures-minus-spot gap on OKX, Bitget, Gate and Hyperliquid, every 5 minutes, last 14 days
                             (taken by the 5-minute lane, rm/impulse_live.py; when that is silent, one snapshot an hour is taken here)
  collect/venue_h.parquet    the same, the last snapshot of every hour, kept for good
  collect/macro5.parquet     the dollar index and the volume and price of the big Bitcoin / Ether ETFs, 5-minute bars (Yahoo, unofficial)
Already recorded elsewhere, so not repeated: Deribit options (deribit_opt), stablecoin mints (stables_mints). Bybit refuses US servers.
A row stamped t may use anything seen during hour (or bar) t, so it is only known from the END of it."""
import os, time, datetime as dt
import numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from . import config as C
from .calmtrend import FOUR_H

H = 3600; BAR = 300; DAY = 86400
BUDGET = 42.0                   # seconds for all feeds together
BACKFILL = 7 * DAY
RECOMPUTE = 48 * H              # dispersion hours rebuilt each run, so late-arriving venue rows are filled in
UA = {"User-Agent": "research-machine/1.0"}
HL_URL = "https://api.hyperliquid.xyz/info"
OKX_URL = "https://www.okx.com/api/v5/public/funding-rate"
CB_URL = "https://api.exchange.coinbase.com/products/{}-USD/candles"
BN_URL = "https://data-api.binance.vision/api/v3/klines"
CB_COINS = ("BTC", "ETH", "SOL")
THOUSAND = frozenset("PEPE SHIB BONK FLOKI LUNC SATS".split())       # OKX lists these per coin, the repo per 1000
KEEP = lambda n: f"{C.STATE_DIR}/collect/{n}"

def _save(df, path):
    df.to_parquet(path + ".tmp", index=False); os.replace(path + ".tmp", path)

def _merge(path, new, keys):
    if os.path.exists(path):
        try: new = pd.concat([pd.read_parquet(path), new])
        except Exception: pass
    return new.drop_duplicates(keys, keep="last").sort_values(keys).reset_index(drop=True)

def _read(name):
    try: return pd.read_parquet(KEEP(name))
    except Exception: return pd.DataFrame()

def _timeout(deadline, cap=15.0):
    left = deadline - time.time()
    if left <= 0.5: raise TimeoutError("time budget used up")
    return min(cap, left)

def _err(e): return f"{type(e).__name__}: {str(e)[:120]}"

# ── feed 1: funding dispersion ────────────────────────────────────────────────────────────────────
def hl_snapshot(hour, deadline):
    r = requests.post(HL_URL, json={"type": "metaAndAssetCtxs"}, headers=UA, timeout=_timeout(deadline, 10)); r.raise_for_status()
    meta, ctxs = r.json(); rows = []
    num = lambda x: float(x) if x not in (None, "") else np.nan
    for u, c in zip(meta["universe"], ctxs):
        if u.get("isDelisted"): continue
        n = u["name"]; coin = "1000" + n[1:] if n.startswith("k") and n[1:].isupper() else n     # reverse of fetch_more.hl_name
        mark = num(c.get("markPx"))
        rows.append({"t": hour, "coin": coin, "fr_hl": num(c.get("funding")) * 8, "oi_usd": num(c.get("openInterest")) * mark, "prem": num(c.get("premium")), "mark": mark})
    if not rows: raise ValueError("Hyperliquid returned no perps")
    return pd.DataFrame(rows)

def okx_intervals(deadline):
    """{coin: hours between settlements}: many OKX swaps settle every 4 h (or 1-2 h), and ex_okx.parquet does not say which"""
    r = requests.get(OKX_URL, params={"instId": "ANY"}, headers=UA, timeout=_timeout(deadline, 5)); r.raise_for_status(); out = {}
    for x in r.json().get("data") or []:
        if not x.get("instId", "").endswith("-USDT-SWAP"): continue
        try: h = round((int(x["nextFundingTime"]) - int(x["fundingTime"])) / 3_600_000)
        except (KeyError, TypeError, ValueError): continue
        if 1 <= h <= 8: out[x["instId"].split("-")[0]] = h
    return out

def bn_intervals(d):
    """{coin: 4 or 8 ...}: calmtrend.FOUR_H, plus coins whose recorded next-settlement hours are closer than 8 h apart"""
    out = {c: 4 for c in FOUR_H}
    if "next" not in d: return out
    for c, g in d[d.next.notna() & (d.t > d.t.max() - 3 * DAY)].groupby("coin"):
        gaps = np.diff(np.unique(np.round(g.next.values.astype(float) / H)))
        gaps = gaps[gaps > 0]
        if len(gaps) and gaps.min() in (1, 2, 4): out[c] = int(gaps.min())
    return out

def _latest(d, T):
    """each coin's newest funding value from hour T or the hour before it"""
    if d.empty: return pd.Series(dtype=float)
    g = d[(d.t >= T - H) & (d.t <= T)]
    return g.sort_values("t").drop_duplicates("coin", keep="last").set_index("coin").fr

def dispersion(hours, bn, okx, hl):
    """bn, okx, hl: frames (coin, t, fr) with fr ALREADY per 8 h -> one row per coin and hour with at least 2 venues"""
    out = []
    for T in hours:
        x = pd.DataFrame({"fr_bn": _latest(bn, T), "fr_okx": _latest(okx, T), "fr_hl": _latest(hl, T)}, dtype=float)
        x = x[x.notna().sum(axis=1) >= 2]
        if x.empty: continue
        x["disp"] = x[["fr_bn", "fr_okx", "fr_hl"]].max(axis=1) - x[["fr_bn", "fr_okx", "fr_hl"]].min(axis=1)
        x["lead"] = x.fr_hl - x[["fr_bn", "fr_okx"]].mean(axis=1)
        x.index.name = "coin"; x = x.reset_index(); x["t"] = int(T); out.append(x)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()

def funding(now, deadline):
    """Funding dispersion: do Binance, OKX and Hyperliquid agree on what leverage costs (all converted to per 8 hours)?
    Why: venues disagreeing shows crowding in one place, often before a squeeze."""
    hour = int(now) // H * H; info = {}; os.makedirs(KEEP(""), exist_ok=True)
    try:
        snap = hl_snapshot(hour, deadline); path = KEEP("hl_ctx.parquet"); _save(_merge(path, snap, ["coin", "t"]), path); info["hl_coins"] = int(len(snap))
    except Exception as e: info["hl_error"] = _err(e)
    lo = hour - RECOMPUTE - H

    bn = _read("rec_funding.parquet")
    if not bn.empty:
        bn = bn[bn.t >= lo - 3 * DAY]; iv = bn_intervals(bn)
        bn = bn[bn.fr.notna()].copy(); bn["fr"] = bn.fr * (8.0 / bn.coin.map(iv).fillna(8).astype(float))

    okx = _read("ex_okx.parquet")
    if not okx.empty:
        okx = okx[(okx.t >= lo) & okx.fr.notna()].copy()
        okx["coin"] = [("1000" + c) if c in THOUSAND else c for c in okx.coin]
        old = _read("fund_disp.parquet")                                   # if OKX does not answer, keep the intervals seen last time
        iv = {} if old.empty or "ival_okx" not in old else old.dropna(subset=["ival_okx"]).sort_values("t").groupby("coin").ival_okx.last().to_dict()
        try: iv.update({("1000" + c) if c in THOUSAND else c: h for c, h in okx_intervals(deadline).items()})
        except Exception as e: info["okx_interval_error"] = _err(e)
        okx["ival"] = okx.coin.map(iv).astype(float); okx["fr"] = okx.fr * (8.0 / okx.ival.fillna(8))

    hl = _read("hl_ctx.parquet")
    if not hl.empty: hl = hl[(hl.t >= lo) & hl.fr_hl.notna()].rename(columns={"fr_hl": "fr"})
    hours = sorted({hour} | ({int(t) for t in hl.t if t >= hour - RECOMPUTE} if not hl.empty else set()))
    new = dispersion(hours, bn, okx, hl)
    if new.empty: return {**info, "error": info.get("hl_error") or "fewer than 2 venues for every coin"}
    new["ival_okx"] = new.coin.map(okx.dropna(subset=["ival"]).groupby("coin").ival.last().to_dict() if not okx.empty else {}).astype(float)
    path = KEEP("fund_disp.parquet"); _save(_merge(path, new, ["coin", "t"]), path)
    cur = new[new.t == hour]
    return {**info, "disp_coins": int(len(cur)), "three_venues": int(cur[["fr_bn", "fr_okx", "fr_hl"]].notna().all(axis=1).sum())}

# ── feed 2: Coinbase premium ──────────────────────────────────────────────────────────────────────
def _iso(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def _bars(coin, a, b, deadline):
    """finished 5-minute bars with start in [a, b] (at most 300) that exist on both exchanges"""
    r = requests.get(CB_URL.format(coin), params={"granularity": BAR, "start": _iso(a), "end": _iso(b)}, headers=UA, timeout=_timeout(deadline)); r.raise_for_status()
    cb = {int(x[0]): (float(x[4]), float(x[5])) for x in r.json()}                       # [time, low, high, open, close, volume]
    r = requests.get(BN_URL, params={"symbol": coin + "USDT", "interval": "5m", "startTime": a * 1000, "endTime": b * 1000, "limit": 1000}, headers=UA, timeout=_timeout(deadline)); r.raise_for_status()
    bn = {int(x[0]) // 1000: float(x[4]) for x in r.json()}
    return [{"t": t, "coin": coin, "cb_close": cb[t][0], "bn_close": bn[t], "prem": cb[t][0] / bn[t] - 1, "cb_vol": cb[t][1]}
            for t in sorted(cb.keys() & bn.keys()) if a <= t <= b and bn[t] > 0]

def coinbase(now, deadline):
    """Coinbase premium: Coinbase (USD) price over Binance (USDT) spot price, every 5 minutes, BTC / ETH / SOL.
    Why: a rising premium means US spot buyers are leading. (It also moves with the USDT/USD rate.)"""
    end = int(now) // BAR * BAR - BAR                 # newest finished bar
    old = _read("cb_prem5.parquet"); rows = []; info = {}; os.makedirs(KEEP(""), exist_ok=True)
    for i, coin in enumerate(CB_COINS):
        have = old[old.coin == coin] if not old.empty else old
        a = int(have.t.max()) if len(have) else end - BACKFILL + BAR
        stop = time.time() + max(0.0, deadline - time.time()) / (len(CB_COINS) - i)       # a fair share each, so one coin cannot starve the rest
        try:
            while a <= end:                           # oldest first, so whatever is saved has no hole and the next run carries on
                if time.time() >= stop: info[f"{coin}_behind"] = True; break
                b = min(end, a + 299 * BAR)
                rows += _bars(coin, a, b, deadline); a = b + BAR
        except Exception as e: info[f"{coin}_error"] = _err(e)
    if not rows:
        errs = [v for k, v in info.items() if k.endswith("_error")]
        return {**info, "error": errs[0]} if errs else {**info, "new_rows": 0}
    path = KEEP("cb_prem5.parquet"); out = _merge(path, pd.DataFrame(rows), ["t", "coin"]); _save(out, path)
    last = out.drop_duplicates("coin", keep="last")
    return {**info, "new_rows": len(rows), "rows": int(len(out)), "prem_bp": {c: round(float(p) * 1e4, 2) for c, p in zip(last.coin, last.prem)}}

# ── feed 3: open interest and basis per exchange ─────────────────────────────────────────────────────
VENUES = ("okx", "bitget", "gate", "hl")
VCOLS = [f"oi_{v}" for v in VENUES] + [f"bs_{v}" for v in VENUES]

def _coin(base):
    """an exchange's coin name -> the repo's (PEPE and kPEPE -> 1000PEPE)"""
    if base.startswith("k") and base[1:].isupper(): return "1000" + base[1:]
    return "1000" + base if base in THOUSAND else base

def _f(x):
    try: return float(x)
    except (TypeError, ValueError): return np.nan

def _get(url, deadline, **params):
    r = requests.get(url, params=params, headers=UA, timeout=_timeout(deadline, 8)); r.raise_for_status(); return r.json()

def _okx(dl):
    b = "https://www.okx.com/api/v5/"; mk = {x["instId"]: _f(x["markPx"]) for x in _get(b + "public/mark-price", dl, instType="SWAP")["data"]}
    ix = {x["instId"]: _f(x["idxPx"]) for x in _get(b + "market/index-tickers", dl, quoteCcy="USDT")["data"]}
    return {_coin(x["instId"][:-10]): (_f(x["oiUsd"]), mk.get(x["instId"], np.nan) / ix.get(x["instId"][:-5], np.nan) - 1)
            for x in _get(b + "public/open-interest", dl, instType="SWAP")["data"] if x["instId"].endswith("-USDT-SWAP")}

def bitget_rows(dl): return _get("https://api.bitget.com/api/v2/mix/market/tickers", dl, productType="USDT-FUTURES")["data"]

def _bitget(dl):
    return {_coin(x["symbol"][:-4]): (_f(x["holdingAmount"]) * _f(x["markPrice"]), _f(x["markPrice"]) / _f(x["indexPrice"]) - 1) for x in bitget_rows(dl) if x["symbol"].endswith("USDT") and _f(x.get("indexPrice")) > 0}

def _gate(dl):
    return {_coin(x["name"][:-5]): (_f(x["position_size"]) * _f(x["quanto_multiplier"]) * _f(x["mark_price"]), _f(x["mark_price"]) / _f(x["index_price"]) - 1)
            for x in _get("https://api.gateio.ws/api/v4/futures/usdt/contracts", dl) if x["name"].endswith("_USDT") and _f(x.get("index_price")) > 0}

def _hl(dl):
    r = requests.post(HL_URL, json={"type": "metaAndAssetCtxs"}, headers=UA, timeout=_timeout(dl, 8))
    if r.status_code == 429: time.sleep(2); r = requests.post(HL_URL, json={"type": "metaAndAssetCtxs"}, headers=UA, timeout=_timeout(dl, 8))
    r.raise_for_status(); meta, ctx = r.json()
    return {_coin(u["name"]): (_f(c["openInterest"]) * _f(c["markPx"]), _f(c["markPx"]) / _f(c["oraclePx"]) - 1) for u, c in zip(meta["universe"], ctx) if _f(c.get("oraclePx")) > 0}

def venue_snapshot(now, deadline, coins=None):
    """(one row per coin seen on 2 or more exchanges, {exchange: coins or error}). t = the 5-minute mark at or before now: the values are of that moment, nothing later"""
    coins = set(coins or C.COINS); got, info = {}, {}
    with ThreadPoolExecutor(4) as ex:
        jobs = {v: ex.submit(f, deadline) for v, f in (("okx", _okx), ("bitget", _bitget), ("gate", _gate), ("hl", _hl))}
        for v, j in jobs.items():
            try: got[v] = {c: x for c, x in j.result().items() if c in coins}; info[v] = len(got[v])
            except Exception as e: info[v] = _err(e)
    rows = []
    for c in sorted(coins):
        x = {v: got[v][c] for v in got if c in got[v]}
        if len(x) >= 2: rows.append({"t": int(now) // BAR * BAR, "coin": c, **{f"oi_{v}": x[v][0] if v in x else np.nan for v in VENUES}, **{f"bs_{v}": x[v][1] if v in x else np.nan for v in VENUES}})
    return pd.DataFrame(rows, columns=["t", "coin"] + VCOLS).astype({q: "float32" for q in VCOLS}), info

def venues(now, deadline, buf=None):
    """moves the 5-minute lane's snapshots into the saved tables; takes its own snapshot when the lane has been silent for 20 minutes"""
    os.makedirs(KEEP(""), exist_ok=True); info = {}
    path = buf or os.path.join(os.environ.get("RM_IMPULSE_STATE", "impulse_state"), "venue_buf.parquet")
    try: new = pd.read_parquet(path)
    except Exception: new = pd.DataFrame()
    info["from_lane"] = int(len(new))
    if new.empty or now - new.t.max() > 1200: snap, info["own"] = venue_snapshot(now, deadline); new = pd.concat([new, snap]) if len(new) else snap
    if new.empty: return {**info, "error": "no exchange answered"}
    out = _merge(KEEP("venue5.parquet"), new, ["coin", "t"]); out = out[out.t >= now - 14 * DAY]; _save(out, KEEP("venue5.parquet"))
    hr = new.sort_values("t").assign(h=lambda d: d.t // H).drop_duplicates(["coin", "h"], keep="last").drop(columns="h")
    old = _read("venue_h.parquet"); al = pd.concat([old, hr]) if len(old) else hr
    al = al.sort_values("t").assign(h=lambda d: d.t // H).drop_duplicates(["coin", "h"], keep="last").drop(columns="h").sort_values(["coin", "t"]).reset_index(drop=True); _save(al, KEEP("venue_h.parquet"))
    return {**info, "rows5": int(len(out)), "rowsH": int(len(al)), "newest": int(out.t.max())}

# ── feed 4: the dollar and the ETFs ───────────────────────────────────────────────────────────────
MACRO = {"DXY": "DX-Y.NYB", "IBIT": "IBIT", "FBTC": "FBTC", "ETHA": "ETHA"}

def macro(now, deadline):
    """The dollar index and the Bitcoin / Ether ETFs during the day (price and shares traded). Why: ETF trading bursts show US institutions acting long before the daily flow figures."""
    end = int(now) // BAR * BAR - BAR; rows, info = [], {}; os.makedirs(KEEP(""), exist_ok=True)
    for sym, y in MACRO.items():
        try:
            for i, host in enumerate(("query1", "query2")):                     # it limits shared addresses at times: the second door, then the next hour (5 days are re-read each time)
                r = requests.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{y}", params={"interval": "5m", "range": "5d"}, headers={"User-Agent": "Mozilla/5.0 (research-machine)"}, timeout=_timeout(deadline, 8))
                if r.status_code != 429: break
            r.raise_for_status(); x = r.json()["chart"]["result"][0]; q = x["indicators"]["quote"][0]
            rows += [{"t": int(t), "coin": sym, "c": float(c), "v": float(v or 0)} for t, c, v in zip(x.get("timestamp") or [], q["close"], q["volume"]) if c is not None and t % BAR == 0 and t <= end]
        except Exception as e: info[f"{sym}_error"] = _err(e)
    if not rows: return {**info, "error": "no macro data"}
    out = _merge(KEEP("macro5.parquet"), pd.DataFrame(rows), ["coin", "t"]); _save(out, KEEP("macro5.parquet"))
    return {**info, "rows": int(len(out)), "newest": {c: int(t) for c, t in out.groupby("coin").t.max().items()}}

def record(log=print):
    t0 = time.time(); deadline = t0 + BUDGET; out = {}
    for name, fn, until in (("funding", funding, t0 + 14), ("coinbase", coinbase, t0 + 22), ("venues", venues, t0 + 32), ("macro", macro, deadline)):
        try: out[name] = fn(time.time(), until)
        except Exception as e: out[name] = {"error": _err(e)}
    out["secs"] = round(time.time() - t0, 1)
    try: log(f"new feeds: {out}")
    except Exception: pass
    return out
