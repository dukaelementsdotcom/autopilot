"""MORE COLLECTORS (owner, Nov 24): the free sources from the data wish-list. Nothing here changes a decision; it only builds history.
Every source is real (public endpoints, no keys), time-boxed and failure-contained: if a source refuses us, the error is recorded in the run's collector report
and NOTHING is invented in its place.
  hourly snapshots (cannot be re-downloaded later)    BTC/ETH dominance, OKX funding + open interest per coin, Polymarket odds on macro/crypto questions
  daily, history downloaded on the first run           DefiLlama stablecoin supply, chain TVL, DEX volume
  weekly, history downloaded on the first run          CFTC Commitments of Traders (Bitcoin and Ether futures, who holds what), with the date it became public
  daily, best effort                                   Spot ETF flows (Farside page; may refuse automated readers: then it simply records the refusal)
Saved in state/collect (kept by the memory) as parquet files."""
import os, re, io, json, time, datetime as dt
import numpy as np, pandas as pd, requests
from .collect import KEEP, S, H, _save, _merge

DAY = 86400
def get(url, params=None, timeout=25, headers=None):
    r = S.get(url, params=params, timeout=timeout, headers=headers); r.raise_for_status(); return r

def _num(x): return pd.to_numeric(x, errors="coerce")

def _due(name, secs):
    from .compass import _age
    return _age(name) > secs

def _done(name):
    from .compass import _stamp
    _stamp(name)

# ── hourly ──────────────────────────────────────────────────────────────────
def dominance(log=print):
    t = int(time.time()) // H * H; row = None; errs = []
    try:
        g = get("https://api.coingecko.com/api/v3/global").json()["data"]
        row = {"src": "coingecko", "btc_dom": g["market_cap_percentage"]["btc"], "eth_dom": g["market_cap_percentage"].get("eth"), "total_mcap_usd": g["total_market_cap"]["usd"], "mcap_chg24": g.get("market_cap_change_percentage_24h_usd")}
    except Exception as e: errs.append(f"coingecko: {str(e)[:80]}")
    if row is None:
        try:
            g = get("https://api.coinpaprika.com/v1/global").json()
            row = {"src": "coinpaprika", "btc_dom": g["bitcoin_dominance_percentage"], "eth_dom": None, "total_mcap_usd": g["market_cap_usd"], "mcap_chg24": g.get("market_cap_change_24h")}
        except Exception as e: errs.append(f"coinpaprika: {str(e)[:80]}")
    if row is None: return {"error": "; ".join(errs)}
    path = KEEP("mk_dominance.parquet"); df = pd.DataFrame([{"t": t, **row}]); out = _merge(path, df, ["t"]); _save(out, path)
    log(f"dominance: BTC {row['btc_dom']:.2f}% ({row['src']})"); return {"rows": int(len(out)), "btc_dom": round(float(row["btc_dom"]), 2), "src": row["src"]}

