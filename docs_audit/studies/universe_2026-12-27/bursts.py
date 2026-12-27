import sys,time,os,pickle,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/autopilot"); import rm.inventions as IV; H=3600
LAB=set(pd.read_csv("/tmp/aud/lab49.csv").iloc[:,0]); S=lambda c:c[4:] if c.startswith("1000") and not c.startswith("1000000") else c; labs={S(c) for c in LAB}
info={x["symbol"][:-4]:x.get("isRwa")=="YES" for x in IV.get("contracts")}; Q=IV.quotes(IV.get("tickers")); bg={S(c):c for c in Q if not info.get(c,True)}
d=pd.read_parquet("/tmp/feeds/rec_liq.parquet"); d["c"]=d.coin.map(S); d=d[d.c.isin(bg)]; t0,t1=int(d.t.min()),int(d.t.max()); T=np.arange(t0,t1+1,H); print("crypto coins with liquidations and a Bitget price",d.c.nunique(),"lab",len(set(d.c)&labs))
f="/home/claude/op/uni_px.pkl"
if not os.path.exists(f):
    def one(c):
        o=[]; a=t0
        while a<t1+30*H: q=IV.candles(bg[c],"1H",a,min(a+190*H,int(time.time())//H*H)); o+=q; a+=190*H
        return {int(x[0]):(x[1],x[4]) for x in o}
    C=sorted(set(d.c)); P={}
    for k in range(4):
        L=[c for c in C if c not in P]; G=IV.many({c:(lambda c=c:one(c)) for c in L},time.time()+130,8); P.update({c:v for c,v in G.items() if v}); print(len(P),"of",len(C),flush=True)
        if len(P)>=.97*len(C): break
    pickle.dump(P,open(f,"wb"))
P=pickle.load(open(f,"rb")); O=pd.DataFrame({c:{t:v[0] for t,v in p.items()} for c,p in P.items()}).sort_index(); O=O.reindex(np.arange(t0,O.index.max()+1,H)); print("prices",O.shape,"filled",round(O.notna().mean().mean(),2))
R={h:(O.shift(-h)/O-1) for h in(4,24)}; M={h:R[h].median(axis=1) for h in R}; out=[]
for side,col,oth in((-1,"liqL","liqS"),(1,"liqS","liqL")):
    A=d.pivot_table(index="t",columns="c",values=col,aggfunc="sum").reindex(T).fillna(0.); B=d.pivot_table(index="t",columns="c",values=oth,aggfunc="sum").reindex(T).fillna(0.); N=A.shift(1).rolling(168,min_periods=48).mean().clip(lower=2000); sig=(A>=10*N)&(A>=1e5)&(A>=.9*(A+B))
    for c in sig.columns:
        if c not in O: continue
        last=-1e18
        for t in sig.index[sig[c].values]:
            if t-last<6*H: continue
            e=t+H
            if e not in O.index: continue
            last=t; out.append((t,c,side,A.at[t,c],*[R[h].at[e,c] for h in(4,24)],*[M[h].at[e] for h in(4,24)]))
X=pd.DataFrame(out,columns="t c side usd r4 r24 m4 m24".split()); X["lab"]=X.c.isin(labs); sp={c:(Q[b][1]-Q[b][0])/Q[b][0] for c,b in bg.items()}; X["sp"]=X.c.map(sp); days=(t1-t0)/86400
for g,q in(("LAB",X.lab),("REST",~X.lab)):
    z=X[q]; ex=.0025 if g=="LAB" else .0025+max(0,z.sp.median()-X[X.lab].sp.median()); print(f"\n{g}: bursts {len(z)}, {len(z)/days:.1f} a day on {z.c.nunique()} coins; middle spread {100*z.sp.median():.3f}%, cost used {100*ex:.2f}%")
    for s,n in((-1,"longs flushed"),(1,"shorts squeezed")):
        for h in(4,24):
            y=z[z.side==s].dropna(subset=[f"r{h}"]); f_=s*(y[f"r{h}"]-y[f"m{h}"])
            for way,v in(("go with it",f_-ex),("go against it",-f_-ex)):
                v=v.clip(-.3,.3); dd=v.groupby(y.t//86400).mean(); print(f"   {n:16s} {way:14s} {h:2d} h: {len(v):4d} on {len(dd)} days, each {100*v.mean():+.2f}% middle {100*v.median():+.2f}% day t {dd.mean()/dd.std(ddof=1)*len(dd)**.5:+.1f}")
print("\nsize of the move after a burst (24 h, middle, without sign): LAB",round(100*(X[X.lab].r24-X[X.lab].m24).abs().median(),1),"% REST",round(100*(X[~X.lab].r24-X[~X.lab].m24).abs().median(),1),"%")
