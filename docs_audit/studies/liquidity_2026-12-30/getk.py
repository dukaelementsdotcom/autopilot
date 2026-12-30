import requests,io,zipfile,pandas as pd,numpy as np,os,concurrent.futures as F,time
S=requests.Session(); S.mount("https://",requests.adapters.HTTPAdapter(pool_maxsize=20)); T=pd.read_parquet("trades.parquet"); J=sorted({(r.c,time.strftime("%Y-%m-%d",time.gmtime(t))) for r in T.itertuples() for t in range(int(r.t0),int(r.t0)+49*3600,12*3600)})
def g(a):
    c,d=a; p=f"k/{c}_{d}.npy"
    if os.path.exists(p): return "ok"
    for k in range(3):
        try:
            r=S.get(f"https://data.binance.vision/data/futures/um/daily/klines/{c}USDT/1m/{c}USDT-1m-{d}.zip",timeout=60)
            if r.status_code==404: return "404"
            z=zipfile.ZipFile(io.BytesIO(r.content)); x=pd.read_csv(z.open(z.namelist()[0]),header=None,low_memory=False); x=x[pd.to_numeric(x[0],errors="coerce").notna()].astype(float); np.save(p,np.c_[x[0]//1000,x[1],x[2],x[3],x[4],x[7]]); return "ok"
        except Exception as e: err=type(e).__name__
    return err
t0=time.time()
with F.ThreadPoolExecutor(14) as P: R=list(P.map(g,J))
print("DONE",len(J),pd.Series(R).value_counts().to_dict(),round(time.time()-t0))