def venues(log=print):
    t = int(time.time()) // H * H; info = {}
    # Bybit is NOT collected: its API answers 403 to GitHub's machines (tested Nov 24). Bybit funding / open interest still arrive through Coinalyze (xoi).
    try:                                                                       # OKX: open interest for every swap, funding for every swap
        oi = get("https://www.okx.com/api/v5/public/open-interest", {"instType": "SWAP"}).json()["data"]
        fr = get("https://www.okx.com/api/v5/public/funding-rate", {"instId": "ANY"}).json().get("data") or []
        f = {x["instId"]: _num(x.get("fundingRate")) for x in fr}
        rows = [{"t": t, "coin": x["instId"].split("-")[0], "fr": f.get(x["instId"]), "oi_usd": _num(x.get("oiUsd")), "oi_ccy": _num(x.get("oiCcy"))} for x in oi if x["instId"].endswith("-USDT-SWAP")]
        df = pd.DataFrame(rows).sort_values("oi_usd", ascending=False).head(150)
        path = KEEP("ex_okx.parquet"); out = _merge(path, df, ["coin", "t"]); _save(out, path); info["okx"] = {"coins": int(len(df)), "withFunding": int(df.fr.notna().sum()), "rows": int(len(out))}
    except Exception as e: info["okx"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
    log("venues:", json.dumps(info)); return info

POLY_RE = re.compile(r"\b(fed|fomc|rate cut|rate hike|interest rate|inflation|cpi|recession|bitcoin|btc|ethereum|crypto|etf|tariff|trump|treasury|government shutdown|sec )\b", re.I)
def poly_category(q):
    """question -> kind of market (owner, Dec 8): the groups are built from POLY_RE's keywords so unrelated markets are never averaged together"""
    q = (q or "").lower()
    if "recession" in q: return "recession"
    if re.search(r"inflation|\bcpi\b", q): return "inflation"
    if re.search(r"\b(fed|fomc|interest rates?|rate cuts?|rate hikes?)\b", q):
        if re.search(r"no change|unchanged|\bhold", q): return "fed_hold"
        if re.search(r"decrease|\bcuts?\b|lower|reduc", q): return "fed_cut"
        if re.search(r"increase|hike|raise", q): return "fed_hike"
        return "fed_other"
    if re.search(r"\b(bitcoin|btc)\b", q):
        if re.search(r"\b(dip|fall|drop|below|under|crash)\b", q): return "btc_dn"
        if re.search(r"\b(reach|hit|above|exceed|ath|all[- ]time high)\b", q): return "btc_up"
        return "btc_other"
    if re.search(r"\b(ethereum|eth)\b", q): return "eth"
    return "other"

def polymarket(log=print):
    t = int(time.time()) // H * H
    L = get("https://gamma-api.polymarket.com/markets", {"active": "true", "closed": "false", "limit": 300, "order": "volume24hr", "ascending": "false"}).json()
    rows = []
    for m in L:
        q = m.get("question") or ""
        if not POLY_RE.search(q): continue
        try: px = json.loads(m["outcomePrices"]) if isinstance(m.get("outcomePrices"), str) else m.get("outcomePrices")
        except Exception: continue
        if not px: continue
        rows.append({"t": t, "id": str(m.get("id")), "cat": poly_category(q), "question": q[:200], "yes": float(px[0]), "vol24": float(m.get("volume24hr") or 0), "liq": float(m.get("liquidityNum") or m.get("liquidity") or 0), "end": str(m.get("endDate") or "")[:10]})
    if not rows: return {"error": "no matching markets in the response", "markets_seen": len(L)}
    df = pd.DataFrame(rows).sort_values("vol24", ascending=False).head(60); path = KEEP("poly.parquet"); out = _merge(path, df, ["id", "t"]); _save(out, path)
    log(f"polymarket: {len(df)} markets"); return {"markets": int(len(df)), "rows": int(len(out))}

# ── daily / weekly (full history downloaded on the first run) ─────────────────────
DEFI_COLS = ["stable_total", "tvl_all", "tvl_Ethereum", "tvl_Solana", "tvl_Tron", "dex_vol_all", "dex_vol_ethereum", "dex_vol_solana"]
def defillama(log=print):
    rows = []; errs = []
    def add(metric, pairs):
        for d, v in pairs:
            if v is not None and np.isfinite(float(v)): rows.append({"t": int(d) // DAY * DAY, "metric": metric, "value": float(v)})
    try:
        for x in get("https://stablecoins.llama.fi/stablecoincharts/all").json():
            add("stable_total", [(x["date"], (x.get("totalCirculatingUSD") or x.get("totalCirculating") or {}).get("peggedUSD"))])
    except Exception as e: errs.append(f"stablecoins: {str(e)[:80]}")
    try: add("tvl_all", [(x["date"], x["tvl"]) for x in get("https://api.llama.fi/v2/historicalChainTvl").json()])
    except Exception as e: errs.append(f"tvl_all: {str(e)[:80]}")
    for ch in ("Ethereum", "Solana", "Tron", "BSC", "Arbitrum", "Base"):
        try: add(f"tvl_{ch}", [(x["date"], x["tvl"]) for x in get(f"https://api.llama.fi/v2/historicalChainTvl/{ch}").json()])
        except Exception as e: errs.append(f"tvl_{ch}: {str(e)[:60]}")
    for ch in (None, "ethereum", "solana", "bsc", "base", "arbitrum"):
        try:
            u = "https://api.llama.fi/overview/dexs" + (f"/{ch}" if ch else ""); j = get(u, {"excludeTotalDataChart": "false", "excludeTotalDataChartBreakdown": "true"}, timeout=60).json()
            add(f"dex_vol_{ch or 'all'}", [(d, v) for d, v in j.get("totalDataChart", [])])
        except Exception as e: errs.append(f"dex_{ch}: {str(e)[:60]}")
    if not rows: return {"error": "; ".join(errs) or "empty"}
    # one COLUMN per series (the evidence engine reads each numeric column as its own measurement; one mixed 'value' column would average stablecoins with DEX volume = nonsense).
    wide = pd.DataFrame(rows).pivot_table(index="t", columns="metric", values="value", aggfunc="last").reset_index()
    keep = [c for c in DEFI_COLS if c in wide.columns]; wide = wide[["t"] + keep].sort_values("t")
    path = KEEP("defi_daily.parquet"); _save(wide, path)                     # full history downloaded every time, so the file is simply replaced
    log(f"defillama: {len(wide)} days, series {keep}"); return {"days": int(len(wide)), "series": keep, **({"partial": errs[:4]} if errs else {})}

CFTC_COLS = ["open_interest_all", "dealer_positions_long_all", "dealer_positions_short_all", "asset_mgr_positions_long", "asset_mgr_positions_short", "lev_money_positions_long", "lev_money_positions_short",
             "other_rept_positions_long", "other_rept_positions_short", "nonrept_positions_long_all", "nonrept_positions_short_all"]
def cftc(log=print):
    where = "market_and_exchange_names like '%BITCOIN%' OR market_and_exchange_names like '%ETHER%'"
    j = get("https://publicreporting.cftc.gov/resource/gpe5-46if.json", {"$where": where, "$limit": 20000, "$order": "report_date_as_yyyy_mm_dd"}, timeout=90).json()
    if not j: return {"error": "empty answer"}
    d = pd.DataFrame(j)
    d = d[d["market_and_exchange_names"].str.startswith("BITCOIN - CHICAGO MERCANTILE EXCHANGE")]      # ONE contract (the main CME Bitcoin future): mixing 10 different contracts would average unrelated positions
    if d.empty: return {"error": "main CME Bitcoin contract not found in the answer"}
    miss = [c for c in CFTC_COLS if c not in d.columns]
    day = pd.to_datetime(d["report_date_as_yyyy_mm_dd"]).dt.tz_localize("UTC")
    rep = (day - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1s")
    out = pd.DataFrame({"t": rep + 3 * DAY + 20 * H + 1800, "market": d["market_and_exchange_names"].str.slice(0, 60)})
    # reports describe Tuesday but come out Friday ~3:30pm ET (~20:30 UTC): 't' IS the moment it became public, so nothing can use a row early (the evidence engine adds another day on top)
    for c in CFTC_COLS[:8]:                                           # the 8 columns the evidence engine reads (it takes the first 8 numeric columns)
        if c in d.columns: out[c] = _num(d[c].values)
    path = KEEP("cftc.parquet"); res = out.drop_duplicates(["t", "market"]).sort_values(["t", "market"]); _save(res, path)   # full history every time: replaces the older file stamped by report date
    log(f"cftc: {len(out)} rows, markets {sorted(out.market.unique())[:4]}"); return {"rows": int(len(res)), "markets": int(res.market.nunique()), "newestPublic": str(pd.to_datetime(int(res.t.max()), unit="s"))[:16], **({"missingColumns": miss} if miss else {})}

ETF_TICKER = re.compile(r"^[A-Z]{3,5}$")     # real spot ETF tickers (IBIT, FBTC, GBTC, ARKB, BITB, HODL, ETHA, ...); percentages and "Unnamed" headers are not

def _ticker_of(c):
    """the page's headers are tuples like ('Unnamed: 1_level_0', 'IBIT', '0.25%'): the ticker is the element that looks like one (the fee is the last)"""
    if isinstance(c, tuple):
        for x in c:
            if ETF_TICKER.match(str(x).strip()): return str(x).strip()
        return str(c[-1]).strip()
    return str(c).strip()

def _etf_table(tabs):
    """the flow table is the one with the most real ETF tickers as column headers (not simply the longest table, which picked a share table)"""
    best = None
    for tab in tabs:
        cols = [_ticker_of(c) for c in tab.columns]
        real = [c for c in cols if ETF_TICKER.match(c)]
        if len(real) >= 3 and (best is None or len(real) > len(best[1])): best = (tab, real)
    return best

# NewHedge spot BTC ETF flows (owner, Dec 3: paper trading; the paid plan follows once it earns money). Terms on the provider's page
# say "informational, research, and non-commercial use only": this is recorded here so the use stays visible. One request per issuer
# metric; a US trading day is stamped 00:00 UTC and can be revised for 7 days (the merge keeps the newest value). The table is daily
# totals per coin, so the witness reads one value per day, known the day after (the witness lags one day plus one hour).
NH_BASE = "https://newhedge.io/api/v2/metrics/spot-bitcoin-etf-flows"
NH_ISSUERS = ["ibit", "gbtc", "fbtc", "arkb", "bitb", "ezbc", "btcw", "btco", "brrr", "hodl", "msbt"]   # the btc_ metric is left out: it may already be the total
def etf(log=print):
    key = os.environ.get("NEWHEDGE_KEY", "")
    if not key: return {"error": "NEWHEDGE_KEY is not set; nothing written"}
    import requests
    hdr = {"Authorization": f"Bearer {key}", "Accept": "application/json"}; rows = []; got = []
    for iss in NH_ISSUERS:
        try:
            r = requests.get(f"{NH_BASE}/{iss}_etf_spot_flows_usd", params={"resolution": "1d"}, headers=hdr, timeout=40)
            if r.status_code != 200: log(f"   ! etf/{iss}: HTTP {r.status_code}"); continue
            data = r.json(); data = data.get("data", data) if isinstance(data, dict) else data
            for ts, v in data:
                if v is None: continue
                rows.append({"t": int(ts) // 1000, "iss": iss, "flow_usd": float(v)})
            got.append(iss)
        except Exception as e: log(f"   ! etf/{iss}: {type(e).__name__}: {str(e)[:120]}")
    if not rows: return {"error": "NewHedge returned no ETF rows; nothing written"}
    df = pd.DataFrame(rows); daily = df.groupby("t", as_index=False).flow_usd.sum()
    daily["flow_musd"] = daily.flow_usd / 1e6; daily["coin"] = "BTC"; daily = daily[["t", "coin", "flow_musd"]]
    path = KEEP("etf_flows.parquet"); out = _merge(path, daily, ["t", "coin"]).sort_values(["coin", "t"]).reset_index(drop=True)
    _save(out, path)
    log(f"etf flows: {len(daily)} days from {len(got)} issuers"); return {"rows": int(len(out)), "issuers": got, "newest": str(pd.to_datetime(int(out.t.max()), unit="s").date())}

def _aggflow_run(log=print):
    from .aggflow import run
    return run(log=log)

def update(log=print):
    info = {}
    # owner, Dec 8: ETF flows parked (no free source) -> the "etf" job is not run; see livew.PARKED_DATA
    jobs = [("dominance", dominance, 0), ("venues", venues, 0), ("polymarket", polymarket, 0), ("defillama", defillama, 20 * H), ("cftc", cftc, 20 * H), ("aggflow", _aggflow_run, H)]
    for name, fn, every in jobs:
        if every and not _due("more_" + name, every): continue
        t0 = time.time()
        try:
            r = fn(log=log); info[name] = r
            if every and not (isinstance(r, dict) and r.get("error")): _done("more_" + name)
        except Exception as e: info[name] = {"error": f"{type(e).__name__}: {str(e)[:150]}"}; log(f"   ! more/{name}: {e}")
        info[name] = {**(info[name] or {}), "secs": round(time.time() - t0, 1)}
    return info
