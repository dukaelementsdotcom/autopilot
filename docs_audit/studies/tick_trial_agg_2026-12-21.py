"""TICK TRIAL step 1, part 1 (Dec 21 2026): Binance USD-M aggTrades (data.binance.vision daily zips) -> compact 1-minute order-flow features.
Storage rule (owner Dec 18): one day at a time, raw zip deleted right after; only the per-minute table is kept (outside the repo).
Per minute: first/last/high/low price, taker-buy and taker-sell quote volume, trade count, LARGE taker-buy / taker-sell quote volume
(large = a trade at or above the 99th percentile of the coin's trade sizes on the PREVIOUS day; the first day uses its own), biggest trade.
usage: python3 -I tick_trial_agg_2026-12-21.py <work dir> <first day YYYY-MM-DD> <last day> COIN [COIN ...]"""
import sys, os, io, zipfile, urllib.request, concurrent.futures as cf, numpy as np, pandas as pd
WD, D0, D1, COINS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
URL = "https://data.binance.vision/data/futures/um/daily/aggTrades/{s}/{s}-aggTrades-{d}.zip"
days = [d.strftime("%Y-%m-%d") for d in pd.date_range(D0, D1)]
def read(c, d):
    b = urllib.request.urlopen(URL.format(s=f"{c}USDT", d=d), timeout=180).read()
    z = zipfile.ZipFile(io.BytesIO(b)); raw = z.read(z.namelist()[0]); del b
    s = raw.decode(); del raw
    if not s[:1].isdigit(): s = s.split("\n", 1)[1]
    x = pd.read_csv(io.StringIO(s), header=None, usecols=[1, 2, 5, 6]); x.columns = ["p", "q", "t", "bm"]
    x["bm"] = x.bm.astype(str).str.lower().eq("true"); x["v"] = x.p * x.q; return x
def coin(c):
    out = os.path.join(WD, f"{c}_flow1m.parquet")
    if os.path.exists(out): return c, "cached"
    parts = []; thr = None
    for d in days:
        try: x = read(c, d)
        except Exception as e: print(c, d, "missing", e); continue
        th = thr if thr is not None else float(np.percentile(x.v, 99)); thr = float(np.percentile(x.v, 99))
        x["m"] = x.t // 60000 * 60; buy = ~x.bm
        g = x.groupby("m")
        f = pd.DataFrame({"o": g.p.first(), "c": g.p.last(), "h": g.p.max(), "l": g.p.min(), "n": g.p.size(),
                          "bv": x.v.where(buy, 0).groupby(x.m).sum(), "sv": x.v.where(~buy, 0).groupby(x.m).sum(),
                          "lbv": x.v.where(buy & (x.v >= th), 0).groupby(x.m).sum(), "lsv": x.v.where(~buy & (x.v >= th), 0).groupby(x.m).sum(),
                          "mx": g.v.max()})
        parts.append(f); del x
    pd.concat(parts).to_parquet(out); return c, len(parts)
with cf.ThreadPoolExecutor(len(COINS)) as ex:
    for r in ex.map(coin, COINS): print(r)
