"""MINUTE ORDER BOOK, kept for good (records only; nothing here can trade and no lane reads it yet). Dec 30 2026, owner: "start recording 1-minute order-book depth / best bid-ask / depletion right now".
Our own server already reads the books of Binance, Bybit and OKX futures every minute, but only hourly averages were kept in GitHub. This lane saves the minutes of the 12 most traded coins on the branch "book":
  book/2026-12-30/08.parquet   one finished UTC hour, written once, never changed        days/2026-11-20.parquet   one whole earlier day, rescued from the server while it still has it (about 120 days)
COLUMNS t (minute), c, venue, mid, bid and ask (best prices, from mid and spread), spr (spread, basis points), b02 a02 b05 a05 b1 a1 b2 a2 = dollars waiting within 0.2 / 0.5 / 1 / 2% on each side,
        cov = how far the book that was read reaches, basis points: for BTC and ETH the 100 levels end inside 0.2%, so there b02 / a02 simply mean "the first 100 levels".
NOT KEPT the size at the single best price (the server does not save it). A minute without an answer is missing, never filled in.
depletion() gives the thinning of each side against its own last 5 and 60 minutes; every row uses its own and earlier minutes only."""
import datetime as dt, json, os, sys, time
import numpy as np, pandas as pd
COINS = ("BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "HYPE", "ZEC", "ADA", "SUI", "LINK", "AVAX")
NUM = ("mid", "spr", "b02", "a02", "b05", "a05", "b1", "a1", "b2", "a2", "cov"); H, DAY = 3600, 86400
FIRST, WAIT, RESCUE, BUDGET = "2026-11-09", 240, 4, 110           # first day of the recorder | seconds after an hour before it is saved | earlier days per run | seconds
DIR = lambda: os.environ.get("RM_BOOK_DIR", "book_new")
utc = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc)
hour_file = lambda h: utc(h).strftime("book/%Y-%m-%d/%H.parquet")

def table(rows, extra, a, b):
    """minute rows of [a, b): Binance and the other venues in one table"""
    d = [pd.DataFrame(x) for x in (rows, extra) if x]
    if not d: return pd.DataFrame()
    if rows: d[0]["venue"] = "binance"
    d = pd.concat(d); d = d[d.c.isin(COINS) & (d.t >= a) & (d.t < b)]
    for k in NUM: d[k] = pd.to_numeric(d[k], errors="coerce") if k in d else np.nan
    d = d[d.mid > 0].drop_duplicates(["t", "c", "venue"], keep="last"); half = d.mid * d.spr / 2e4; d["bid"], d["ask"] = d.mid - half, d.mid + half
    d = d[["t", "c", "venue", "mid", "bid", "ask"] + list(NUM[1:])].sort_values(["c", "venue", "t"]).reset_index(drop=True); d["t"] = d.t.astype("int64")
    return d.astype({k: "float32" for k in NUM[1:]}).astype({"c": "category", "venue": "category"})

def depletion(d):
    """per coin and venue: how much of its usual money is still waiting on each side, near (0.2%) and wide (1%). 1 = as usual, 0.3 = 70% has gone"""
    d = d.sort_values(["c", "venue", "t"]).reset_index(drop=True); g = d.groupby(["c", "venue"], observed=True); late = g.t.diff().fillna(60) > 600; run = late.groupby([d.c, d.venue], observed=True).cumsum(); g = d.groupby([d.c, d.venue, run], observed=True)
    for k in ("b02", "a02", "b1", "a1"):
        for n, need in ((5, 3), (60, 30)): d[f"{k}_left{n}"] = d[k] / g[k].transform(lambda x, n=n, need=need: x.shift(1).rolling(n, min_periods=need).mean())
    d["lean"] = (d.b02 - d.a02) / (d.b02 + d.a02); return d

def todo(have, none, now):
    """(finished hours not saved yet, oldest first; earlier days not rescued yet, newest first). An hour older than yesterday is left to the day rescue"""
    last = int(now - WAIT) // H * H; today = int(now) // DAY * DAY; days = {x[5:15] for x in have if x.startswith("days/")}
    hours = [h for h in range(today - DAY, last, H) if hour_file(h) not in have and utc(h).strftime("%Y-%m-%d") not in days and hour_file(h) not in none]; old = []; t = today - 2 * DAY
    while utc(t).strftime("%Y-%m-%d") >= FIRST:
        k = utc(t).strftime("%Y-%m-%d"); full = sum(x.startswith(f"book/{k}/") for x in have) == 24
        if k not in days and k not in none and not full: old.append(t)
        t -= DAY
    return hours, old

