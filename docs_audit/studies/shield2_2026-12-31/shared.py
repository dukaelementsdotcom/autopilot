import os,sys; import numpy as np,pandas as pd
D=pd.read_parquet("/home/claude/liq/sh2.parquet"); F=.0014; m=D.beta.clip(.3,2); D["m"]=m; f=D.NONE; ten=-(D.MATCH-f+m*F)/(m*D.s); w=np.where((D.tr7>0)==(D.s<0),1.,.5); D["LESS"]=f-w.mean()*m*(D.s*ten+F); print("average share of shield in REGIME",round(w.mean(),2))
# one shield: trades of the same hour are netted; every trade carries its part of the saving
ev=pd.concat([pd.DataFrame(dict(h=D.i+1,x=-D.s*m,k=D.index)),pd.DataFrame(dict(h=D.e+1,x=D.s*m,k=D.index))]); hh=ev.groupby("h").x.agg(net=lambda v:abs(v.sum()),gross=lambda v:v.abs().sum()); ev=ev.join((hh.net/hh.gross).rename("q"),on="h"); q=ev.groupby("k").q.mean(); D["SHARED"]=f-m*(D.s*ten+F*q); print(f"shield traded: {hh.net.sum()/hh.gross.sum():.0%} of separate shields")
t=np.arange(D.i.min(),D.e.max()+1); net=np.zeros(len(t)+2); gr=np.zeros(len(t)+2)
for a,b,s,x in zip(D.i+1,D.e+1,D.s,m): net[a-t[0]]-=s*x; net[b-t[0]]+=s*x; gr[a-t[0]]+=x; gr[b-t[0]]-=x
net,gr=np.abs(np.cumsum(net)),np.cumsum(gr); print(f"shield held: {net.sum()/gr.sum():.0%} of separate shields")
fall=lambda x:(lambda c:(np.maximum.accumulate(c)-c).max())(np.r_[0,np.cumsum(x)]); V=["NOW","MATCH","SHARED","LESS","REGIME"]
for y in("2023-24","2025","2026"): o=D[D.y==y].groupby("e")[V].sum(); print(y," | ".join(f"{v} profit {100*o[v].sum():.0f} fall {100*fall(o[v].values):.0f}" for v in V))
D["wk"]=D.t0//604800; W=[z[V].values for _,z in D.sort_values("e").groupby("wk")]; rng=np.random.default_rng(0); d=[];p=[]
for _ in range(2000): Q=np.concatenate([W[k] for k in rng.integers(0,len(W),len(W))]); c=np.vstack([np.zeros(5),np.cumsum(Q,0)]); d.append((np.maximum.accumulate(c)-c).max(0)); p.append(c[-1]/len(Q))
d,p=np.array(d),np.array(p)
for a,b in((2,0),(4,3),(4,2)): print(f"{V[a]} against {V[b]}: profit a trade {100*np.median(p[:,a]-p[:,b]):+.3f}%, higher in {100*(p[:,a]>p[:,b]).mean():.0f}% | fall {100*(np.median(d[:,a]/d[:,b])-1):+.0f}%, smaller in {100*(d[:,a]<d[:,b]).mean():.0f}%")
