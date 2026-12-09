"""SCHEDULED MARKET MOVERS (owner, Dec 9): "calendars are very important micro market movers ... not every event has equal weight ...
it's not only events, it's earnings ... we must learn their weighted effects from history ... the Arbiter should be expecting, not reacting".

1. COLLECT (free, kept in the state branch): every scheduled event with its exact UTC time
   - Fed rate decisions (federalreserve.gov meeting calendars, 2017 on; decision 14:00 New York time on the last meeting day)
   - US data releases: CPI, jobs report, PPI, GDP, PCE, retail sales, JOLTS, jobless claims - from FRED's release calendar when the free
     FRED_API_KEY secret is set; without it the jobs report falls back to its rule (first Friday of the month, 08:30 New York)
   - earnings of the stocks that move crypto (NVIDIA, Apple, Microsoft, Alphabet, Amazon, Meta, Tesla, Broadcom, AMD, Netflix, Coinbase,
     MicroStrategy, TSMC, Oracle, Palantir, Robinhood) from Nasdaq's earnings calendar, with the EPS surprise; big IPOs from Nasdaq's IPO calendar
   - the live economic calendar (already collected by Compass) for anything else this week
2. LEARN the weights (never set by hand): for every kind of event, how much bigger BTC's moves are in the hours after it than on a normal
   day at the same hour of the week, shrunk toward "no effect" when there are few examples; and whether the size of the surprise
   (actual vs forecast) pushed the price one way. Published as R['events']['impact'].
3. FEED (no islands): hours-until / hours-since columns for each kind (ev_*) go into the market climate model and the full-data Arbiter,
   which learn on unseen days whether knowing an event is coming improves the odds; the 'events-aware' contestant sizes each trade to the
   learned extra volatility around an event (same expected swing in dollars: calculated risk, not avoidance)."""
import os, re, json, time, datetime as dt, numpy as np, pandas as pd, requests
from . import config as C

H = 3600; DAY = 86400
UA = {"User-Agent": "Mozilla/5.0 (research machine)"}
KEEP = lambda n: f"{C.STATE_DIR}/collect/{n}"
PATH = lambda: KEEP("events.parquet")
NY = "America/New_York"
WATCH = ("NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "AVGO", "AMD", "NFLX", "COIN", "MSTR", "TSM", "ORCL", "PLTR", "HOOD")
FRED = {"cpi": (10, "08:30"), "jobs": (50, "08:30"), "ppi": (46, "08:30"), "gdp": (53, "08:30"), "pce": (54, "08:30"), "retail": (9, "08:30"),
        "jolts": (192, "10:00"), "claims": (180, "08:30")}
COIN_KINDS = ("unlock", "bn_delist", "bn_list")     # these belong to one coin (column 'coin'); everything else moves the whole market
KINDS = ("expiry_q", "expiry_m", "unlock", "bn_delist", "bn_list", "fomc", "cpi", "jobs", "ppi", "gdp", "pce", "retail", "jolts", "claims", "earn_mega", "earn_crypto", "ipo_big", "other_high")
MEGA = {"NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "AVGO", "AMD", "NFLX", "TSM", "ORCL", "PLTR"}
CRYPTO_STOCKS = {"COIN", "MSTR", "HOOD"}
FIRST_YEAR = 2017
EARN_PER_RUN = 25                      # Nasdaq earnings pages fetched per run while the history fills (one request per weekday)
WIN = 72                               # hours-until / hours-since are capped here

def _ny(day, hhmm):
    """New York wall time -> UTC seconds (daylight saving handled)"""
    from zoneinfo import ZoneInfo
    h, m = map(int, hhmm.split(":")); d = dt.datetime(day.year, day.month, day.day, h, m, tzinfo=ZoneInfo(NY))
    return int(d.timestamp())

def _load():
    try: return pd.read_parquet(PATH())
    except Exception: return pd.DataFrame(columns=["t", "kind", "name", "ticker", "actual", "consensus", "surprise", "src", "coin", "size"])

def _save(E):
    os.makedirs(os.path.dirname(PATH()), exist_ok=True)
    if "coin" not in E: E["coin"] = None
    E = E.drop_duplicates(["t", "kind", "name", "coin"]).sort_values("t").reset_index(drop=True); E.to_parquet(PATH(), index=False); return E

def _num(x):
    try: return float(str(x).replace("$", "").replace(",", "").replace("%", "").replace("(", "-").replace(")", "").strip())
    except Exception: return np.nan

# ── collectors ───────────────────────────────────────────────────────────────────────────────────────────────────────────
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1)}
def parse_fomc(html, year):
    """meeting rows of a Fed calendar page: ('March', '18-19*') -> the decision day (the last day). Unscheduled calls are skipped."""
    out = []
    for mon, days in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([A-Za-z/]+)</strong>.*?fomc-meeting__date[^>]*>([0-9\-\* ]+)', html, re.S):
        mon = mon.split("/")[-1].strip().lower(); d = re.findall(r"\d+", days)
        if mon not in MONTHS or not d or "-" not in days: continue           # one-day dates are notation votes / conference calls
        try: out.append(dt.date(year, MONTHS[mon], int(d[-1])))
        except ValueError: continue
    return out

