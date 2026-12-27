import os,sys,gc; h0=os.getcwd(); os.chdir("../factory_2026-12-27"); sys.path.insert(0,os.getcwd()); from factory import *; os.chdir(h0)
LX=((.20,.10,96),(.30,.12,168),(.40,.15,168)); CT=[c for c in COLS if c not in("size","age","toll24","toll8")]; CLIP=(-.18,.40)
def make(pk,X,A,G,lim=None):
    D=pd.read_pickle(pk); D=D[(D.t+H)%86400==0]
    if lim is not None: D=D[D.t>=lim]
    D=D.reset_index(drop=True); I,K=D.i.values.astype(np.int64),D.j.values.astype(np.int64); D["move"]=X["c"][I,K]/X["c"][I-24,K]-1; D["rel24"]=D.move-D.mid24; cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); D["surge"]=(cv[I,K]-cv[I-24,K])/np.maximum((cv[I-24,K]-cv[I-96,K])/3,1); del cv
    for k,(s,e) in enumerate(ACTS): r=path(I,K,s*np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*LX[e]); D[f"g{k}"]=r[:,0]; D[f"b{k}"]=r[:,1]; b=np.nan_to_num(r[:,1]).astype(int); D[f"ten{k}"]=-s*(np.exp(G["ten"][b]-G["ten"][I])-1)
    return D
def walk(D,a,b,seeds,purge=9):
    out=np.full((len(D),6),np.nan); q0=pd.date_range(a,b,freq="QS"); day=D.t.values//86400
    for s,e in zip(q0[:-1],q0[1:]):
        s_,e_=int(s.timestamp()),int(e.timestamp()); te=((D.t>=s_)&(D.t<e_)).values
        if not te.any(): continue
        for k in range(6):
            y=target(D,k,"ten"); tr=(D.t<s_-purge*86400).values&np.isfinite(y); w=pd.Series(day[tr]).map(pd.Series(day[tr]).value_counts()).values**-.5; ds=lgb.Dataset(D.loc[tr,CT].values,np.clip(y[tr],*CLIP),weight=w,free_raw_data=False)
            out[te,k]=np.mean([lgb.train(dict(objective="huber",alpha=.20,learning_rate=.03,num_leaves=12,min_data_in_leaf=400,feature_fraction=.5,bagging_fraction=.6,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=z),ds,250).predict(D.loc[te,CT].values) for z in range(seeds)],0)
    return out
def versus(R,Z,nm): w,v=week(R),week(Z); u=np.union1d(w.index,v.index); print(f"    weeks with the {nm}: {np.corrcoef(w.reindex(u).fillna(0),v.reindex(u).fillna(0))[0,1]:.2f}",flush=True)
if __name__=="__main__":
    a,b="2023-01-01","2025-01-01"; X=load(); m=(ts("2025-01-20")-T0)//H; X={k:(v[:m] if getattr(v,"ndim",1)==2 and k in("c","o","h","l","v") else v) for k,v in X.items() if k in("c","o","h","l","v","names")}; gc.collect(); A=fund_panel({**X})[:m]; G=shields(X,A); D=make("/home/claude/op/fac_DRAFT24.pkl",X,A,G); del X; gc.collect()
    q=(D.t>=ts(a)).values; print("moments",len(D),"without a learner: "+" ".join(f"{'long' if s>0 else 'short'} {int(100*LX[x][0])}/{int(100*LX[x][1])} {100*np.nanmean(target(D,k,'ten')[q]):+.2f}" for k,(s,x) in enumerate(ACTS)),flush=True); D.to_pickle("/home/claude/op/haul24.pkl")
    W=walk(D,a,b,3); np.save("/home/claude/op/haul24.npy",W); RD,_,RS=pickle.load(open("/home/claude/op/two_lanes24.pkl","rb"))
    for bar in(.01,.015,.02,.03): tell(f"  bar {100*bar:g}%",pick(D,W,"ten",bar,a,b,8),a,b)
    R=pick(D,W,"ten",.015,a,b,8); versus(R,RS,"Sheriff"); versus(R,RD,"Draft"); print("  bars held:",round(np.mean([x[3]-x[0] for x in R])),"hours")
