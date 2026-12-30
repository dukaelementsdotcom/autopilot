import requests,io,zipfile,pandas as pd,os,concurrent.futures as F
CO="BTC ETH SOL XRP BNB DOGE HYPE ZEC ADA SUI LINK AVAX".split(); S=requests.Session()
def g(a):
    c,d=a; p=f"k/{c}_{d}.parquet"
    if os.path.exists(p): return 0
    for _ in range(3):
        try:
            r=S.get(f"https://data.binance.vision/data/futures/um/daily/klines/{c}USDT/1m/{c}USDT-1m-{d}.zip",timeout=30)
            if r.status_code==404: return f"404 {c} {d}"
            z=zipfile.ZipFile(io.BytesIO(r.content)); x=pd.read_csv(z.open(z.namelist()[0]),header=None,low_memory=False); x=x[pd.to_numeric(x[0],errors="coerce").notna()].astype(float); pd.DataFrame(dict(t=(x[0]//1000).astype("int64"),o=x[1],h=x[2],l=x[3],c=x[4],v=x[7],n=x[8],tb=x[10])).to_parquet(p); return 0
        except Exception as e: err=repr(e)
    return f"ERR {c} {d} {err[:80]}"
J=[(c,d.strftime("%Y-%m-%d")) for c in CO for d in pd.date_range("2026-11-08","2026-12-29")]
with F.ThreadPoolExecutor(8) as X: R=[r for r in X.map(g,J) if r]
print("DONE",len(J),R[:6],len(R))
