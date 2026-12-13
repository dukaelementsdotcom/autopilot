"""STABLECOIN DATA (owner, Dec 8): richer, near-live version of the money-flow witness. Free sources only; every key is OPTIONAL.
  stables_daily.parquet   DefiLlama (no key): daily supply of USDT and USDC, each on all chains / Ethereum / Tron / Solana, plus the total of all stablecoins
                          per chain. t = day start UTC. Full history is re-downloaded every ~2 h and merged: old rows are never removed, a new value
                          replaces an old one only if it is a finite positive number that did not jump more than 2x (a partial answer cannot damage history).
  stables_mints.parquet   hourly treasury mints and burns: USDT/USDC on Ethereum (Etherscan, key ETHERSCAN_KEY) and USDT on Tron (TronGrid, free key TRONGRID_KEY
                          optional, works keyless at a low rate; on a 429 it keeps what it has and resumes from the saved coverage next run). Columns: t (hour start), coin, chain, minted_usd, burned_usd, net_usd, n_mint, n_burn.
                          Hours with no event inside the covered range are real zeros; hours outside it are unknown (see stables_meta.json: since / covered).
Witness columns (w_f_*, in the 'flows' group) are built by features(); every value is used only from one hour (mints) / one day (daily supply) after it was known."""
import os, json, time
import numpy as np, pandas as pd, requests
from . import config as C

H = 3600; DAY = 86400
KEEP = lambda name: f"{C.STATE_DIR}/collect/{name}"
S = requests.Session(); S.headers["User-Agent"] = "research-machine/1.0"
LLAMA = "https://stablecoins.llama.fi"
CHAINS = {"all": None, "eth": "Ethereum", "tron": "Tron", "sol": "Solana"}
COINS = {"usdt": "USDT", "usdc": "USDC"}
DAILY_COLS = [f"{c}_{k}" for c in COINS for k in CHAINS] + [f"tot_{k}" for k in CHAINS]
USDT_ETH = "0xdAC17F958D2ee523a2206206994597C13D831ec7"; USDC_ETH = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT_TRON = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"   # Dec 9: the address was mistyped (TronGrid answered 400 "valid account address required")
ZERO = "0x0000000000000000000000000000000000000000"
DAILY_EVERY = 2 * H; MAX_PAGES = 3; BACKFILL = 7 * DAY; BUDGET = 25.0
_deadline = [0.0]

def _left(): return _deadline[0] - time.time()

NO_RETRY_429 = ("trongrid.io",)

def _is_429(e):
    return getattr(getattr(e, "response", None), "status_code", None) == 429          # the HTTP status, not the text (a block number or amount may contain "429")

def _http_json(url, params=None, headers=None, timeout=15, tries=3):
    """GET json with retries and backoff; never waits past the run's time budget"""
    err = None
    for i in range(tries):
        if _left() < 2: raise TimeoutError("stablecoin time budget used up")
        try:
            r = S.get(url, params=params, headers=headers, timeout=min(timeout, max(2, _left()))); r.raise_for_status(); return r.json()
        except Exception as e:
            err = e
            if _is_429(e) and any(h in url for h in NO_RETRY_429): raise            # Dec 13: retrying a rate limit at once only makes it longer; the caller backs off and resumes next run
            time.sleep(min(1.5 * 2 ** i, max(0, _left() - 2)))
    raise err

# ── meta ────────────────────────────────────────────────────────────────────
def _meta():
    try: return json.load(open(KEEP("stables_meta.json")))
    except Exception: return {}
def _save_meta(m):
    os.makedirs(KEEP(""), exist_ok=True); json.dump(m, open(KEEP("stables_meta.json") + ".tmp", "w")); os.replace(KEEP("stables_meta.json") + ".tmp", KEEP("stables_meta.json"))
def _save(df, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); df.to_parquet(path + ".tmp", index=False); os.replace(path + ".tmp", path)

# ── a) daily supply (DefiLlama) ─────────────────────────────────────────────────
def _series(rows):
    """DefiLlama chart rows -> Series (day start -> USD). Rows without a finite positive total are skipped, never turned into 0"""
    out = {}
    for x in rows or []:
        try:
            v = (x.get("totalCirculatingUSD") or x.get("totalCirculating") or {}).get("peggedUSD"); v = float(v); d = int(x["date"]) // DAY * DAY
        except Exception: continue
        if np.isfinite(v) and v > 0: out[d] = v
    return pd.Series(out, dtype="float64").sort_index()

