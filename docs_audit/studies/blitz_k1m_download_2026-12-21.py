"""download Binance USD-M futures 1m klines (data.binance.vision daily zips) for coin/day pairs; cache as small .npy arrays.
usage: python -I k1m.py <cache_dir> <pairs.json>   pairs = [[coin, 'YYYY-MM-DD'], ...]"""
import sys, os, io, json, zipfile, urllib.request, numpy as np, concurrent.futures as cf
CACHE = sys.argv[1]
BASE = "https://data.binance.vision/data/futures/um/daily/klines/{s}/1m/{s}-1m-{d}.zip"
def sym_candidates(c):
    return [f"{c}USDT", f"1000{c}USDT", f"1000000{c}USDT"]
def get(c, d):
    out = os.path.join(CACHE, f"{c}_{d}.npy")
    if os.path.exists(out): return "cached"
    for s in sym_candidates(c):
        try:
            b = urllib.request.urlopen(BASE.format(s=s, d=d), timeout=60).read()
        except Exception as e:
            continue
        z = zipfile.ZipFile(io.BytesIO(b)); txt = z.read(z.namelist()[0]).decode()
        rows = [l.split(",") for l in txt.strip().splitlines() if l and l[0].isdigit()]
        a = np.array([[float(r[0]) / 1000, float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]), float(r[9])] for r in rows])  # t,o,h,l,c,vol,takerBuyVol
        if s.startswith("1000000"): a[:, 1:5] /= 1e6
        elif s.startswith("1000"): a[:, 1:5] /= 1000
        np.save(out, a); return s
    return "MISSING"
if __name__ == "__main__":
    pairs = json.load(open(sys.argv[2]))
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda p: (p, get(*p)), pairs))
    miss = [p for p, r in res if r == "MISSING"]
    print(len(pairs), "pairs;", len(miss), "missing:", miss[:20])
