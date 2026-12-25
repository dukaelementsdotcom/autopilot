from disbelief import *; import lightgbm as lgb
C="/home/claude/op/marshal.pkl"; ACT=((1,.10,.08,24),(-1,.10,.08,24),(1,.15,.08,48),(-1,.15,.08,48))
def table():
    if os.path.exists(C): return pd.read_pickle(C)
    X=load(); A=fund_panel(X); P=[]
    for lim,sg in((.10,1),(.15,1),(.20,1),(.30,1),(.45,1),(.20,-1)):
        E=[e for e in events(X,lim) if e[0]*H+T0>=ts("2022-01-01") and e[2]==sg]; D=pd.concat([feats(X,E,A),hold(X,E)],axis=1); D["i"]=[e[0] for e in E]; D["j"]=[e[1] for e in E]; D["step"]=lim*sg; P.append(D); print(lim,sg,len(D),flush=True)
    D=pd.concat(P,ignore_index=True).sort_values(["i","step"]).reset_index(drop=True); D["step_"]=D.step.abs(); D=D.sort_values(["i","step_"]).drop_duplicates(["i","j"],keep="last").reset_index(drop=True).drop(columns="step_"); I,J=D.i.values,D.j.values
    for k,(s,*ex) in enumerate(ACT): D[f"y{k}"]=sim(I,J,s*np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex)
    D["t"]=D.i*H+T0; D.to_pickle(C); return D
OWN="move last1 last3 surge late vol24 take24 take3 size age move7d place toll24 toll8 btc24 jump fromhigh step".split(); HOLD="oi24 oi3 oi_vol crowd crowd24 big big24 topacc big_crowd big_crowd24 crowd3 big3 taker3".split()
def walk(D,cols,a,b):
    out=np.full((len(D),4),np.nan); q0=pd.date_range(a,b,freq="QS")
    for s,e in zip(q0[:-1],q0[1:]):
        s_,e_=int(s.timestamp()),int(e.timestamp()); te=((D.t>=s_)&(D.t<e_)).values
        if not te.any(): continue
        for k in range(4):
            y=D[f"y{k}"].values; tr_=((D.t<s_-5*86400)).values&np.isfinite(y); P=np.zeros(te.sum()); w=1/D[tr_].groupby(D.t[tr_]//86400).t.transform("size").values**.5      # a crowded day does not count many times over
            for seed in range(4): P+=lgb.train(dict(objective="huber",alpha=.10,learning_rate=.03,num_leaves=12,min_data_in_leaf=250,feature_fraction=.5,bagging_fraction=.6,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=seed),lgb.Dataset(D.loc[tr_,cols],np.clip(y[tr_],-.12,.16),weight=w),250).predict(D.loc[te,cols])/4
            out[te,k]=P
    return out
def book(D,P,bar,a,b,places=9999):
    """best action of each event above the bar; a coin once until its trade is over"""
    q=(D.t>=ts(a))&(D.t<ts(b)-3*86400); d=D[q]; p=P[q.values]; k=np.nanargmax(np.where(np.isfinite(p),p,-9),1); z=p[np.arange(len(p)),k]; busy={}; R=[]
    for n,(t,j) in enumerate(zip(d.t.values,d.j.values)):
        if z[n]<bar or t<busy.get(j,0): continue
        y=d[f"y{k[n]}"].values[n]
        if np.isfinite(y): R.append((t,y,24 if k[n]<2 else 48,ACT[k[n]][0])); busy[j]=t+(24 if k[n]<2 else 48)*H
    return R
def tell(tag,R,a,b):
    if len(R)<20: print(f"{tag} n {len(R)}"); return
    r=np.array([x[1] for x in R]); t=np.array([x[0] for x in R]); m,tt=tw(r,t); nd=(ts(b)-ts(a))/86400; y=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([y.year,(y.month-1)//6]).mean(); L=np.array([x[3] for x in R])>0; dd=pd.Series(r).groupby(t//86400).mean()
    print(f"{tag:30s} n {len(r):5d} on {7*len(dd)/nd:.1f} days a week, won {100*(r>0).mean():.0f}%, a trade {m:+.2f}% (t {tt:+.1f}), mean of days {100*dd.mean():+.2f}%, half-years {[float(round(100*v,1)) for v in hy]}, long {100*r[L].mean() if L.any() else 0:+.2f}% ({L.sum()}) short {100*r[~L].mean() if (~L).any() else 0:+.2f}%",flush=True)
if __name__=="__main__":
    D=table(); print(len(D)); D=D[D.t<ts("2025-01-01")].reset_index(drop=True)
    for nm,cols in(("ALL",OWN+HOLD),("own only",OWN)):
        P=walk(D,cols,"2023-01-01","2025-01-01"); np.save(f"/home/claude/op/m24_{nm[:3]}.npy",P)
        for bar in(0,.0025,.005,.0075,.01,.0125,.015,.02,.03): tell(f"{nm} bar {100*bar:g}%",book(D,P,bar,"2023-01-01","2025-01-01"),"2023-01-01","2025-01-01")