def fomc(log=print):
    rows = []
    try:
        html = requests.get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", headers=UA, timeout=30).text
        for y in range(2021, dt.date.today().year + 2):
            i = html.find(f"{y} FOMC Meetings"); j = html.find(f"{y - 1} FOMC Meetings")
            if i < 0: continue
            seg = html[i:j if j > i else i + 25000]
            rows += parse_fomc(seg, y)
    except Exception as e: log(f"events: Fed calendar failed: {e}")
    for y in range(FIRST_YEAR, 2021):
        try:
            html = requests.get(f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm", headers=UA, timeout=30).text
            for mon, d0, d1 in re.findall(r">\s*([A-Za-z/]+) (\d+)-(\d+) Meeting - " + str(y) + r"\s*<", html):     # "April/May 30-1 Meeting - 2019"
                mon = mon.split("/")[-1].lower()
                if mon in MONTHS: rows.append(dt.date(y, MONTHS[mon], int(d1)))
        except Exception as e: log(f"events: Fed {y} page failed: {e}")
    return [{"t": _ny(d, "14:00"), "kind": "fomc", "name": "Fed rate decision", "src": "federalreserve.gov"} for d in sorted(set(rows))]

def fred_releases(key, log=print):
    out = []
    for kind, (rid, hhmm) in FRED.items():
        try:
            j = requests.get("https://api.stlouisfed.org/fred/release/dates", params={"release_id": rid, "api_key": key, "file_type": "json", "realtime_start": f"{FIRST_YEAR}-01-01",
                             "realtime_end": "9999-12-31", "include_release_dates_with_no_data": "true", "limit": 10000}, timeout=30).json()
            for r in j.get("release_dates") or []:
                d = dt.date.fromisoformat(r["date"]); out.append({"t": _ny(d, hhmm), "kind": kind, "name": kind.upper(), "src": "FRED release calendar"})
        except Exception as e: log(f"events: FRED {kind} failed: {type(e).__name__}")
    return out

def jobs_rule(today):
    """fallback for the jobs report: the first Friday of each month, 08:30 New York (a few months differ; FRED's calendar replaces this)"""
    out = []
    for y in range(FIRST_YEAR, today.year + 1):
        for m in range(1, 13):
            d = dt.date(y, m, 1); d += dt.timedelta(days=(4 - d.weekday()) % 7)
            if d <= today + dt.timedelta(days=40): out.append({"t": _ny(d, "08:30"), "kind": "jobs", "name": "Jobs report (rule)", "src": "first-Friday rule"})
    return out

def earnings_day(d, log=print):
    j = requests.get("https://api.nasdaq.com/api/calendar/earnings", params={"date": d.isoformat()}, headers={**UA, "Accept": "application/json"}, timeout=25).json()
    rows = ((j.get("data") or {}).get("rows")) or []; out = []
    for r in rows:
        tk = (r.get("symbol") or "").upper()
        if tk not in WATCH: continue
        tm = r.get("time") or ""; hhmm = "08:00" if "pre" in tm else "16:05"          # before the open / after the close (unknown -> after the close)
        eps, fc = _num(r.get("eps")), _num(r.get("epsForecast"))
        out.append({"t": _ny(d, hhmm), "kind": "earn_crypto" if tk in CRYPTO_STOCKS else "earn_mega", "name": f"{tk} earnings", "ticker": tk,
                    "actual": eps, "consensus": fc, "surprise": _num(r.get("surprise")) / 100 if r.get("surprise") not in (None, "", "N/A") else np.nan, "src": "Nasdaq earnings calendar"})
    return out

def ipos(month, log=print):
    j = requests.get("https://api.nasdaq.com/api/ipo/calendar", params={"date": month}, headers={**UA, "Accept": "application/json"}, timeout=25).json()
    out = []
    for part in ("priced", "upcoming"):
        blk = (j.get("data") or {}).get(part) or {}; rows = blk.get("rows") or (blk.get("upcomingTable") or {}).get("rows") or []
        for r in rows:
            val = _num(r.get("dollarValueOfSharesOffered")); d = r.get("pricedDate") or r.get("expectedPriceDate")
            if not d or not np.isfinite(val) or val < 1e9: continue                # only IPOs of a billion dollars or more move the mood
            try: day = dt.datetime.strptime(d, "%m/%d/%Y").date()
            except Exception: continue
            out.append({"t": _ny(day, "09:30"), "kind": "ipo_big", "name": f"{r.get('companyName')} IPO (${val / 1e9:.1f}B)", "ticker": r.get("proposedTickerSymbol"), "src": "Nasdaq IPO calendar"})
    return out

def live_calendar():
    """this week's high-impact events from the calendar Compass already collects (forecast kept, so surprises can be measured later)"""
    out = []
    try:
        for e in json.load(open(KEEP("calendar.json"))):
            if e.get("impact") != "High" or e.get("country") != "USD": continue
            t = int(pd.Timestamp(e["date"]).tz_convert("UTC").timestamp()); nm = str(e.get("title", ""))
            k = classify(nm)
            out.append({"t": t, "kind": k, "name": nm, "consensus": _num(e.get("forecast")), "actual": _num(e.get("actual")) if e.get("actual") else np.nan, "src": "weekly calendar"})
    except Exception: pass
    return out

def expiries(today):
    """Deribit's BTC/ETH options (and the quarterly futures) expire on the last Friday of the month at 08:00 UTC; the quarterly ones
    (March, June, September, December) are the big ones. Fully predictable, so generated, not downloaded."""
    out = []
    for y in range(FIRST_YEAR, today.year + 2):
        for m in range(1, 13):
            d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1); d -= dt.timedelta(days=(d.weekday() - 4) % 7)
            if d > today + dt.timedelta(days=60): continue
            q = m in (3, 6, 9, 12)
            out.append({"t": int(dt.datetime(d.year, d.month, d.day, 8, tzinfo=dt.timezone.utc).timestamp()), "kind": "expiry_q" if q else "expiry_m",
                        "name": ("Quarterly" if q else "Monthly") + " options expiry", "src": "last-Friday rule (Deribit, 08:00 UTC)"})
    return out

