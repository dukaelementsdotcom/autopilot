"""LONG-EDGE TOURNAMENT data download (Dec 22 2026). Free Binance USD-M futures archive (data.binance.vision) + Coinbase + DefiLlama.
usage: python3 -I long_tournament_download_2026-12-22.py <data_dir>
Saves small .npy files (resumable). 24 liquid coins; 1h futures klines + 8h funding + 1h spot klines (monthly zips, 2022-10..2026-11),
daily futures 'metrics' (open interest, crowd and top-trader long/short ratios; 2022-10..2026-12-20), Coinbase BTC-USD hourly candles,
DefiLlama total stablecoin supply."""
import sys, os, io, json, zipfile, urllib.request, numpy as np, concurrent.futures as cf, datetime as dt, time
D = sys.argv[1]; os.makedirs(D, exist_ok=True)
COINS = "BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP SUI APT INJ".split()
B = "https://data.binance.vision/data"
def months(a, b):
    y, m = a; out = []
    while (y, m) <= b: out.append(f"{y}-{m:02d}"); m += 1; y, m = (y + 1, 1) if m == 13 else (y, m)
    return out
def days(a, b):
    d = dt.date.fromisoformat(a); e = dt.date.fromisoformat(b)
    while d <= e: yield d.isoformat(); d += dt.timedelta(1)
def fetch(url):
    for k in range(3):
        try: return urllib.request.urlopen(url, timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception: time.sleep(1 + k)
    return "ERR"
def rows(b):
    z = zipfile.ZipFile(io.BytesIO(b)); txt = z.read(z.namelist()[0]).decode()
    return [l.split(",") for l in txt.strip().splitlines() if l and (l[0].isdigit())]
def job(j):
    kind, c, p = j; out = f"{D}/{kind}_{c}_{p}.npy"
    if os.path.exists(out): return j, "cached"
    if kind == "k": url = f"{B}/futures/um/monthly/klines/{c}USDT/1h/{c}USDT-1h-{p}.zip"
    elif kind == "s": url = f"{B}/spot/monthly/klines/{c}USDT/1h/{c}USDT-1h-{p}.zip"
    elif kind == "f": url = f"{B}/futures/um/monthly/fundingRate/{c}USDT/{c}USDT-fundingRate-{p}.zip"
    else: url = f"{B}/futures/um/daily/metrics/{c}USDT/{c}USDT-metrics-{p}.zip"
    b = fetch(url)
    if b is None: np.save(out, np.zeros((0, 1))); return j, "none"
    if b == "ERR": return j, "ERR"
    r = rows(b) if kind != "m" else None
    if kind in ("k", "s"): a = np.array([[float(x[0]) / 1000, float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5]), float(x[9])] for x in r])
    elif kind == "f": a = np.array([[float(x[0]) / 1000, float(x[2])] for x in r])
    else:   # metrics: columns create_time(date string), symbol, OI, OI value, top-trader count ratio, top-trader POSITION ratio, crowd (all accounts) ratio, taker ratio
        z = zipfile.ZipFile(io.BytesIO(b)); L = z.read(z.namelist()[0]).decode().strip().splitlines()[1:]
        rr = []
        for l in L:
            x = l.replace('"', '').split(",")
            try: rr.append([dt.datetime.strptime(x[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp(), float(x[2]), float(x[5]), float(x[6]), float(x[7])])
            except Exception: pass                      # older files have empty cells
        a = np.array(rr).reshape(-1, 5)
    np.save(out, a); return j, "ok"
if __name__ == "__main__":
    jobs = []
    for c in COINS:
        for p in months((2022, 10), (2026, 11)): jobs += [("k", c, p), ("f", c, p), ("s", c, p)]
        for d in days("2022-10-01", "2026-12-20"): jobs.append(("m", c, d))
    with cf.ThreadPoolExecutor(16) as ex:
        res = list(ex.map(job, jobs))
    from collections import Counter
    print(Counter(r for _, r in res)); print("errors:", [j for j, r in res if r == "ERR"][:10])
    # Coinbase BTC-USD hourly candles (public API, 300 per request)
    out = f"{D}/cb_BTC.npy"
    if not os.path.exists(out):
        t0 = int(dt.datetime(2022, 10, 1, tzinfo=dt.timezone.utc).timestamp()); t1 = int(dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc).timestamp()); allr = []
        for s in range(t0, t1, 300 * 3600):
            e = min(s + 299 * 3600, t1); u = f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={dt.datetime.fromtimestamp(s, dt.timezone.utc).isoformat()}&end={dt.datetime.fromtimestamp(e, dt.timezone.utc).isoformat()}"
            for k in range(3):
                try:
                    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "volvox-study"}), timeout=30).read()); allr += r; break
                except Exception: time.sleep(1 + k)
            time.sleep(0.15)
        a = np.array(sorted({int(r[0]): [r[0], r[3], r[2], r[1], r[4], r[5]] for r in allr}.values()), float); np.save(out, a); print("coinbase rows", len(a))
    out = f"{D}/stab.json"
    if not os.path.exists(out):
        r = json.loads(urllib.request.urlopen("https://stablecoins.llama.fi/stablecoincharts/all", timeout=60).read())
        json.dump([[int(x["date"]), (x.get("totalCirculatingUSD") or {}).get("peggedUSD")] for x in r], open(out, "w")); print("stab rows", len(r))
