"""learning years only: what Binance does after the island premium leaves its habit (no exits, plain hours)"""
from kr import *
X=load(); n=(ts("2025-01-01")-T0)//H; X={k:(v[:n] if k!="names" else v) for k,v in X.items()}; C,V=krw(X); has=np.isfinite(C).sum(0)>500; X={k:(v[:,has] if k!="names" else v[has]) for k,v in X.items()}; C,V=C[:,has],V[:,has]; print("coins",has.sum()); a0=(ts("2022-01-10")-T0)//H
o=np.log(X["o"]); lv=X["live"]
for look in(24,72,):
    Pi,d,usd=island(X,C,V,look); ok=lv&(usd>=1e5)&np.isfinite(d); ok[:a0]=False; print("look",look,"rows",ok.sum(),"sd of the gap %",round(100*np.nanstd(d[ok]),3))
    for hz in(1,4,12,24):
        f=np.full(o.shape,np.nan); f[:-hz-1]=o[1+hz:]-o[1:-hz]; m=np.nanmean(np.where(lv,f,np.nan),1,keepdims=True); g=f-m; row=[]
        for lo,hi in((-.5,-.03),(-.03,-.015),(-.015,-.007),(-.007,-.003),(-.003,.003),(.003,.007),(.007,.015),(.015,.03),(.03,.5)):
            q=ok&(d>=lo)&(d<hi)&np.isfinite(g); row.append(f"{100*np.nanmean(g[q]):+.2f}({q.sum()})" if q.sum()>20 else "-")
        print(f"  {hz:2d} h, against the average coin:"," ".join(row))
