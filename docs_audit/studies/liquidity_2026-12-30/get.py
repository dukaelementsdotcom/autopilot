import requests,io,zipfile,pandas as pd,numpy as np,os,concurrent.futures as F,time,sys
S=requests.Session(); S.mount("https://",requests.adapters.HTTPAdapter(pool_maxsize=20)); T=pd.read_parquet("trades.parquet"); J={}
for r in T.itertuples():
    for t in(r.t0,r.t1): J.setdefault((r.c,time.strftime("%Y-%m-%d",time.gmtime(t))),set()).add(t)
tk=pd.read_json("tick.json").T; tk["v"]=tk.quoteVolume.astype(float); now=[c for c in tk.sort_values("v",ascending=False).index[:330]]                      # today's books, to compare with Bitget
t29=1798588800-1; t29=1798588799
for c in now: J.setdefault((c,"2026-12-29"),set()).add(1798588200)
def g(a):
    (c,d),ts=a; s=c if c.endswith("USDT") else c+"USDT"
    for k in range(3):
        try:
            r=S.get(f"https://data.binance.vision/data/futures/um/daily/bookDepth/{s}/{s}-bookDepth-{d}.zip",timeout=60)
            if r.status_code==404: return [(c,t,"404") for t in ts]
            z=zipfile.ZipFile(io.BytesIO(r.content)); x=pd.read_csv(z.open(z.namelist()[0])); x["t"]=(pd.to_datetime(x.timestamp)-pd.Timestamp("1970-01-01")).dt.total_seconds(); p=x.pivot_table(index="t",columns="percentage",values="notional"); o=[]
            for t in ts:
                w=p[(p.index>=t-90)&(p.index<=t+150)]; 
                if not len(w): w=p.iloc[[int(np.abs(p.index-t).argmin())]]; 
                gap=float(np.abs(w.index-t).min()); m=w.median(); o.append((c,t,"ok" if gap<900 else "gap",*[float(m.get(q,np.nan)) for q in(-1.,-.2,.2,1.)]))
            return o
        except Exception as e: err=type(e).__name__
    return [(c,t,err) for t in ts]
print(len(J),"coin-days",flush=True); O=[]; t0=time.time()
with F.ThreadPoolExecutor(12) as P:
    for n,o in enumerate(P.map(g,J.items())):
        O+=o
        if n%500==0: print(n,round(time.time()-t0),flush=True)
pd.DataFrame(O,columns="c t ok b1 b02 a02 a1".split()).to_parquet("depth.parquet"); print("DONE",len(O),round(time.time()-t0))