def run(have, live, now=None, rows=None, out=None, clock=time.time, log=print):
    """writes the new files into `out`; returns the new live.json"""
    if rows is None: from .impulse_live import server_rows as rows
    now = now or clock(); out = out or DIR(); stop = clock() + BUDGET; none = dict(live.get("none") or {}); hours, old = todo(set(have), none, now); new = {}; err = {}
    def save(name, a, b):
        x = rows("depth", a, b - 1)
        try: y = rows("depth_x", a, b - 1)
        except Exception as e: y = []; err["other venues"] = type(e).__name__
        d = table(x, y, a, b)
        if not len(d): return None
        p = os.path.join(out, name); os.makedirs(os.path.dirname(p), exist_ok=True); d.to_parquet(p, index=False, compression="zstd"); new[name] = d; return d
    for h in hours:
        if clock() > stop: break
        try:
            if save(hour_file(h), h, h + H) is None and now - h > 6 * H: none[hour_file(h)] = "the server had nothing"
        except Exception as e: err["server"] = type(e).__name__; break
    n = 0
    for t in old:
        if n >= RESCUE or clock() > stop or "server" in err: break
        k = utc(t).strftime("%Y-%m-%d"); n += 1
        try:
            if save(f"days/{k}.parquet", t, t + DAY) is None: none[k] = "the server had nothing"
        except Exception as e: err["server"] = type(e).__name__
    names = set(have) | set(new); L = {**live, "at": int(now), "born": live.get("born") or int(now), "coins": list(COINS), "errors": err, "none": none, "hours": sum(x.startswith("book/") for x in names), "days": sum(x.startswith("days/") for x in names), "first": min((x[5:15] for x in names if x.endswith(".parquet")), default=None), "daysLeft": len(todo(names, none, now)[1])}
    hs = [k for k in new if k.startswith("book/")]
    if hs:
        d = new[max(hs)]; b = d[d.venue == "binance"]; q = depletion(d); m = q[q.venue == "binance"].groupby("c", observed=True).last(); L.update(newest=int(d.t.max()), rows=int(len(d)), full=round(100 * len(b) / (60 * len(COINS)), 1), venues=sorted(map(str, d.venue.unique())),
            now=[{"c": str(c), "bid": float(x.bid), "ask": float(x.ask), "spr": round(float(x.spr), 2), "b": round(float(x.b02)), "a": round(float(x.a02)), "bl": round(float(x.b02_left60), 2) if np.isfinite(x.b02_left60) else None, "al": round(float(x.a02_left60), 2) if np.isfinite(x.a02_left60) else None} for c, x in m.iterrows()])
    log(f"minute book: {len(hs)} hours and {len(new) - len(hs)} earlier days saved, {L['daysLeft']} days left to rescue, errors {err or 'none'}"); return L

RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/book/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    from .inventions import look
    V = look(RAW)
    if V.get("at") and V["at"] >= ((R.get("bookmin") or {}).get("at") or 0): R["bookmin"] = V
    log(f"minute book: newest minute {(time.time() - V.get('newest', 0)) / 60:.0f} min ago, {V.get('hours')} hours and {V.get('days')} earlier days kept")
def health(R, now=None):
    now = now or time.time(); V = R.get("bookmin") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - (V.get("newest") or 0)) / H; bad = ([f"newest minute is {age:.1f} h old"] if age > 3.5 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else []) + ([f"only {V['full']}% of the minutes arrived"] if (V.get("full") or 0) < 80 else [])
    return not bad, "; ".join(bad) or f"newest minute {age:.1f} h old, {V['full']}% of the minutes arrived, {V['hours']} hours and {V['days']} earlier days kept"

def main():
    """python -m rm.bookmin FILES LIVE: FILES = names already on the branch, LIVE = its live.json"""
    lines = lambda p: [x.strip() for x in open(p) if x.strip()] if os.path.exists(p) else []
    live = json.load(open(sys.argv[2])) if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) and os.path.getsize(sys.argv[2]) else {}
    L = run(lines(sys.argv[1]), live); os.makedirs(DIR(), exist_ok=True); json.dump(L, open(os.path.join(DIR(), "live.json"), "w"), separators=(",", ":"))
if __name__ == "__main__": main()
