from lib import *
W,v=load(CUT); X=session(W,v); st=1609459200; s2=st+365*DAY; X["wS"]=wsession(X,st); ok=np.isfinite(X.wS)&np.isfinite(X.yS)&(X.t>=st)
e=lambda q:np.mean((X.yS-q)[ok]**2); print("next 8 hours: error last week",round(e(X.lv7),4),"last 8 h",round(e(X.last8),4),"same hours 28 days",round(e(X.same),4),"weather",round(e(X.wS),4))
Y={s:barrier(W,X,s,.01125,8) for s in(1,-1)}; S={"known":KNOWN8,"known + WEATHER":KNOWN8+["wS"],"stop + WEATHER":["stop","wS"]}; P={n:{s:lin(X,c,Y[s][0],s2) for s in(1,-1)} for n,c in S.items()}
o=np.all([np.isfinite(Y[s][0])&np.isfinite(P[n][s]) for n in S for s in(1,-1)],0)
for n in S: print(f"{n:18s} both {np.mean([ll(Y[s][0],P[n][s])[o].mean() for s in(1,-1)]):.5f}")
for n in ("known + WEATHER","stop + WEATHER"): g=np.mean([(ll(Y[s][0],P["known"][s])-ll(Y[s][0],P[n][s]))[o] for s in(1,-1)],0); print("gain",n,[round(float(q),6) for q in boot(X.t[o],g)])
# the book by weather
X=rel(table(W,v)); coins=list(W["o"].columns); data=book_data(W,CUT,coins); r,_=account(sized(None,data),data); days=data[0]; X["w3"]=forecast(X,3,st,alpha=A); m=X.groupby("t").agg(w=("w3","mean"),n=("lv30","mean")); z=(m.w-m.n).reindex(days*DAY).to_numpy(); u=np.isfinite(z)&(days*DAY>=st); q=pd.qcut(z[u],4,labels=False)
print("the book by expected weather against the last 30 days, calmest to wildest quarter: Sharpe",[round(r[u][q==i].mean()/r[u][q==i].std()*365**.5,2) for i in range(4)],"daily %",[round(100*r[u][q==i].mean(),3) for i in range(4)],"risk",[round(r[u][q==i].std()*365**.5,2) for i in range(4)])