def merge_daily(old, fresh):
    """old table (or None) + fresh wide table of validated series -> merged table. History is only ever extended or corrected, never shrunk"""
    if old is None or old.empty: return fresh.sort_values("t").reset_index(drop=True)
    o = old.set_index("t").sort_index(); f = fresh.set_index("t").sort_index(); idx = o.index.union(f.index); out = pd.DataFrame(index=idx)
    for c in o.columns.union(f.columns):
        oc = o[c].reindex(idx) if c in o else pd.Series(np.nan, index=idx)
        if c not in f: out[c] = oc; continue
        fc = f[c].reindex(idx); ref = oc.where(oc.notna(), oc.ffill())      # for a new day: the last older value
        ratio = fc / ref
        ok = fc.notna() & np.isfinite(fc) & (fc > 0) & (ref.isna() | ((ratio >= 0.5) & (ratio <= 2.0)))     # implausible jump: keep what we had
        out[c] = fc.where(ok, oc)
    out = out.dropna(how="all"); out.index.name = "t"; return out.reset_index()

def update_daily(log=print):
    m = _meta()
    if time.time() - m.get("daily_at", 0) < DAILY_EVERY and os.path.exists(KEEP("stables_daily.parquet")): return {"fresh": True}
    ids = {"usdt": 1, "usdc": 2}
    try:                                                   # resolve ids by symbol (falls back to DefiLlama's 1 and 2)
        for a in _http_json(f"{LLAMA}/stablecoins", {"includePrices": "true"}).get("peggedAssets", []):
            for k, sym in COINS.items():
                if a.get("symbol") == sym and a.get("name") in ("Tether", "USD Coin"): ids[k] = int(a["id"])
    except Exception as e: log(f"   stablecoins: id list failed, using defaults ({str(e)[:60]})")
    cols = {}; errs = []
    jobs = [(f"{c}_{k}", ch, ids[c]) for c in COINS for k, ch in CHAINS.items()] + [(f"tot_{k}", ch, None) for k, ch in CHAINS.items()]
    for name, ch, sid in jobs:
        try:
            s = _series(_http_json(f"{LLAMA}/stablecoincharts/{ch or 'all'}", {"stablecoin": sid} if sid else None, timeout=25))
            if len(s) < 100: errs.append(f"{name}: only {len(s)} rows"); continue
            cols[name] = s
        except Exception as e: errs.append(f"{name}: {str(e)[:50]}")
    if not cols: return {"error": "; ".join(errs[:3]) or "empty"}
    fresh = pd.DataFrame(cols); fresh.index.name = "t"; fresh = fresh.reset_index()
    path = KEEP("stables_daily.parquet")
    try: old = pd.read_parquet(path)
    except Exception: old = None
    new = merge_daily(old, fresh)
    key = "usdt_all" if "usdt_all" in new else "tot_all"
    days = new.t.values; gaps = int(((days.max() - days.min()) // DAY + 1) - len(days)) if len(days) else 0
    bad = [c for c in ("usdt_all", "usdc_all", "tot_all") if c in new and not (new[c].dropna().iloc[-1:] > 0).all()]
    if bad or len(new) < (len(old) if old is not None else 0): return {"error": f"refused to write (bad {bad}, rows {len(new)})"}   # never replace history by a worse table
    _save(new, path); m["daily_at"] = int(time.time()); _save_meta(m)
    log(f"stables daily: {len(new)} days, {len(cols)}/{len(jobs)} series" + (f", errors {errs[:3]}" if errs else ""))
    return {"days": int(len(new)), "series": len(cols), "gapDays": gaps, "newest": int(new.t.max()), **({"partial": errs[:4]} if errs else {})}

# ── b) mints / burns ─────────────────────────────────────────────────────────────
def _rotl(x, n): return ((x << n) | (x >> (64 - n))) & 0xFFFFFFFFFFFFFFFF
_RC = [0x1, 0x8082, 0x800000000000808a, 0x8000000080008000, 0x808b, 0x80000001, 0x8000000080008081, 0x8000000000008009, 0x8a, 0x88, 0x80008009, 0x8000000a,
       0x8000808b, 0x800000000000008b, 0x8000000000008089, 0x8000000000008003, 0x8000000000008002, 0x8000000000000080, 0x800a, 0x800000008000000a,
       0x8000000080008081, 0x8000000000008080, 0x80000001, 0x8000000080008008]
_ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
def keccak256(b):
    """Ethereum's keccak-256 (not hashlib's sha3): used only to derive event topic ids, so no extra dependency is needed"""
    p = bytearray(b) + b"\x01"; p += b"\x00" * (-len(p) % 136); p[-1] |= 0x80; st = [[0] * 5 for _ in range(5)]
    for off in range(0, len(p), 136):
        for i in range(17): st[i % 5][i // 5] ^= int.from_bytes(p[off + 8 * i: off + 8 * i + 8], "little")
        for rc in _RC:
            c = [st[x][0] ^ st[x][1] ^ st[x][2] ^ st[x][3] ^ st[x][4] for x in range(5)]; d = [c[(x - 1) % 5] ^ _rotl(c[(x + 1) % 5], 1) for x in range(5)]
            st = [[st[x][y] ^ d[x] for y in range(5)] for x in range(5)]
            bb = [[0] * 5 for _ in range(5)]
            for x in range(5):
                for y in range(5): bb[y][(2 * x + 3 * y) % 5] = _rotl(st[x][y], _ROT[x][y])
            st = [[bb[x][y] ^ (~bb[(x + 1) % 5][y] & bb[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]; st[0][0] ^= rc
    return b"".join(st[i % 5][i // 5].to_bytes(8, "little") for i in range(4))
TOPIC_ISSUE = "0x" + keccak256(b"Issue(uint256)").hex(); TOPIC_REDEEM = "0x" + keccak256(b"Redeem(uint256)").hex()

def _agg(events):
    """[(t, coin, chain, kind, usd)] -> hourly table"""
    if not events: return pd.DataFrame(columns=["t", "coin", "chain", "minted_usd", "burned_usd", "net_usd", "n_mint", "n_burn"])
    d = pd.DataFrame(events, columns=["t", "coin", "chain", "kind", "usd"]); d = d[np.isfinite(d.usd) & (d.usd >= 0) & (d.usd < 1e11)]
    d["t"] = d.t // H * H; d["m"] = np.where(d.kind == "mint", d.usd, 0.0); d["b"] = np.where(d.kind == "mint", 0.0, d.usd); d["nm"] = (d.kind == "mint").astype(int); d["nb"] = 1 - d["nm"]
    g = d.groupby(["t", "coin", "chain"], as_index=False).agg(minted_usd=("m", "sum"), burned_usd=("b", "sum"), n_mint=("nm", "sum"), n_burn=("nb", "sum"))
    g["net_usd"] = g.minted_usd - g.burned_usd; return g[["t", "coin", "chain", "minted_usd", "burned_usd", "net_usd", "n_mint", "n_burn"]]

def _eth(params, key):
    j = _http_json("https://api.etherscan.io/v2/api", {"chainid": 1, **params, "apikey": key})
    r = j.get("result")
    if isinstance(r, str):                                   # "No transactions found" / "No records found" = empty; anything else is an error message
        if "no " in r.lower() and "found" in r.lower(): return []
        raise RuntimeError(f"etherscan: {r[:60]}")
    return r or []

def _eth_pages(fn, t_from, now):
    """pages (1000 rows, oldest first) up to MAX_PAGES; returns events and the time up to which this source is complete"""
    ev = []; cov = now // H * H
    for page in range(1, MAX_PAGES + 1):
        rows = fn(page)
        for r in rows: ev.append(r)
        if len(rows) < 1000: return ev, cov
        time.sleep(0.25)
    last = max(int(r["_t"]) for r in ev) if ev else t_from
    return ev, last // H * H                                  # more pages exist: complete only before the last event's hour

def fetch_eth(key, t_from, now, log=print):
    """USDT + USDC on Ethereum from t_from. Returns {stream: (events, covered_until)}"""
    blk = _http_json("https://api.etherscan.io/v2/api", {"chainid": 1, "module": "block", "action": "getblocknobytime", "timestamp": int(t_from), "closest": "before", "apikey": key})
    b0 = int(blk["result"]) if str(blk.get("result", "")).isdigit() else None
    if b0 is None: raise RuntimeError("etherscan: block lookup failed")
    out = {}
    def tokentx(contract, coin):
        def page(p):
            rows = _eth({"module": "account", "action": "tokentx", "contractaddress": contract, "address": ZERO, "startblock": b0, "endblock": 99999999, "page": p, "offset": 1000, "sort": "asc"}, key)
            for r in rows: r["_t"] = int(r["timeStamp"])
            time.sleep(0.25); return rows
        rows, cov = _eth_pages(page, t_from, now); ev = []
        for r in rows:
            usd = int(r["value"]) / 1e6
            if r["from"].lower() == ZERO and r["to"].lower() != ZERO: ev.append((r["_t"], coin, "eth", "mint", usd))
            elif r["to"].lower() == ZERO and r["from"].lower() != ZERO: ev.append((r["_t"], coin, "eth", "burn", usd))
        return ev, cov
    def logs(topic, kind, coin):
        def page(p):
            rows = _eth({"module": "logs", "action": "getLogs", "address": USDT_ETH, "topic0": topic, "fromBlock": b0, "toBlock": "latest", "page": p, "offset": 1000}, key)
            for r in rows: r["_t"] = int(r["timeStamp"], 16)
            time.sleep(0.25); return rows
        rows, cov = _eth_pages(page, t_from, now)
        return [(r["_t"], coin, "eth", kind, int(r["data"], 16) / 1e6) for r in rows if r.get("data", "0x") not in ("0x", "")], cov
    out["usdc_eth"] = tokentx(USDC_ETH, "usdc")
    parts = [tokentx(USDT_ETH, "usdt"), logs(TOPIC_ISSUE, "mint", "usdt"), logs(TOPIC_REDEEM, "burn", "usdt")]   # Tether also issues / redeems through its own events
    out["usdt_eth"] = ([e for p in parts for e in p[0]], min(p[1] for p in parts))
    return out

TRON_NOTE = "Tron rate-limited, resumes next run; a free TronGrid key (TRONGRID_KEY secret) removes the limit"
TRON_NOTE_KEYED = "Tron rate-limited even with the TronGrid key, resumes next run"
TRON_PAUSE_KEYLESS, TRON_PAUSE_KEYED = 1.5, 0.3       # polite pacing between pages (free TronGrid: about 1 request a second without a key)
LIMITED = {}                                          # set by fetch_tron when it stopped early: {"why": "429" | "time", "keyed": bool}

def fetch_tron(key, t_from, now, log=print):
    """USDT on Tron: the contract's Issue / Redeem events (TronGrid). Dec 13: paced politely; if TronGrid says 429 (rate limit) or the run's
    time is up, what was fetched is KEPT and the coverage stops at the last complete hour, so the next run resumes from there (coverage is never
    lost and the run never fails). The key (env TRONGRID_KEY, sent as header TRON-PRO-API-KEY) is never logged."""
    hd = {"TRON-PRO-API-KEY": key} if key else None; ev = []; covs = []; LIMITED.pop("tron", None)
    for name, kind in (("Issue", "mint"), ("Redeem", "burn")):
        fp = None; cov = now // H * H; got = []; stop = None
        for page in range(MAX_PAGES if key else 2):
            p = {"event_name": name, "min_block_timestamp": int(t_from * 1000), "order_by": "block_timestamp,asc", "limit": 200, "only_confirmed": "true"}
            if fp: p["fingerprint"] = fp
            try:
                try: j = _http_json(f"https://api.trongrid.io/v1/contracts/{USDT_TRON}/events", p, hd)
                except Exception as e:                           # Dec 9: a key TronGrid does not accept (e.g. a TronScan key) -> keyless, not a failure
                    if not hd or "401" not in str(e): raise
                    log("   stables mints: the Tron key is not a TronGrid key (401); continuing keyless"); hd = None; key = None
                    j = _http_json(f"https://api.trongrid.io/v1/contracts/{USDT_TRON}/events", p, hd)
                if not j.get("success", True) and "data" not in j: raise RuntimeError("trongrid: " + str(j)[:60])
            except (TimeoutError, requests.exceptions.Timeout): stop = "time"; break
            except Exception as e:
                if _is_429(e): stop = "429"; break
                if got or ev: stop = "error"; break              # something was fetched: keep it, resume next run (never lose coverage)
                raise
            got += j.get("data", []); fp = (j.get("meta") or {}).get("fingerprint")
            if not fp: break
            time.sleep(TRON_PAUSE_KEYED if key else TRON_PAUSE_KEYLESS)
        else: cov = max((int(x["block_timestamp"]) // 1000 for x in got), default=t_from) // H * H      # pages ran out before the events did
        if stop:                                                  # stopped early: complete only up to the hour before the last event we hold
            cov = max((int(x["block_timestamp"]) // 1000 for x in got), default=t_from) // H * H; LIMITED["tron"] = {"why": stop, "keyed": bool(key)}
            log(f"   stables mints: Tron {name} stopped early ({stop}); kept {len(got)} events, resumes next run")
        covs.append(cov)
        for x in got:
            try: ev.append((int(x["block_timestamp"]) // 1000, "usdt", "tron", kind, int((x.get("result") or {}).get("amount", x.get("result", {}).get("_amount"))) / 1e6))
            except Exception: continue
        if stop: time.sleep(min(TRON_PAUSE_KEYLESS * 2, max(0, _left() - 3)))    # a pause, then the other event type still gets its turn
    return {"usdt_tron": (ev, min(covs))}

def update_mints(log=print, now=None):
    now = int(now or time.time()); m = _meta(); st = m.setdefault("streams", {}); info = {}; path = KEEP("stables_mints.parquet")
    try: tbl = pd.read_parquet(path)
    except Exception: tbl = None
    ekey = os.environ.get("ETHERSCAN_KEY", "").strip(); tkey = (os.environ.get("TRONGRID_KEY") or os.environ.get("TRONSCAN_KEY") or "").strip()      # TRONGRID_KEY (free key from trongrid.io) first; TRONSCAN_KEY is the older name
    jobs = []
    if ekey: jobs.append(("eth", lambda t0: fetch_eth(ekey, t0, now, log), ["usdt_eth", "usdc_eth"]))
    else: log("   stables mints: ETHERSCAN_KEY not set, Ethereum mints/burns skipped"); info["eth"] = {"skipped": "no ETHERSCAN_KEY"}
    jobs.append(("tron", lambda t0: fetch_tron(tkey, t0, now, log), ["usdt_tron"]))
    if not tkey: log("   stables mints: TRONGRID_KEY not set, trying TronGrid keyless (low limits; a free key removes them)")
    for nm, fn, streams in jobs:
        t0 = min([st[s]["covered"] for s in streams if s in st] or [now - BACKFILL]); t0 = max(t0, now - 30 * DAY)
        try: res = fn(t0)
        except Exception as e:
            info[nm] = {"error": f"{type(e).__name__}: {str(e)[:100]}"}; log(f"   ! stables mints {nm}: {e}"); continue
        for s, (ev, cov) in res.items():
            h0 = t0 // H * H; coin, chain = s.split("_"); new = _agg([e for e in ev if e[0] >= h0])
            if tbl is not None: tbl = tbl[~((tbl.coin == coin) & (tbl.chain == chain) & (tbl.t >= h0))]       # the restart hour is re-counted whole
            tbl = pd.concat([x for x in (tbl, new) if x is not None and len(x)], ignore_index=True) if (len(new) or tbl is not None) else None
            old = st.get(s, {"since": h0, "covered": h0})
            st[s] = {"since": old["since"], "covered": int(cov) if cov >= h0 else old["covered"]}
            info[nm] = {**info.get(nm, {}), s: {"events": len(ev), "covered": int(cov)}}
        if nm == "tron" and LIMITED.get("tron"):                         # Dec 13: say it plainly (health and dashboard show this text)
            lim = LIMITED["tron"]; info[nm]["rateLimited"] = True
            info[nm]["note"] = (TRON_NOTE_KEYED if lim["keyed"] else TRON_NOTE) if lim["why"] == "429" else "Tron stopped on an error, resumes next run" if lim["why"] == "error" else "Tron paused (the run's time was used up), resumes next run"
    if tbl is not None and len(tbl):
        tbl = tbl.sort_values(["t", "coin", "chain"]).drop_duplicates(["t", "coin", "chain"], keep="last").reset_index(drop=True)
        _save(tbl, path); info["rows"] = int(len(tbl))
    m["streams"] = st; m["mints_at"] = now; _save_meta(m)
    return info

def update(log=print):
    """hourly entry point (called from rm/run.py through safe()): <= BUDGET seconds, never raises for network trouble"""
    _deadline[0] = time.time() + BUDGET; out = {}
    for nm, fn in (("daily", update_daily), ("mints", update_mints)):
        t0 = time.time()
        try: out[nm] = fn(log=log)
        except Exception as e: out[nm] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}; log(f"   ! stables {nm}: {e}")
        out[nm]["secs"] = round(time.time() - t0, 1)
    return out

# ── witness columns ──────────────────────────────────────────────────────────────
def _z(x, n):
    return (x - x.rolling(n, min_periods=max(10, n // 4)).mean()) / (x.rolling(n, min_periods=max(10, n // 4)).std() + 1e-12)

def build(daily, mints, meta, ts):
    """-> {column: hourly array over ts}. daily / mints are the stored tables (either may be None); every value is lagged (1 day / 1 hour)"""
    out = {}
    def _daily_to_hourly(ts_, t_, v_):                    # day d usable from d + 1 day; held for at most 4 days, then missing (never a frozen old value)
        from .witnesses import _daily_to_hourly as f
        t_ = np.asarray(t_); v_ = np.asarray(v_, float); k = np.isfinite(v_); t_, v_ = t_[k], v_[k]
        if not len(t_): return np.full(len(ts_), np.nan)
        v = f(ts_, t_, v_); age = f(ts_, t_, np.asarray(t_, float)); return np.where(ts_ - age <= 5 * DAY, v, np.nan)
    if daily is not None and len(daily):
        d = daily.sort_values("t").drop_duplicates("t").set_index("t")
        d = d.reindex(np.arange(d.index.min(), d.index.max() + DAY, DAY))           # a missing day stays NaN (no fill)
        for c in ("usdt", "usdc"):
            col = f"{c}_all"
            if col not in d: continue
            v = d[col]
            for n in (1, 7, 30): out[f"w_f_{c}{n}"] = _daily_to_hourly(ts, v.index.values, _z(v.pct_change(n, fill_method=None), 90).values)
        if "tot_all" in d:
            for k in ("eth", "tron", "sol"):
                if f"tot_{k}" in d:
                    sh = d[f"tot_{k}"] / d["tot_all"]; out[f"w_f_sh{k}7"] = _daily_to_hourly(ts, sh.index.values, _z(sh - sh.shift(7), 90).values)
    if mints is not None and len(mints):
        st = (meta or {}).get("streams", {})
        grid = np.arange(int(mints.t.min()), int(max(mints.t.max(), max([s.get("covered", 0) for s in st.values()] or [0]))) + H, H)
        def net(streams, chain_filter):
            ok = [s for s in streams if s in st]
            if len(ok) < len(streams): return None
            lo = max(st[s]["since"] for s in ok); hi = min(st[s]["covered"] for s in ok)        # hour buckets in [lo, hi) are fully known
            x = mints[(mints.chain == chain_filter) & (mints.coin.isin([s.split("_")[0] for s in ok]))].groupby("t").net_usd.sum().reindex(grid).fillna(0.0)
            x[(grid < lo) | (grid >= hi)] = np.nan; return x
        for tag, streams, ch, wins in (("e", ["usdt_eth", "usdc_eth"], "eth", (1, 6, 24)), ("t", ["usdt_tron"], "tron", (6, 24))):
            x = net(streams, ch)
            if x is None or x.notna().sum() < 24: continue
            for n in wins:
                r = x.rolling(n, min_periods=n).sum(); z = _z(r, 24 * 30)
                out[f"w_f_{tag}mint{n}"] = pd.Series(z.values, index=grid + H).reindex(ts).values      # bucket h is usable from h + 1 hour (it ends then); no fill beyond what is known
    return out

def features(P, ts, put, log=print):
    """called from witnesses.panel_extras: adds the w_f_* stablecoin columns (market-wide, same for every coin)"""
    def rd(n):
        try: return pd.read_parquet(KEEP(n))
        except Exception: return None
    try: meta = json.load(open(KEEP("stables_meta.json")))
    except Exception: meta = {}
    d, mn = rd("stables_daily.parquet"), rd("stables_mints.parquet")
    for k, v in build(d, mn, meta, ts).items(): put(k, v)
