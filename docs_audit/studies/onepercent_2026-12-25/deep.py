from sheriff import *
CD="/home/claude/op/deep.pkl"; BIG="ETH SOL XRP DOGE ADA AVAX LINK LTC DOT BCH".split(); EXS=((.10,.08,24),(.15,.08,48),(.08,.04,24)); ACTS=[(s,e) for e in range(3) for s in(1,-1)]
@njit
def path(I,J,S,o,h,l,c,fu,tp,sl,hz):
    """gross of fees: result with toll, last bar held"""
    out=np.full((len(I),2),np.nan)
    for q in range(len(I)):
        t,j,s=I[q],J[q],S[q]
        if t+1+hz>=len(o) or not o[t+1,j]>0: continue
        p=o[t+1,j]; f=0.; r=np.nan; b=t+1
        for a in range(t+1,t+1+hz):
            if a>t+1: f-=s*fu[a,j]
            if not h[a,j]>0: continue
            b=a; r=s*(c[a,j]/p-1)
            if (s>0 and l[a,j]<=p*(1-sl)) or (s<0 and h[a,j]>=p*(1+sl)): r=-sl; break
            if (s>0 and h[a,j]>=p*(1+tp)) or (s<0 and l[a,j]<=p*(1-tp)): r=tp; break
        out[q,0]=r+f; out[q,1]=b
    return out
def shields(X,A):
    """cumulative value of one dollar long in each shield, toll paid, at the OPEN and at the CLOSE of each hour"""
    n=[str(x) for x in X["names"]]; R={}
    for nm,L in(("btc",["BTC"]),("ten",BIG)):
        js=[n.index(b) for b in L]; c=pd.DataFrame(X["c"][:,js]).ffill().values; g=np.nanmean(np.diff(np.log(c),axis=0,prepend=np.nan*c[:1])-A[:,js],1); R[nm]=np.cumsum(np.nan_to_num(g))
    return R
def deep():
    if os.path.exists(CD): return pd.read_pickle(CD)
    X=load(); A=fund_panel(X); P=[]
    for lim in(.10,.15,.20,.30,.45):
        E=[e for e in events(X,lim) if e[0]*H+T0>=ts("2022-01-01")]; D=pd.concat([feats(X,E,A),hold(X,E)],axis=1); D["i"]=[e[0] for e in E]; D["j"]=[e[1] for e in E]; D["step"]=[lim*e[2] for e in E]; P.append(D); print(lim,len(D),flush=True)
    D=pd.concat(P,ignore_index=True); D["a_"]=D.step.abs(); D["sg"]=np.sign(D.step); D=D.sort_values(["i","a_"]).drop_duplicates(["i","j"],keep="last").drop(columns=["a_","sg"]).reset_index(drop=True)
    # the whole market at that moment, from what was known at the close of hour i
    n=len(X["c"]); up=np.bincount(D.i[D.step>0],minlength=n+1)[:n]; dn=np.bincount(D.i[D.step<0],minlength=n+1)[:n]; cs=lambda x,k:np.cumsum(x)-np.concatenate([np.zeros(k),np.cumsum(x)[:-k]]); i=D.i.values
    for k in(24,72): D[f"ups{k}"]=cs(up,k)[i]; D[f"downs{k}"]=cs(dn,k)[i]
    c=np.where(X["live"],X["c"],np.nan); m24=np.full(n,np.nan); m24[24:]=np.nanmedian(c[24:]/X["c"][:-24]-1,1); m7=np.full(n,np.nan); m7[168:]=np.nanmedian(c[168:]/X["c"][:-168]-1,1); D["mid24"]=m24[i]; D["mid7"]=m7[i]; b=X["c"][:,list(X["names"]).index("BTC")]; D["btc7"]=b[i]/b[i-168]-1; D["rel24"]=D.move-D.mid24
    s=pd.Series(D.crowd.values,index=pd.to_datetime(D.i*H,unit="s")); D["midcrowd"]=s.rolling("72h",min_periods=5).median().values; D["relcrowd"]=D.crowd-D.midcrowd      # rows up to and including this one, in time order
    I,J=D.i.values.astype(np.int64),D.j.values.astype(np.int64); G=shields(X,A)
    for k,(s,e) in enumerate(ACTS):
        r=path(I,J,s*np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*EXS[e]); D[f"g{k}"]=r[:,0]; D[f"b{k}"]=r[:,1]; b=np.nan_to_num(r[:,1]).astype(int)
        for nm in G: D[f"{nm}{k}"]=-s*(np.exp(G[nm][b]-G[nm][I])-1)                                   # from the close of the signal hour (= next open) to the close of the last hour
    D["t"]=D.i*H+T0; D.to_pickle(CD); return D
MKT="ups24 ups72 downs24 downs72 mid24 mid7 btc7 rel24 midcrowd relcrowd".split(); COLS=OWN+HOLD+MKT
def target(D,k,sh): return D[f"g{k}"].values-.0025+(0 if sh=="none" else D[f"{sh}{k}"].values-.001)
def walk2(D,sh,a,b,acts=range(6),seeds=3,cols=COLS):
    out=np.full((len(D),6),np.nan); q0=pd.date_range(a,b,freq="QS"); day=D.t.values//86400
    for s,e in zip(q0[:-1],q0[1:]):
        s_,e_=int(s.timestamp()),int(e.timestamp()); te=((D.t>=s_)&(D.t<e_)).values
        if not te.any(): continue
        Xt=D.loc[te,cols].values
        for k in acts:
            y=target(D,k,sh); tr_=(D.t<s_-5*86400).values&np.isfinite(y); w=pd.Series(day[tr_]).map(pd.Series(day[tr_]).value_counts()).values**-.5; ds=lgb.Dataset(D.loc[tr_,cols].values,np.clip(y[tr_],-.12,.16),weight=w,free_raw_data=False)
            out[te,k]=np.mean([lgb.train(dict(objective="huber",alpha=.10,learning_rate=.03,num_leaves=12,min_data_in_leaf=400,feature_fraction=.5,bagging_fraction=.6,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=z),ds,250).predict(Xt) for z in range(seeds)],0)
    return out
if __name__=="__main__":
    D=deep(); print(len(D),flush=True); D=D[D.t<ts("2025-01-01")].reset_index(drop=True)
    for sh in("none","btc","ten"): P=walk2(D,sh,"2023-01-01","2025-01-01"); np.save(f"/home/claude/op/d24_{sh}.npy",P); print(sh,flush=True)
