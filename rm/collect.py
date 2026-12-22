"""COLLECTORS: data gathered NOW so it has history when the next build starts using it.
Nothing here changes any decision yet. Every source is optional, time-boxed and failure-contained.
  rec      our own server's minute recorder (order-book depth, live funding, liquidations) -> hourly tables
  macro    the outside world, daily: Nasdaq-100, S&P 500, VIX, US 10-year yield, dollar index (FRED, free, full history)
  onchain  exchange inflows / outflows / exchange balances and active addresses for BTC and ETH (Coin Metrics community, free)
  whales   what the 50 largest Hyperliquid accounts hold right now, per coin (public on-chain positions)
  news     crypto, macro, geopolitics and regulation headlines (public RSS feeds and Google News searches, free)"""
import os, io, json, time, gzip, datetime as dt
import numpy as np, pandas as pd, requests
from . import config as C

S = requests.Session(); S.headers["User-Agent"] = "research-machine/1.0"
RAW = lambda name: f"{C.DATA_DIR}/raw/{name}"
KEEP = lambda name: f"{C.STATE_DIR}/collect/{name}"        # hourly snapshots that cannot be re-downloaded live in the saved memory
H = 3600

def _ts(x):
    """dates/times -> unix seconds, whatever resolution pandas picks"""
    return ((pd.to_datetime(x, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1s")).astype("int64")

def _save(df, path):
    df.to_parquet(path + ".tmp", index=False); os.replace(path + ".tmp", path)

def _merge(path, new, keys):
    if os.path.exists(path):
        try: new = pd.concat([pd.read_parquet(path), new])
        except Exception: pass
    return new.drop_duplicates(keys, keep="last").sort_values(keys).reset_index(drop=True)

# ── own server recorder ───────────────────────────────────────────────────────────────────────────
# owner, Dec 8: the recorder now also keeps Binance depth at 0.2/0.5/1/2(/5)% for 73 coins, Bybit and OKX books for the top 20 ("depth_x")
# and Bybit / OKX liquidations ("liq_x"). A band is only "covered" when the fetched levels reach that far (row field cov, basis points).
BANDS = (("02", 20), ("05", 50), ("1", 100), ("2", 200), ("5", 500))          # tag, width in basis points

def agg_depth(df, keys):
    """minute rows -> hourly: mean book near the price, spread, how lopsided it is. Covered-only imbalances (imb02c ... imb5c) use only the
    minutes where the book reached the band, so a book cut short by the depth limit never passes for a thin one. Hours without rows are absent (NaN later)."""
    df = df.copy()
    for c in ("spr", "mid", "b02", "a02", "b05", "a05", "b1", "a1", "b2", "a2", "b5", "a5", "cov"):
        if c not in df: df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    ok = lambda thr: df["cov"] >= thr                                             # NaN cov (older rows) -> not covered
    for tag, thr in BANDS:
        for side in "ba": df[f"{side}{tag}c"] = df[f"{side}{tag}"].where(ok(thr))
    df["d05c"] = (df.b05 + df.a05).where(ok(50)); df["front"] = np.log(((df.b02 + df.a02) / (df.b05 + df.a05)).replace(0, np.nan).where(ok(50)))   # money within 0.5%: size, and how much of it sits within 0.2%
    cols = {c: (c, "mean") for c in ("d05c", "front")}; cols.update({c: (c, "mean") for c in ["spr", "b02", "a02", "b05", "a05", "b1", "a1", "b2", "a2", "b5", "a5", "cov"] + [f"{s}{t}c" for t, _ in BANDS for s in "ba"]})
    g = df.groupby(keys + ["h"]).agg(**cols, n=("mid", "size")).reset_index()
    g["imb1"] = (g.b1 - g.a1) / (g.b1 + g.a1).replace(0, np.nan)
    for tag, _ in BANDS:
        g[f"imb{tag}c"] = (g[f"b{tag}c"] - g[f"a{tag}c"]) / (g[f"b{tag}c"] + g[f"a{tag}c"]).replace(0, np.nan)
        g = g.drop(columns=[f"b{tag}c", f"a{tag}c"])
    return g

def agg_liq(df, keys):
    return df.groupby(keys + ["h"]).agg(liqL=("long", "sum"), liqS=("short", "sum"), liqN=("n", "sum")).reset_index()

def _rec_get(url, params, key, tries=3):
    """one recorder request with retries and backoff (the own server may be busy or restarting)"""
    for i in range(tries):
        try:
            r = S.get(url, params=params, headers={"x-relay-key": key}, timeout=60)
            if r.status_code in (200, 404, 400): return r        # 404 = no file that day, 400 = an older server that does not know this kind
        except Exception:
            if i == tries - 1: raise
        time.sleep(1.5 * (i + 1))
    return r

def rec(log=print):
    url = os.environ.get("RM_OWN_RELAY", ""); key = os.environ.get("RM_RELAY_KEY", "")
    if not url or not key: return {"skipped": "no own server configured"}
    base = url.split("/api/")[0]; out = {}
    st = S.get(base + "/rec/status", headers={"x-relay-key": key}, timeout=20).json()
    out["status"] = {k: st.get(k) for k in ("writes", "errors", "lastError", "ws", "liqMsgs", "uptimeMin", "node", "sys", "venues")}
    today = dt.datetime.utcnow().date(); os.makedirs(KEEP(""), exist_ok=True)
    for kind in ("depth", "funding", "liq", "depth_x", "liq_x"):
      try:                                                          # one kind failing never stops the others
        rows = []; path = KEEP(f"rec_{kind}.parquet")
        since = 0                                                   # only download what we do not have yet (the last stored hour is rebuilt whole)
        if os.path.exists(path):
            try: since = int(pd.read_parquet(path, columns=["t"]).t.max())
            except Exception: since = 0
        days = [d for d in (today - dt.timedelta(days=1), today) if since == 0 or d >= dt.datetime.utcfromtimestamp(since).date()]
        for d in days:
            r = _rec_get(base + "/rec/get", {"day": d.isoformat(), "kind": kind, "since": since}, key)
            if r.status_code == 200 and r.text.strip():
                for l in r.text.splitlines():
                    if l.strip():
                        try: rows.append(json.loads(l))
                        except Exception: pass                      # a half-written last line
        if not rows: out[kind] = 0; continue
        df = pd.DataFrame(rows); df["h"] = (df.t // H * H).astype("int64")
        if kind == "depth": g = agg_depth(df, ["c"])                # hourly: average book near the price, spread, and how lopsided it is
        elif kind == "depth_x": g = agg_depth(df, ["c", "venue"])
        elif kind == "funding":
            if "next" not in df.columns: df["next"] = np.nan          # Dec 22: the hour of the next settlement (some coins settle every 4 h, not 8 h: rm/calmtrend.py)
            g = df.groupby(["c", "h"]).agg(fr=("fr", "last"), prem=("mark", "last"), idx=("index", "last"), next=("next", "last")).reset_index()
            g["prem"] = (g.prem / g.idx - 1) * 1e4; g = g.drop(columns="idx")          # mark vs index, basis points
        elif kind == "liq": g = agg_liq(df, ["c"])
        else: g = agg_liq(df, ["c", "venue"])
        g = g.rename(columns={"c": "coin", "h": "t"})
        _save(_merge(path, g, ["coin", "venue", "t"] if kind.endswith("_x") else ["coin", "t"]), path); out[kind] = int(len(g))
      except Exception as e: out[kind] = {"error": f"{type(e).__name__}: {str(e)[:100]}"}; log(f"   recorder {kind}: {e}")
    log(f"recorder: {out}"); return out

# ── outside world (daily) ─────────────────────────────────────────────────────────────────────────
FRED = {"ndx": "NASDAQ100", "spx": "SP500", "vix": "VIXCLS", "us10y": "DGS10", "dxy": "DTWEXBGS",
        "walcl": "WALCL", "rrp": "RRPONTSYD", "tga": "WTREGEN"}      # US net liquidity = Fed balance sheet - reverse repo - Treasury account (owner, Nov 17)
def macro(log=print):
    path = RAW("macro.parquet")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 6 * H: return {"fresh": True}
    cols = {}
    for name, sid in FRED.items():
        try:
            r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": sid}, timeout=60, headers={"User-Agent": "curl/8.5.0"}); r.raise_for_status()   # FRED's CSV endpoint answers plain HTTP clients
            x = pd.read_csv(io.StringIO(r.text)); x.columns = ["date", name]
            cols[name] = pd.to_numeric(x[name], errors="coerce").values; cols.setdefault("_d", {})[name] = x.date.values
        except Exception as e: log(f"   macro {name}: {e}")
    frames = [pd.DataFrame({"date": cols["_d"][n], n: cols[n]}).set_index("date") for n in FRED if n in cols]
    if not frames: return {"error": "no series"}
    df = pd.concat(frames, axis=1).reset_index(); df["t"] = _ts(df.date); df = df.drop(columns="date")
    df = df.sort_values("t").reset_index(drop=True); _save(df, path); log(f"macro: {len(df)} days, last {pd.to_datetime(df.t.max(), unit='s').date()}")
    return {"days": int(len(df)), "series": [n for n in FRED if n in cols]}

def onchain(log=print):
    path = RAW("onchain.parquet")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 6 * H: return {"fresh": True}
    rows, nxt = [], None
    params = {"assets": "btc,eth", "metrics": "FlowInExNtv,FlowOutExNtv,SplyExNtv,AdrActCnt", "frequency": "1d", "page_size": 10000, "start_time": "2020-01-01"}
    url = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
    for _ in range(10):
        r = S.get(nxt or url, params=None if nxt else params, timeout=60); r.raise_for_status(); j = r.json()
        rows += j.get("data", []); nxt = j.get("next_page_url")
        if not nxt: break
    df = pd.DataFrame(rows)
    if df.empty: return {"error": "empty"}
    keep = ["asset", "time", "FlowInExNtv", "FlowOutExNtv", "SplyExNtv", "AdrActCnt"]
    df = df[[c for c in keep if c in df.columns]].copy(); df["t"] = _ts(df.time); df = df.drop(columns="time")
    for c in df.columns:
        if c not in ("asset", "t"): df[c] = pd.to_numeric(df[c], errors="coerce")
    _save(df, path); log(f"on-chain: {len(df)} rows"); return {"rows": int(len(df))}

# ── Hyperliquid whales (hourly snapshot) ──────────────────────────────────────────────────────────
def whales(log=print, top=50):
    os.makedirs(KEEP(""), exist_ok=True); lb = KEEP("hl_top.json")
    from .compass import _age, _stamp                     # (a file's own clock is reset by the memory restore: keep the refresh time in stamps.json)
    if not os.path.exists(lb) or _age("whale_leaderboard") > 24 * H:                # the leaderboard file is ~40 MB: once a day
        r = S.get("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard", timeout=120); r.raise_for_status()
        rows = r.json().get("leaderboardRows", [])
        rows.sort(key=lambda x: -float(x.get("accountValue") or 0))
        json.dump([x["ethAddress"] for x in rows[:top]], open(lb, "w")); _stamp("whale_leaderboard")
    addrs = json.load(open(lb)); t = int(time.time()) // H * H; agg = {}; ok = 0
    for a in addrs:
        try:
            st = S.post("https://api.hyperliquid.xyz/info", json={"type": "clearinghouseState", "user": a}, timeout=20).json(); ok += 1
        except Exception: continue
        for p in st.get("assetPositions", []):
            pos = p.get("position", {}); c = pos.get("coin", ""); sz = float(pos.get("szi") or 0); val = float(pos.get("positionValue") or 0)
            c = ("1000" + c[1:]) if c.startswith("k") and c[1:].isupper() else c
            e = agg.setdefault(c, {"wLong": 0.0, "wShort": 0.0, "wNl": 0, "wNs": 0})
            if sz > 0: e["wLong"] += val; e["wNl"] += 1
            elif sz < 0: e["wShort"] += val; e["wNs"] += 1
        time.sleep(0.2)
    df = pd.DataFrame([{"coin": c, "t": t, **v} for c, v in agg.items()])
    if df.empty: return {"error": "no positions"}
    os.makedirs(KEEP(""), exist_ok=True); path = KEEP("hl_whales.parquet"); _save(_merge(path, df, ["coin", "t"]), path)
    log(f"whales: {ok} of {len(addrs)} accounts answered, {len(df)} coins"); return {"accounts": len(addrs), "ok": ok, "coins": int(len(df))}

# ── news (hourly) ─────────────────────────────────────────────────────────────────────────────────
# public RSS feeds (GDELT refuses GitHub's machines). Google News searches cover the outside world (Fed, wars, deals, tariffs).
GN = "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q="
NEWS_FEEDS = {
    "crypto": ["https://cointelegraph.com/rss", "https://decrypt.co/feed", "https://www.theblock.co/rss.xml",
               "https://www.coindesk.com/arc/outboundfeeds/rss/", GN + "bitcoin+OR+crypto+OR+ethereum+when:1d"],
    "macro": ["https://feeds.content.dowjones.io/public/rss/mw_topstories", GN + "%22federal+reserve%22+OR+inflation+OR+nasdaq+OR+%22stock+market%22+when:1d"],
    "geopolitics": [GN + "Iran+OR+China+OR+Russia+OR+tariffs+OR+sanctions+OR+war+OR+ceasefire+when:1d"],
    "regulation": [GN + "SEC+crypto+OR+%22crypto+regulation%22+OR+%22crypto+ban%22+OR+%22bitcoin+ETF%22+when:1d"],
}
def _rss(xml):
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    out = []
    for it in ET.fromstring(xml).iter("item"):
        g = lambda k: (it.findtext(k) or "").strip()
        try: pub = int(parsedate_to_datetime(g("pubDate")).timestamp())
        except Exception: pub = None
        src = it.find("source"); out.append({"title": g("title"), "url": g("link"), "pub": pub, "src": (src.text if src is not None else None)})
    return out

def news(log=print):
    import hashlib
    t = int(time.time()) // H * H; d = KEEP("news"); os.makedirs(d, exist_ok=True)
    # every day's headlines are kept (about 50 KB a day compressed): the shock memory needs years, not weeks
    sp = os.path.join(d, "seen.txt"); seen = set(open(sp).read().split()) if os.path.exists(sp) else set()
    n, ok, bad = 0, 0, []
    with gzip.open(os.path.join(d, f"{dt.datetime.utcnow():%Y-%m-%d}.jsonl.gz"), "at") as f:
        for topic, urls in NEWS_FEEDS.items():
            for u in urls:
                try:
                    r = S.get(u, timeout=20, headers={"User-Agent": "Mozilla/5.0 (research-machine)"}); r.raise_for_status(); items = _rss(r.content); ok += 1
                except Exception as e: bad.append(f"{u.split('/')[2]}: {str(e)[:60]}"); continue
                for a in items:
                    key = hashlib.sha1((a["title"] or a["url"]).lower().encode()).hexdigest()[:16]
                    if key in seen or not a["title"]: continue
                    seen.add(key); f.write(json.dumps({"t": t, "topic": topic, **a}) + "\n"); n += 1
    open(sp, "w").write("\n".join(list(seen)[-20000:]))
    log(f"news: {n} new headlines from {ok} feeds"); return {"headlines": n, "feeds": ok, **({"failed": bad[:5]} if bad else {})}

def run(log=print):
    info = {}
    from . import compass, book, liq, xoi, deribit, collect_more, shocks, feeds_new
    for name, fn in (("stablecoin prices", shocks.collect_stable_px), ("recorder", rec), ("macro", macro), ("onchain", onchain), ("whales", whales), ("news", news), ("compass", compass.run), ("liq", liq.update), ("book", book.update), ("xoi", xoi.update), ("deribit", deribit.record), ("more", collect_more.update), ("new feeds", feeds_new.record)):
        t0 = time.time()
        try: info[name] = fn(log=log)
        except Exception as e: info[name] = {"error": f"{type(e).__name__}: {str(e)[:150]}"}; log(f"   ! collector {name}: {e}")
        info[name] = {**(info[name] or {}), "secs": round(time.time() - t0, 1)}
    return info
