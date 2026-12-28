import os,sys,gc; h0=os.getcwd(); os.chdir("../factory_2026-12-27"); sys.path.insert(0,os.getcwd()); from factory import *; os.chdir(h0)
CT=[c for c in COLS if c not in("size","age","toll24","toll8")]; COST=.0025
PLAYS={"WAIT +2.5%":(.025,.14,48),"WAIT +5%":(.05,.14,48),"WAIT +10%":(.10,.14,48),"TICKET +10%":(.10,.045,48),"TICKET open":(9.,.045,48)}
def make(pk,X,A,lim=None):
    D=pd.read_pickle(pk); D=D if lim is None else D[D.t>=lim]; D=D.reset_index(drop=True); I,K=D.i.values.astype(np.int64),D.j.values.astype(np.int64); D=D[["i","j","t"]+CT].copy(); D["move"]=X["c"][I,K]/X["c"][I-24,K]-1; D["rel24"]=D.move-D.mid24; cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); D["surge"]=(cv[I,K]-cv[I-24,K])/np.maximum((cv[I-24,K]-cv[I-96,K])/3,1); del cv
    for n,(tp,st,hz) in PLAYS.items():
        for s,z in((1,"L"),(-1,"S")):
            r=path(I,K,s*np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,tp,st,hz); g=r[:,0]-COST; dead=r[:,0]<=-st*.97
            if n[0]=="T": g=np.where(dead,-.05-.0006,np.maximum(g,-.0506))
            D[f"r|{n}|{z}"]=g.astype("float32"); D[f"b|{n}|{z}"]=np.nan_to_num(r[:,1]).astype("int32"); D[f"x|{n}|{z}"]=dead
    return D.replace([np.inf,-np.inf],np.nan)
def learn(D,n,a,b,seeds):
    out=np.full((len(D),2),np.nan); q0=pd.date_range(a,b,freq="QS"); day=D.t.values//86400
    for s,e in zip(q0[:-1],q0[1:]):
        s_,e_=int(s.timestamp()),int(e.timestamp()); te=((D.t>=s_)&(D.t<e_)).values
        if not te.any(): continue
        for k,z in enumerate("LS"):
            y=D[f"r|{n}|{z}"].values; tr=(D.t<s_-5*86400).values&np.isfinite(y); w=pd.Series(day[tr]).map(pd.Series(day[tr]).value_counts()).values**-.5; ds=lgb.Dataset(D.loc[tr,CT].values,np.clip(y[tr],-.15,.25),weight=w,free_raw_data=False)
            out[te,k]=np.mean([lgb.train(dict(objective="huber",alpha=.10,learning_rate=.03,num_leaves=12,min_data_in_leaf=400,feature_fraction=.5,bagging_fraction=.6,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=q),ds,250).predict(D.loc[te,CT].values) for q in range(seeds)],0)
    return out
def play(D,W,n,a,b,pack=1,rnd=None,top=.75):
    """the trades: (hour, exit, [results], [forced closings], [sides])"""
    q=((D.t>=ts(a))&(D.t<ts(b)-3*86400)).values&np.isfinite(W).all(1); I=D.i.values; idx=pd.Series(np.flatnonzero(q)).groupby(I[q]).indices; base=np.flatnonzero(q); hist=[]; free=-1; T=[]; R={z:D[f"r|{n}|{z}"].values for z in"LS"}; B={z:D[f"b|{n}|{z}"].values for z in"LS"}; Xd={z:D[f"x|{n}|{z}"].values for z in"LS"}
    for h in sorted(idx):
        ix=base[idx[h]]; w=W[ix]; best=np.nanmax(w); old=[v for u,v in hist if u>=h-90*24]; hist.append((h,best))
        if len(old)<60 or best<np.quantile(old,top) or h<free: continue
        o=np.argsort(-w.max(1))[:pack]; rs=[];bs=[];xs=[];ss=[]
        for k in o:
            z="LS"[int(np.argmax(w[k]))]; m=ix[k] if rnd is None else ix[rnd.integers(len(ix))]
            if np.isfinite(R[z][m]): rs.append(float(R[z][m])); bs.append(int(B[z][m])); xs.append(bool(Xd[z][m])); ss.append(z)
        if rs: free=max(bs)+1; T.append((h,free,rs,xs,ss))
    return T
def tell2(nm,T,n,show=True):
    r=np.array([np.mean(t[2]) for t in T]); wk=pd.Series(r).groupby([(t[0]*H+T0)//604800 for t in T]).sum(); t_=wk.mean()/wk.std()*len(wk)**.5; eq=1.; pk=1.; dd=0; gone=0; M={}
    for t,x in zip(T,r):
        f=6*x; died=(n[0]=="W" and len(t[2])==1 and t[3][0]) or f<=-.9
        if died: gone+=1; dd=1.; m=pd.Timestamp(t[0]*H+T0,unit="s").to_period("M"); M[m]=0.; eq=1.; pk=1.; continue
        eq*=1+f; pk=max(pk,eq); dd=max(dd,1-eq/pk); m=pd.Timestamp(t[0]*H+T0,unit="s").to_period("M"); M[m]=M.get(m,1.)*(1+f)
    mm=np.array(list(M.values())); wks=(T[-1][0]-T[0][0])/168
    if show: print(f"{nm:34s} {len(T):4d} trades {len(T)/wks:.1f}/week | won {100*np.mean(r>0):.0f}% | {100*r.mean():+.2f}% a trade = {2000*r.mean():+.0f}% on margin | week t {t_:.1f} | long {sum(s=='L' for t in T for s in t[4])/sum(len(t[4]) for t in T):.0%} | closed by force {np.mean([x for t in T for x in t[3]]):.0%} | months: middle {np.median(mm):.2f}x best {mm.max():.1f}x, up {np.mean(mm>1):.0%} | account gone {gone}x, deepest fall {100*dd:.0f}% | growth a month {np.exp(np.mean(np.log(np.maximum(mm,.05)))):.2f}x",flush=True)
    return r.mean(),t_
