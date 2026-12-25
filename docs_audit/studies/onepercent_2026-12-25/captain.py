from pool import *
SN=["sheriff","birth","door","fever","conductor","arbiter"]
def records(Z):
    """recent record of the strategy itself and of the whole pool, closed trades only"""
    out=pd.DataFrame(index=Z.index)
    def rec(b,y,i,k): o=np.argsort(b,kind="stable"); cy=np.cumsum(np.r_[0,y[o]]); n=np.searchsorted(b[o],i,side="right"); m=np.maximum(n-k,0); return np.where(n>0,(cy[n]-cy[m])/np.maximum(n-m,1),np.nan)
    for k in(10,40):
        out[f"own{k}"]=np.nan
        for s in SN: q=(Z.strat==s).values; out.loc[q,f"own{k}"]=rec(Z.b.values[q],Z.y.values[q],Z.i.values[q],k)
    out["pool100"]=rec(Z.b.values,Z.y.values,Z.i.values,100); out["sid"]=Z.strat.map(SN.index).values; out["same"]=Z.groupby(["i","s"]).y.transform("size").values/Z.groupby("i").y.transform("size").values; out["crowdhour"]=Z.groupby("i").y.transform("size").values
    return out
COIN="last1 last3 move surge late vol24 take24 take3 size age move7d place toll24 toll8 btc24 jump fromhigh".split(); MK="ups24 downs24 ups72 downs72 mid24 mid7 btc7 btcvol midcrowd".split(); BASE=["s","tp","sl","hz","conf"]
def cap_walk(Z,R,cols,a,b,seeds=6):
    F_=pd.concat([Z.reset_index(drop=True),R.reset_index(drop=True)],axis=1); F_=F_.loc[:,~F_.columns.duplicated()]; out=np.full(len(Z),np.nan); q0=pd.date_range(a,b,freq="QS"); day=Z.i.values//24
    for s,e in zip(q0[:-1],q0[1:]):
        s_,e_=int(s.timestamp()),int(e.timestamp()); te=((Z.t>=s_)&(Z.t<e_)).values; tr_=(Z.t<s_-5*86400).values
        if not te.any(): continue
        # a day counts by its square root; every strategy gets the same total weight as a third of the Sheriff at most
        w=pd.Series(day[tr_]).map(pd.Series(day[tr_]).value_counts()).values**-.5; ds=lgb.Dataset(F_.loc[tr_,cols].astype(float).values,np.clip(Z.y.values[tr_],-.12,.16),weight=w,free_raw_data=False)
        out[te]=np.mean([lgb.train(dict(objective="huber",alpha=.10,learning_rate=.03,num_leaves=8,min_data_in_leaf=150,feature_fraction=.5,bagging_fraction=.6,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=z),ds,200).predict(F_.loc[te,cols].astype(float).values) for z in range(seeds)],0)
    return out
def play(Z,score,bar,a,b,places=8,side=6,lev=5,keep=None):
    """one account: strongest first; hourly marked; lev = dollars of coin per dollar of margin (10x on both legs = 5)"""
    X=play.X; c,o,G=X; q=np.flatnonzero((Z.t>=ts(a)).values&(Z.t<ts(b)-4*86400).values&(score>=bar)&(True if keep is None else keep)); I=Z.i.values; q=q[np.lexsort((-score[q],I[q]))]; J=Z.j.values; S=Z.s.values; B=Z.b.values.astype(int); Y=Z.y.values; ar=(Z.strat=="arbiter").values; op=[]; T_=[]; eq=pk=500.; dd=0; n=0; t=I[q[0]]; end=B[q].max()+1; E={}
    while t<=end:
        for x in [x for x in op if B[x[0]]<=t]: eq+=x[1]*Y[x[0]]; op.remove(x)
        m=0.
        for k,v,p in op: g=S[k]*((c[t,J[k]] if c[t,J[k]]>0 else p)/p-1); m+=v*(g-(0 if ar[k] else S[k]*(np.exp(G["ten"][t]-G["ten"][I[k]])-1)))
        v=eq+m; pk=max(pk,v); dd=max(dd,1-v/pk); E[t//720]=v
        while n<len(q) and I[q[n]]<=t:
            k=q[n]; n+=1
            if len(op)>=places or any(J[x[0]]==J[k] for x in op) or sum(S[x[0]]==S[k] for x in op)>=side: continue
            op.append((k,v*.30/places*lev,o[t+1,J[k]])); T_.append(k)
        t+=1
    return np.array(T_),eq,dd,np.array(list(E.values()))
def tell2(tag,Z,r,a,b):
    k,eq,dd,E=r; y=Z.y.values[k]; t=Z.t.values[k]; m,tt=tw(y,t); nd=(ts(b)-ts(a))/86400; yy=pd.to_datetime(t,unit="s"); hy=pd.Series(y).groupby([yy.year,(yy.month-1)//(3 if nd<400 else 6)]).mean(); mix=Z.strat.iloc[k].value_counts().to_dict(); mo=np.diff(np.log(E))
    print(f"{tag:38s} n {len(k):4d} {7*len(k)/nd:4.1f}/wk on {7*len(np.unique(t//86400))/nd:.1f} d, won {100*(y>0).mean():.0f}% {100*y.mean():+.2f}% t {tt:+.1f} parts {[float(round(100*v,1)) for v in hy]} | 10x: ${eq:,.0f} a month {100*((eq/500)**(30.44/nd)-1):+.1f}% fall {100*dd:.0f}% months up {100*(mo>0).mean():.0f}% | {mix}",flush=True)
if __name__=="__main__":
    Z=build(); Z=Z[Z.t<ts("2025-01-01")].reset_index(drop=True); R=records(Z); play.X=XG(); a,b="2024-01-01","2025-01-01"
    base=np.where(Z.strat=="sheriff",Z.conf,np.where(Z.strat.isin(["birth","door"]),.02,0)); tell2("NO CAPTAIN: Sheriff 1%+, birth, door",Z,play(Z,base,.01,a,b),a,b); tell2("everything as it comes",Z,play(Z,np.random.default_rng(0).random(len(Z)),0,a,b),a,b)
    V={"captain, all readings":BASE+COIN+HOLD+MK+["own10","own40","pool100","sid","same","crowdhour"],"captain without the records":BASE+COIN+HOLD+MK+["sid"],"captain: strategy, record, market only":BASE+MK+["own10","own40","pool100","sid"]}
    for nm,cl in V.items():
        p=cap_walk(Z,R,cl,a,"2025-01-01"); np.save("/home/claude/op/cap24_%d.npy"%list(V).index(nm),p); p=np.where(np.isfinite(p),p,-9)
        for bar in(.0025,.005,.0075,.01,.015): tell2(f"{nm[:28]} {100*bar:g}%",Z,play(Z,p,bar,a,b),a,b)
        for s in SN[:5]: q=(Z.strat==s).values&(p>-9); print(f"     {s}: all {100*Z.y[q].mean():+.2f}% | captain's upper half {100*Z.y[q&(p>=np.median(p[q]))].mean():+.2f}%, top fifth {100*Z.y[q&(p>=np.quantile(p[q],.8))].mean():+.2f}%")
