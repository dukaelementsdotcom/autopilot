"""opened once"""
from lib import *
yr=lambda t:pd.to_datetime(t,unit="s").dt.year.values; r5=lambda b:[round(float(q),6) for q in b]; W,v=load(END); print("data to",pd.to_datetime(W["o"].index.max(),unit="s"))
X=rel(table(W,v)); F={}
for h in (1,3):
    f=forecast(X,h,CUT,alpha=A); F[h]=f; har=forecast(X,h,CUT,["r_lv1","r_lv30"]); y=X[f"y{h}"].to_numpy()
    for lab,g in (("per coin",None),("market","t")):
        if g: q=pd.DataFrame({"t":X.t,"y":y,"f":f,"a":X.lv7,"b":har}).dropna().groupby("t").mean().reset_index()
        else: q=pd.DataFrame({"t":X.t,"y":y,"f":f,"a":X.lv7,"b":har}).dropna()
        q=q[q.t>=CUT]; E={k:(q.y-q[k]).to_numpy()**2 for k in "fab"}; best=min("ab",key=lambda k:E[k].mean()); G=E[best]-E["f"]; b=boot(q.t.values,G); Yr=yr(q.t); yy=[round(100*G[Yr==k].mean()/E[best][Yr==k].mean(),1) for k in (2024,2025,2026)]; gain=G.mean()/E[best].mean()
        print(f"Q1 {h}d {lab}: rows {len(q)} better than {'last week' if best=='a' else 'HAR'} by {100*gain:.1f}% (range {100*b[1]/E[best].mean():.1f} to {100*b[2]/E[best].mean():.1f}), against last week {100*(1-E['f'].mean()/E['a'].mean()):.1f}%, years {yy} ->","PASS" if gain>=.05 and b[1]>0 and min(yy)>0 else "FAIL")
def verdict(tag,X,Y,a,b):
    o=np.all([np.isfinite(Y[s][0])&np.isfinite(a[s])&np.isfinite(b[s]) for s in(1,-1)],0)&(X.t.values>=CUT); g=np.mean([(ll(Y[s][0],a[s])-ll(Y[s][0],b[s]))[o] for s in(1,-1)],0); k=boot(X.t[o].values,g); Yr=yr(X.t[o]); yy=[round(g[Yr==q].mean(),6) for q in (2024,2025,2026)]
    print(f"{tag}: rows {o.sum()} base {np.mean([ll(Y[s][0],a[s])[o].mean() for s in(1,-1)]):.5f} gain {r5(k)} sides {[round((ll(Y[s][0],a[s])-ll(Y[s][0],b[s]))[o].mean(),6) for s in(1,-1)]} years {yy} ->","PASS" if k[1]>0 and sum(q>0 for q in yy)>=2 else "FAIL")
X2=q2(rel(table(W,v,every=12)),W); st=CUT-365*DAY*2; f1,f3=(forecast(X2,h,st,alpha=A) for h in (1,3)); tc=touch_table(); stop=np.clip(1.25*X2.dvol24.to_numpy(),.015,.04)
for n,s in (("T_mix",((X2.lv1+X2.lv7+X2.lv30)/3).to_numpy()),("T_weather",.5*np.log((np.exp(2*f1)+np.exp(2*f3))/2))): ok=np.isfinite(s)&np.isfinite(stop); q=np.full(len(X2),np.nan); q[ok]=lg(tc(stop[ok],s[ok])); X2[n]=q
Y={s:barrier(W,X2,s) for s in(1,-1)}; verdict("Q2 +2% in 48 h",X2,Y,*({s:lin(X2,c,Y[s][0],CUT) for s in(1,-1)} for c in (BASE+["T_mix"],BASE+["T_mix","T_weather"])))
X3=session(W,v); X3["wS"]=wsession(X3,st); o=(X3.t>=CUT)&X3.wS.notna()&X3.yS.notna(); e=lambda q:((X3.yS-q)[o]**2).mean(); print("   next 8 hours, error: last 8 h",round(e(X3.last8),4),"last week",round(e(X3.lv7),4),"weather",round(e(X3.wS),4))
Y={s:barrier(W,X3,s,.01125,8) for s in(1,-1)}; verdict("Q2b +1.125% in 8 h",X3,Y,*({s:lin(X3,c,Y[s][0],CUT) for s in(1,-1)} for c in (KNOWN8,KNOWN8+["wS"])))
c=W["c"]["BTC"]; sma=c.shift(1).rolling(24*50).mean(); px=c.shift(1); m=pd.DataFrame({"t":X.t,"w":F[3],"n":X.lv30}).dropna().groupby("t").mean(); O=W["o"]; mk=(O.shift(-72)/O-1).mean(axis=1); d=pd.DataFrame({"r":mk.reindex(m.index),"up":(px>sma).reindex(m.index),"calm":m.w<m.n})
d=d[(d.index>=CUT)&d.r.notna()]; d["s"]=np.where(d.up,1,-1)
for lab,q in (("Q3 calm days (the rule)",d[d.calm]),("   for information: wild days, no call",d[~d.calm])): k=boot(q.index.values,(q.s*q.r).to_numpy()-.0025); print(lab,len(q),"days, after costs % per 3 days",[round(100*z,3) for z in k[:3]],"p",round(k[3],4),"->",("PASS" if k[0]>0 and k[3]<=.05 else "FAIL") if "rule" in lab else "")
