"""TRADE-LEVEL AGGRESSOR FLOW (owner, Dec 3: the game-changer data candidate).
Source: Binance's public daily trade files (aggTrades, USD-M futures), real trades with the side that initiated each one.
Per coin and hour it stores: total aggressive flow, the imbalance of all trades, and the imbalance of BIG trades only
(a trade of at least BIG_USD). Big trades separate a few large orders from many small ones, which hourly candles cannot do.
History fills in newest first, at most MAX_PER_RUN days per hourly run, up to TARGET_DAYS days. A day the archive does not have
is recorded as tried and skipped. Nothing is invented. The table becomes a witness: the same exam as every other, and it trades
only after it is admitted. Saved in state/collect as aggflow.parquet."""
import io, zipfile, datetime as dt
import numpy as np, pandas as pd, requests
from .collect import KEEP, _save, _merge

ARCH = "https://data.binance.vision/data/futures/um/daily/aggTrades"
BIG_USD = {"BTC": 100_000, "ETH": 50_000}      # a 'big' trade, in dollars, per coin
TARGET_DAYS, MAX_PER_RUN = 60, 4      # 4 days per hourly run keeps the research run inside its time limit
NAMES = ["agg_id", "price", "qty", "first", "last", "time", "buyer_maker"]

def day_url(coin, day): return f"{ARCH}/{coin}USDT/{coin}USDT-aggTrades-{day}.zip"

def parse_zip(raw):
    """CSV inside the zip; newer files carry a header row, older ones do not"""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        name = z.namelist()[0]
        df = pd.read_csv(z.open(name), header=None, names=NAMES, dtype=str)
    if not str(df.iloc[0]["price"]).replace(".", "", 1).isdigit(): df = df.iloc[1:]
    df = df.astype({"price": float, "qty": float, "time": "int64"})
    df["buyer_maker"] = df["buyer_maker"].astype(str).str.lower().eq("true")
    return df[["price", "qty", "time", "buyer_maker"]]

def hourly(df, coin):
    """per hour: flow in dollars, imbalance of all trades and of big trades (buy minus sell, over the total), big-trade count"""
    usd = df.price.values * df.qty.values; buy = ~df.buyer_maker.values; big = usd >= BIG_USD[coin]
    d = pd.DataFrame({"t": (df.time.values // 3_600_000) * 3600, "bu": usd * buy, "su": usd * (~buy),
                      "bbu": usd * buy * big, "bsu": usd * (~buy) * big, "bn": big.astype(int)})
    g = d.groupby("t").sum()
    out = pd.DataFrame(index=g.index)
    out["flow_usd"] = (g.bu + g.su) / 1e6
    out["agg_imb"] = (g.bu - g.su) / (g.bu + g.su).replace(0, np.nan)
    out["big_usd"] = (g.bbu + g.bsu) / 1e6
    out["big_imb"] = (g.bbu - g.bsu) / (g.bbu + g.bsu).replace(0, np.nan)
    out["big_n"] = g.bn
    out = out.reset_index(); out["coin"] = coin
    return out

def _days_wanted():
    last = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)     # the archive lags a day
    return [(last - dt.timedelta(days=i)).isoformat() for i in range(TARGET_DAYS)]

def run(log=print):
    path = KEEP("aggflow.parquet"); tried_path = KEEP("aggflow_tried.json")
    import json, os
    tried = set(json.load(open(tried_path))) if os.path.exists(tried_path) else set()
    # a day Binance has not published yet returns 404: only days older than the archive lag are final. The recent ones are
    # forgotten here, so they are asked for again (before this fix, Dec 3-5 were marked "not in the archive" for good)
    recent = {(dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=i)).isoformat() for i in range(4)}
    tried = {x for x in tried if x.split(":")[1] not in recent}
    have = set()
    if os.path.exists(path):
        old = pd.read_parquet(path); have = set(zip(old.coin, (old.t // 86400).map(lambda d: (dt.date(1970, 1, 1) + dt.timedelta(days=int(d))).isoformat())))
    todo = [(c, d) for d in _days_wanted() for c in BIG_USD if (c, d) not in have and f"{c}:{d}" not in tried]
    todo = todo[:MAX_PER_RUN * len(BIG_USD)]
    frames, done, miss = [], 0, 0
    for coin, day in todo:
        try:
            r = requests.get(day_url(coin, day), timeout=120)
            if r.status_code == 404:
                if day not in recent: tried.add(f"{coin}:{day}")          # final: the archive has no such day
                miss += 1; continue
            if r.status_code != 200: log(f"   ! aggflow {coin} {day}: HTTP {r.status_code}"); continue
            frames.append(hourly(parse_zip(r.content), coin)); done += 1; tried.add(f"{coin}:{day}")
        except Exception as e: log(f"   ! aggflow {coin} {day}: {type(e).__name__}: {str(e)[:120]}")
    if frames:
        new = pd.concat(frames, ignore_index=True)
        out = _merge(path, new, ["t", "coin"]).sort_values(["coin", "t"]).reset_index(drop=True)
        _save(out, path)
    json.dump(sorted(tried), open(tried_path, "w"))
    log(f"aggflow: {done} coin-days added, {miss} not in the archive")
    return {"added": done, "missing": miss, "pending": max(0, len(_days_wanted()) * len(BIG_USD) - len(have) - len(tried))}
