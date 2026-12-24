"""learning years only: the ferry split by how Korean the coin is, and by how fresh the gap is"""
from kr import *
X=load(); n=(ts("2025-01-01")-T0)//H; X={k:(v[:n] if k!="names" else v) for k,v in X.items()}; C,V=krw(X); has=np.isfinite(C).sum(0)>500; X={k:(v[:,has] if k!="names" else v[has]) for k,v in X.items()}; C,V=C[:,has],V[:,has]; a0=(ts("2022-01-10")-T0)//H; o=np.log(X["o"]); lv=X["live"]
Pi,d,usd=island(X,C,V,24); sh=roll(usd,24)/np.maximum(roll(X["v"],24),1); ok=lv&(usd>=1e5)&np.isfinite(d); ok[:a0]=False; print("coins",has.sum(),"rows",ok.sum(),"Korean share quantiles",np.nanpercentile(sh[ok],(10,33,50,67,90)).round(3)); qs=np.nanpercentile(sh[ok],(33,67)); d1=d-shift(d,1)
F_={}
for hz in(1,2,4,8):
    f=np.full(o.shape,np.nan); f[:-hz-1]=o[1+hz:]-o[1:-hz]; F_[hz]=f-np.nanmean(np.where(lv,f,np.nan),1,keepdims=True)
B=((-.5,-.02),(-.02,-.01),(-.01,-.005),(-.005,-.003),(.003,.005),(.005,.01),(.01,.02),(.02,.5))
def tab(nm,m):
    for hz in(1,4,8):
        row=[]
        for lo,hi in B: q=ok&m&(d>=lo)&(d<hi)&np.isfinite(F_[hz]); row.append(f"{100*np.nanmean(F_[hz][q]):+.2f}({q.sum()})" if q.sum()>30 else "-")
        print(f"{nm:22s}{hz} h "," ".join(row))
print("gap buckets %",[f"{100*a:g}..{100*b:g}" for a,b in B]); tab("little Korea",sh<qs[0]); tab("some Korea",(sh>=qs[0])&(sh<qs[1])); tab("much Korea",sh>=qs[1]); tab("fresh (this hour)",np.sign(d1)*np.sign(d)*abs(d1)>=.7*abs(d)); tab("old",np.sign(d1)*np.sign(d)*abs(d1)<.3*abs(d))
r1=np.full(o.shape,np.nan); lc=np.log(X["c"]); r1[1:]=lc[1:]-lc[:-1]; rk=np.full(o.shape,np.nan); lk=np.log(C); rk[1:]=lk[1:]-lk[:-1]; rk-=np.nanmedian(rk,1,keepdims=True); r1-=np.nanmedian(np.where(lv,r1,np.nan),1,keepdims=True)
tab("Korea moved it",abs(rk)>=1.5*abs(r1)); tab("Binance moved it",abs(rk)<.7*abs(r1))