def unlocks(coins, log=print, min_share=0.005):
    """token unlocks from DefiLlama's free emissions index: scheduled cliff unlocks of our coins, with the size as a share of the coin's
    circulating supply (only 0.5% or more). Past and future dates, so the effect can be learned and the next one expected."""
    j = requests.get("https://defillama-datasets.llama.fi/emissionsIndex", headers=UA, timeout=90).json(); out = []
    for x in j.get("data") or []:
        sym = ((x.get("tokenPrice") or [{}])[0] or {}).get("symbol"); circ = float(x.get("circSupply") or 0)
        if sym not in coins or circ <= 0: continue
        by_t = {}
        for e in x.get("events") or []:
            if e.get("unlockType") != "cliff" or (e.get("category") or "") in ("burned", "noncirculating") or not e.get("timestamp"): continue
            by_t[int(e["timestamp"])] = by_t.get(int(e["timestamp"]), 0.0) + float(sum(e.get("noOfTokens") or [0]))
        for t, n in by_t.items():
            share = n / circ
            if share >= min_share and t >= int(dt.datetime(FIRST_YEAR, 1, 1, tzinfo=dt.timezone.utc).timestamp()):
                out.append({"t": t, "kind": "unlock", "name": f"{sym} unlock ({share:.1%} of supply)", "coin": sym, "size": round(share, 4), "src": "DefiLlama emissions"})
    return out

