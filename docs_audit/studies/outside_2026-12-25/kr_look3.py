"""learning years only: the bell, fever, and Korean opening days"""
from kr import *
X=load(); n=(ts("2025-01-01")-T0)//H; X={k:(v[:n] if k!="names" else v) for k,v in X.items()}; C,V=krw(X); has=np.isfinite(C).sum(0)>200; nm=X["names"][has]; X={k:(v[:,has] if k!="names" else v[has]) for k,v in X.items()}; C,V=C[:,has],V[:,has]; a0=(ts("2022-01-10")-T0)//H; o=np.log(X["o"]); lc=np.log(X["c"]); lv=X["live"]; Pi,d,usd=island(X,C,V,24); sh=roll(usd,24)/np.maximum(roll(X["v"],24),1)
r=np.full(o.shape,np.nan); r[:-1]=o[1:]-o[:-1]; r=np.where(lv,r,np.nan); r-=np.nanmean(r,1,keepdims=True); hod=np.arange(n)%24; yrs=pd.to_datetime(np.arange(n)*H+T0,unit="s").year.values
S=pd.DataFrame(np.where(lv&np.isfinite(sh)&(sh>0),sh,np.nan)).rank(axis=1,pct=True).values
print("THE BELL: most Korean third minus least Korean third, % per hour starting at (UTC)")
for y in(2022,2023,2024):
    row=[]
    for h in range(24): q=(hod==h)&(yrs==y); a,b=r[q][S[q]>=.67],r[q][S[q]<=.33]; row.append(f"{100*(np.nanmean(a)-np.nanmean(b)):+.2f}")
    print(y," ".join(row))
print("FEVER: Korean share of the last 3 h against its own 7 days, next 4 / 12 / 24 h against the average coin")
s3=np.log(roll(usd,3)/np.maximum(roll(X["v"],3),1)+1e-4); z=(s3-pd.DataFrame(s3).rolling(168,min_periods=100).mean().shift(3).values)/pd.DataFrame(s3).rolling(168,min_periods=100).std().shift(3).values; rk=np.full(o.shape,np.nan); rk[3:]=lc[3:]-lc[:-3]
for lo,hi in((-9,-2),(-2,-1),(1,2),(2,3),(3,4),(4,9)):
    for sg in(1,-1):
        row=[]
        for hz in(4,12,24): f=np.full(o.shape,np.nan); f[:-hz-1]=o[1+hz:]-o[1:-hz]; f-=np.nanmean(np.where(lv,f,np.nan),1,keepdims=True); q=lv&(z>=lo)&(z<hi)&(np.sign(rk)==sg)&np.isfinite(f)&(usd>=5e4); q[:a0]=False; row.append(f"{100*np.nanmean(f[q]):+.2f}")
        print(f"  share {lo}..{hi} sd, coin {'up' if sg>0 else 'down'}",*row,q.sum())
print("OPENING DAY in Seoul: coin already on Binance when the first won trade happened"); ev=[]
for j,s in enumerate(nm):
    i=np.flatnonzero(np.isfinite(C[:,j]));
    if not len(i): continue
    t=i[0]
    if t>a0+24 and t<n-72 and np.isfinite(X["c"][t-48:t,j]).all(): ev.append((t,j))
print(len(ev),"events"); P=np.array([[lc[t+k,j]-lc[t-1,j] for k in(-24,-6,-3,-2,0,1,3,6,12,24,48)] for t,j in ev])
if len(ev): print("hours after",(-24,-6,-3,-2,0,1,3,6,12,24,48)); print("mean",(100*P.mean(0)).round(2)); print("median",(100*np.median(P,0)).round(2)); print([str(nm[j]) for t,j in ev])
