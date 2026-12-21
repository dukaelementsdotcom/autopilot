"""LONG EDGE 2 data: EVERY Binance USD-M USDT perpetual ever listed (delisted ones too = no survivor bias), 1h bars + 8h funding, all months.
usage: python3 -I long_edge2_download_2026-12-22.py <out_dir>   -> <out_dir>/<SYM>_k.npy [t,o,h,l,c,quoteVol,takerBuyQuote], <SYM>_f.npy [t,rate]"""
import sys, os, io, re, time, zipfile, urllib.request, urllib.parse, urllib.error, numpy as np, concurrent.futures as cf
D = sys.argv[1]; S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?"; B = "https://data.binance.vision/"
def get(u):
    for k in range(5):
        try: return urllib.request.urlopen(u, timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception: pass
        time.sleep(1 + 2 * k)
    raise RuntimeError("failed " + u)
def ls(prefix, delim=""):
    out, mk = [], ""
    while True:
        x = get(S3 + urllib.parse.urlencode({"delimiter": delim, "prefix": prefix, "marker": mk})).decode()
        it = re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>", x) if delim else re.findall(r"<Key>(.*?)</Key>", x)
        out += it
        if "<IsTruncated>true" not in x or not it: return out
        mk = it[-1]
def parse(b):
    z = zipfile.ZipFile(io.BytesIO(b)); return [l.split(",") for l in z.read(z.namelist()[0]).decode().splitlines() if l and l[0].isdigit()]
def sym(s):
    if os.path.exists(f"{D}/{s}_k.npy") and os.path.exists(f"{D}/{s}_f.npy"): return s, "cached"
    ks = [k for k in ls(f"data/futures/um/monthly/klines/{s}/1h/") if k.endswith(".zip")]; fs = [k for k in ls(f"data/futures/um/monthly/fundingRate/{s}/") if k.endswith(".zip")]
    sec = lambda v: float(v) / (1e6 if float(v) > 1e14 else 1e3)
    kk = [[sec(r[0]), *map(float, r[1:5]), float(r[7]), float(r[10])] for k in ks for r in parse(get(B + k))]
    ff = [[sec(r[0]), float(r[2])] for k in fs for r in parse(get(B + k))]
    np.save(f"{D}/{s}_f.npy", np.array(ff).reshape(-1, 2)); np.save(f"{D}/{s}_k.npy", np.array(kk).reshape(-1, 7)); return s, f"{len(kk)} bars {len(ff)} fund"
if __name__ == "__main__":
    a = [p.split("/")[-2] for p in ls("data/futures/um/monthly/klines/", "/")]; a = sorted(x for x in a if x.endswith("USDT") and "_" not in x)
    print(len(a), "symbols", flush=True); err = []
    with cf.ThreadPoolExecutor(24) as ex:
        fu = {ex.submit(sym, s): s for s in a}
        for i, f in enumerate(cf.as_completed(fu)):
            try: f.result()
            except Exception as e: err.append((fu[f], str(e)[:80]))
            if i % 50 == 0: print(i, time.strftime("%H:%M:%S"), flush=True)
    print("done; errors", len(err), err[:20], flush=True)