ANN = {"bn_delist": 161, "bn_list": 48}
def binance_announcements(coins, pages=2, relay=None, log=print):
    """Binance's own announcements: delistings and new listings, timed when they were PUBLISHED (the market reacts to the news).
    Direct first; GitHub's US machines may be refused, then the own server (Stockholm) fetches it for us."""
    out = []
    for kind, cat in ANN.items():
        for pg in range(1, pages + 1):
            url = f"https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId={cat}&pageNo={pg}&pageSize=50"
            try:
                r = requests.get(url, headers=UA, timeout=25)
                if r.status_code != 200: raise IOError(f"HTTP {r.status_code}")
                j = r.json()
            except Exception:
                if not relay: raise
                j = requests.get(f"{relay.rstrip('/')}/ann", params={"cat": cat, "page": pg}, headers={"x-relay-key": os.environ.get("RM_RELAY_KEY", "")}, timeout=30).json()
            arts = ((((j.get("data") or {}).get("catalogs") or [{}])[0]).get("articles")) or []
            for a in arts:
                ttl = a.get("title") or ""; t = int((a.get("releaseDate") or 0) / 1000)
                if "Alpha" in ttl or "Postpone" in ttl: continue                    # Binance Alpha (a separate board) and postponements are not new news
                m_ = re.search(r"(Will Delist|Delisting of|Will List|Will Launch|Will Add)(.*)", ttl)
                if not m_ or (kind == "bn_list" and m_.group(1) == "Will Add" and "Futures" not in ttl): continue
                ttl_c = re.sub(r"\([A-Z]+\)\s*$", "", m_.group(2))                    # only the coins named after the verb
                for c in coins:
                    base = c.replace("1000", "")
                    if re.search(rf"(?<![A-Za-z0-9]){re.escape(base)}(?![A-Za-z0-9])", ttl_c): out.append({"t": t, "kind": kind, "name": ttl[:120], "coin": c, "src": "Binance announcements"})
            if len(arts) < 50: break
            time.sleep(0.5)
    return out

def classify(name):
    n = name.lower()
    for k, keys in (("fomc", ("federal funds", "fomc", "fed interest")), ("cpi", ("cpi",)), ("jobs", ("non-farm", "nonfarm", "employment change", "unemployment rate")),
                    ("ppi", ("ppi",)), ("gdp", ("gdp",)), ("pce", ("pce",)), ("retail", ("retail sales",)), ("jolts", ("jolts",)), ("claims", ("jobless claims", "unemployment claims"))):
        if any(x in n for x in keys): return k
    return "other_high"

def collect(log=print, now=None):
    """called every run; cheap after the first fill. Returns a status line for the health report."""
    now = now or time.time(); today = dt.datetime.utcfromtimestamp(now).date(); E = _load(); st = {"stored": int(len(E))}
    meta_p = KEEP("events_meta.json")
    try: meta = json.load(open(meta_p))
    except Exception: meta = {}
    new = []
    if now - meta.get("fomcAt", 0) > 7 * DAY:
        f = fomc(log)
        if f: new += f; meta["fomcAt"] = now; st["fomc"] = len(f)
    key = os.environ.get("FRED_API_KEY")
    if key and now - meta.get("fredAt", 0) > 2 * DAY:
        f = fred_releases(key, log)
        if f: new += f; meta["fredAt"] = now; st["fred"] = len(f)
    elif not key and (not len(E) or not (E.kind == "jobs").any()):
        new += jobs_rule(today); st["jobsRule"] = True
    # earnings: the next 30 days every day; the history, a slice per run going backwards
    fut = [today + dt.timedelta(days=k) for k in range(0, 14) if (today + dt.timedelta(days=k)).weekday() < 5]
    back_to = dt.date.fromisoformat(meta.get("earnBackTo", today.isoformat()))
    past = []
    d = back_to - dt.timedelta(days=1)
    while len(past) < EARN_PER_RUN and d.year >= FIRST_YEAR:
        if d.weekday() < 5: past.append(d)
        d -= dt.timedelta(days=1)
    days = (fut if now - meta.get("earnFutAt", 0) > 20 * H else []) + past
    ok = 0
    for d in days:
        try: new += earnings_day(d, log); ok += 1
        except Exception as e: st["earnError"] = f"{type(e).__name__}: {str(e)[:60]}"; break
        time.sleep(0.25)
    if ok and fut and days[:len(fut)] == fut: meta["earnFutAt"] = now
    done_past = [x for x in past[: max(0, ok - (len(days) - len(past)))]]
    if done_past: meta["earnBackTo"] = min(done_past).isoformat()
    st["earnHistoryFrom"] = meta.get("earnBackTo")
    if now - meta.get("ipoAt", 0) > DAY:
        for k in (0, 1):
            m = (today.replace(day=1) + dt.timedelta(days=32 * k)).strftime("%Y-%m")
            try: new += ipos(m, log)
            except Exception as e: st["ipoError"] = type(e).__name__
        meta["ipoAt"] = now
    new += live_calendar()
    if now - meta.get("expAt", 0) > 7 * DAY: new += expiries(today); meta["expAt"] = now
    coins = set(C.COINS) | set(getattr(C, "WIDE", []))
    if now - meta.get("unlockAt", 0) > 2 * DAY:
        try: u = unlocks(coins, log); new += u; meta["unlockAt"] = now; st["unlocks"] = len(u)
        except Exception as e: st["unlockError"] = f"{type(e).__name__}"
    if now - meta.get("annAt", 0) > 2 * H:
        try:
            a = binance_announcements(coins, pages=10 if not meta.get("annFull") else 1, relay=os.environ.get("RM_OWN_RELAY"), log=log)
            new += a; meta["annAt"] = now; meta["annFull"] = True; st["announcements"] = len(a)
        except Exception as e: st["annError"] = f"{type(e).__name__}: {str(e)[:60]}"
    if new:
        N = pd.DataFrame(new)
        for c in E.columns:
            if c not in N: N[c] = np.nan
        E = _save(pd.concat([E, N[E.columns]], ignore_index=True) if len(E) else N)
    os.makedirs(os.path.dirname(meta_p), exist_ok=True); json.dump(meta, open(meta_p, "w"))
    st["stored"] = int(len(E)); st["kinds"] = {k: int(v) for k, v in E.kind.value_counts().items()} if len(E) else {}
    return st

# ── learning the weights ─────────────────────────────────────────────────────────────────────────────────────────────────
SHRINK = 8                     # examples needed before an event kind's own measurement counts as much as "no effect"
class _Series:
    """one coin's hourly closes, ready for the event windows"""
    def __init__(self, t, c):
        t = np.asarray(t, np.int64); c = np.asarray(c, float); o = np.argsort(t); self.t, self.c = t[o], c[o]
        self.r = np.abs(np.diff(np.log(self.c), prepend=np.nan)); self.idx = {int(x): i for i, x in enumerate(self.t)}

def _measure(S, et, own, surprise=np.nan):
    """log-ratios of the mean absolute hourly move after / before one event vs a normal day at the same hour (same-hour median of the
    10 days before, days with an event of this kind at that hour left out: weekly claims!). None if the hours are missing."""
    h0 = int(et // H * H) + (H if et % H else 0)                       # the first full hour after the release
    if h0 not in S.idx: return None
    i = S.idx[h0]; r = S.r
    base = [r[j] for w in range(1, 11) for j in [S.idx.get(h0 - w * DAY)] if j is not None and np.isfinite(r[j]) and (h0 - w * DAY) not in own]
    base = np.median(base) if len(base) >= 2 else np.nan
    if not np.isfinite(base) or base <= 0: return None
    def win(a, b):
        seg = r[max(0, i + a): i + b]; seg = seg[np.isfinite(seg)]
        return np.log(max(1e-9, seg.mean()) / base) if len(seg) else np.nan
    out = {"after1": win(0, 1), "after4": win(0, 4), "after24": win(0, 24), "before24": win(-24, 0)}
    if np.isfinite(surprise) and i + 4 < len(S.c) and i >= 1: out["dir"] = (float(surprise), float(np.log(S.c[i + 4] / S.c[i - 1])))
    return out

def study(btc_t, btc_close, E, t_max=None, coin_series=None):
    """for each kind: how much bigger the absolute hourly moves are in the 1 / 4 / 24 hours after it (and the 24 hours before) than on a
    normal day at the same hour. Market-wide kinds are measured on BTC; a coin's own events (unlocks, Binance listings / delistings) on
    THAT coin (coin_series: {coin: (t, close)}). Log-ratios are averaged and shrunk toward 0 (no effect) by SHRINK examples.
    t_max: only events before it (a walk-forward user never learns from the future)."""
    btc = _Series(btc_t, btc_close); cs = {}; out = {}
    for kind, g in E.groupby("kind"):
        if t_max is not None: g = g[g.t < t_max]
        rows = {"after1": [], "after4": [], "after24": [], "before24": [], "dir": []}
        for e in g.itertuples():
            coin = getattr(e, "coin", None) if kind in COIN_KINDS else None
            if coin:
                if not coin_series or coin not in coin_series: continue
                if coin not in cs: cs[coin] = _Series(*coin_series[coin])
                S = cs[coin]; own = {int(x // H * H) + (H if x % H else 0) for x in g.t.values[(g.coin == coin).values]}
            else:
                S = btc; own = {int(x // H * H) + (H if x % H else 0) for x in g.t.values}
            m = _measure(S, int(e.t), own, float(getattr(e, "surprise", np.nan)) if getattr(e, "surprise", None) is not None else np.nan)
            if m is None: continue
            for k in ("after1", "after4", "after24", "before24"): rows[k].append(m[k])
            if "dir" in m: rows["dir"].append(m["dir"])
        n = len(rows["after4"])
        if n == 0: continue
        res = {"n": n}
        for k in ("after1", "after4", "after24", "before24"):
            v = np.array([x for x in rows[k] if np.isfinite(x)])
            res[k] = round(float(np.exp(v.sum() / (len(v) + SHRINK))), 3) if len(v) else 1.0          # shrunk multiplier (1 = no effect)
        if len(rows["dir"]) >= 12:
            s_, m_ = np.array(rows["dir"]).T; s_ = np.sign(s_)
            res["surpriseCorr"] = round(float(np.corrcoef(s_, m_)[0, 1]), 3) if s_.std() > 0 and m_.std() > 0 else None; res["nSurprise"] = len(rows["dir"])
        out[kind] = res
    return out

def maybe_study(J, mem, log=print):
    """weekly: refresh R['events'] (the learned weights) and the next two weeks with each event's learned weight"""
    R = mem.setdefault("referee", {}); old = R.get("events") or {}
    E = _load()
    if not len(E): R["events"] = {"status": "collecting the event history (first runs)"}; return
    if time.time() - old.get("studiedAt", 0) > 6 * DAY or not old.get("impact"):
        b = J.P[J.P.coin == "BTC"][["t", "Cl"]] if "Cl" in J.P.columns else None
        if b is None:
            m = J.coin == "BTC"; b = pd.DataFrame({"t": J.t[m], "Cl": J.Cl[m]})
        cser = {}
        for c in set(E.coin.dropna()) if "coin" in E else []:
            m_ = J.coin == c
            if m_.any(): cser[c] = (J.t[m_], J.Cl[m_])
        imp = study(b.t.values, b.Cl.values, E, coin_series=cser); old = {"impact": imp, "studiedAt": time.time()}
        log("   events: learned weights " + ", ".join(f"{k} x{v['after4']} ({v['n']})" for k, v in sorted(imp.items(), key=lambda kv: -kv[1]["after4"])[:6]))
    now = time.time(); up = E[(E.t >= now - 6 * H) & (E.t <= now + 14 * DAY)].sort_values("t")
    up = pd.concat([up[~up.kind.isin(COIN_KINDS)], up[up.kind.isin(COIN_KINDS)].head(12)]).sort_values("t")       # coin events are many: keep the list readable
    imp = old["impact"]
    old["upcoming"] = [{"t": int(x.t), "kind": x.kind, "name": x.name, "coin": (x.coin if isinstance(getattr(x, "coin", None), str) else None), "after4": (imp.get(x.kind) or {}).get("after4"), "after24": (imp.get(x.kind) or {}).get("after24"),
                        "n": (imp.get(x.kind) or {}).get("n")} for x in up.itertuples()][:30]
    old["stored"] = int(len(E)); old["kinds"] = {k: int(v) for k, v in E.kind.value_counts().items()}
    old["historyFrom"] = time.strftime("%Y-%m-%d", time.gmtime(int(E.t.min())))
    R["events"] = old

# ── features for the models (no look-ahead: an event is known from its schedule, its surprise only after its release) ──────
FEAT_KINDS = ("fomc", "cpi", "jobs", "earn_mega", "earn_crypto", "ppi", "pce", "gdp", "expiry_q", "expiry_m")
def add_features(P, E=None):
    """ev_to_<kind> = hours until the next event of that kind (capped at 72), ev_since_<kind> = hours since the last one (capped), and
    ev_surprise = the latest US data / earnings surprise in the last 24 h (signed, known only after its release). Same value for every coin."""
    E = _load() if E is None else E
    cols = []
    if E is None or not len(E): return cols
    tt = np.unique(P.t.values); vals = {}
    for k in FEAT_KINDS:
        et = np.sort(E.t[E.kind == k].values.astype(np.int64))
        if not len(et): continue
        j = np.searchsorted(et, tt, side="left"); nxt = np.where(j < len(et), et[np.minimum(j, len(et) - 1)], np.iinfo(np.int64).max)
        prv = np.where(j > 0, et[np.maximum(j - 1, 0)], np.iinfo(np.int64).min)
        to = np.clip((nxt - tt) / H, 0, WIN); since = np.clip((tt - prv) / H, 0, WIN)
        to[nxt == np.iinfo(np.int64).max] = WIN; since[prv == np.iinfo(np.int64).min] = WIN
        vals[f"ev_to_{k}"] = to.astype(np.float32); vals[f"ev_since_{k}"] = since.astype(np.float32)
    S = E[np.isfinite(E.surprise.astype(float))] if "surprise" in E else E.iloc[:0]
    if len(S):
        st = S.t.values.astype(np.int64); sv = np.clip(S.surprise.values.astype(float), -1, 1); o = np.argsort(st); st, sv = st[o], sv[o]
        j = np.searchsorted(st, tt, side="right") - 1; last = np.where(j >= 0, sv[np.maximum(j, 0)], 0.0); age = np.where(j >= 0, tt - st[np.maximum(j, 0)], 10 ** 9)
        vals["ev_surprise"] = np.where(age <= 24 * H, last, 0.0).astype(np.float32)
    idx = pd.Index(tt).get_indexer(P.t.values)
    for k, v in vals.items(): P[k] = v[idx]; cols.append(k)
    # a coin's own events: hours to its next unlock (and its size), hours since a Binance delisting / listing notice for that coin
    if "coin" in E:
        Ec = E[E.kind.isin(COIN_KINDS) & E.coin.notna()]
        if len(Ec):
            pt = P.t.values.astype(np.int64); pc = P.coin.values; new = {"ev_to_unlock": np.full(len(P), WIN, np.float32), "ev_unlock_size": np.zeros(len(P), np.float32),
                                                                       "ev_since_bn_delist": np.full(len(P), WIN, np.float32), "ev_since_bn_list": np.full(len(P), WIN, np.float32)}
            for coin, g in Ec.groupby("coin"):
                m = np.flatnonzero(pc == coin)
                if not len(m): continue
                tt_ = pt[m]
                u = g[g.kind == "unlock"].sort_values("t")
                if len(u):
                    ut = u.t.values.astype(np.int64); us = u["size"].astype(float).fillna(0).values; j = np.searchsorted(ut, tt_, side="left"); ok = j < len(ut)
                    hrs = np.where(ok, (ut[np.minimum(j, len(ut) - 1)] - tt_) / H, WIN)
                    new["ev_to_unlock"][m] = np.clip(hrs, 0, WIN); new["ev_unlock_size"][m] = np.where(ok & (hrs <= WIN), us[np.minimum(j, len(ut) - 1)], 0)
                for k_, col in (("bn_delist", "ev_since_bn_delist"), ("bn_list", "ev_since_bn_list")):
                    a_ = np.sort(g.t[g.kind == k_].values.astype(np.int64))
                    if len(a_):
                        j = np.searchsorted(a_, tt_, side="right") - 1; new[col][m] = np.where(j >= 0, np.clip((tt_ - a_[np.maximum(j, 0)]) / H, 0, WIN), WIN)
            for k, v in new.items(): P[k] = v; cols.append(k)
    return cols

def size_mult(R, t, coin=None, window_before=12, window_after=6):
    """events-aware contestant: the learned extra volatility around the nearest scheduled event -> trade size x 1/sqrt(multiplier),
    so the expected dollar swing stays the same (it keeps trading through events, sized for them). 1.0 when nothing is near."""
    ev = R.get("events") or {}; imp = ev.get("impact") or {}; m = 1.0
    for x in ev.get("upcoming") or []:
        if x.get("coin") and x["coin"] != coin: continue                 # an unlock / listing moves its own coin, not every trade
        dtH = (x["t"] - t) / H
        if -window_after <= dtH <= window_before:
            mult = (imp.get(x["kind"]) or {}).get("after4" if dtH >= 0 else "after24") or 1.0
            m = max(m, float(mult))
    return float(np.clip(1 / np.sqrt(m), 0.4, 1.0))
