import os,sys; sys.path.insert(0,os.getcwd()); sys.path.insert(0,"../shield2_2026-12-31"); from factory import *; from sectors import SEC
T=pd.read_parquet("/home/claude/liq/rep2.parquet"); a=T[(T.lane=="draft")&(T.vol>=25e6)&(T.spr<=.0015)].assign(g=lambda d:d.g0,h=lambda d:d.h0); b=T[T.lane=="surest"].assign(g=lambda d:d.g60,h=lambda d:d.h60); D=pd.concat([a,b]); D=D[D.g.notna()][["lane","c","s","i","j","g","h","cs200","t0"]].assign(cost=lambda d:.0012+d.cs200)
X=load(); A=fund_panel(X); G=shields(X,A)["ten"]; n=[str(x) for x in X["names"]]; C=pd.DataFrame(X["c"]).ffill(limit=48).values; v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values; R=np.diff(np.log(C),axis=0,prepend=np.nan); R[~np.isfinite(R)|(np.abs(R)>.5)]=np.nan; g=np.r_[0,np.diff(G)]; g[~np.isfinite(g)]=0
Z=pickle.load(open("/home/claude/op/two_lanes24.pkl","rb")); old=[]
for l,z in(("draft",Z[0]),("surest",Z[2])):
    for q in z:
        i,j,s,bb,r=int(q[0]),int(q[1]),int(q[2]),int(q[3]),float(q[4])
        if v24[i,j]>=25e6: old.append((l,n[j],s,i,j,r+.0035+s*(np.exp(G[bb]-G[i])-1),bb-i-1,(i+1)*H+T0,.0021))
D=pd.concat([D,pd.DataFrame(old,columns=["lane","c","s","i","j","g","h","t0","cost"])]).sort_values(["t0","lane"]).reset_index(drop=True); D["y"]=np.where(pd.to_datetime(D.t0,unit="s").dt.year<2025,"2023-24",pd.to_datetime(D.t0,unit="s").dt.year.astype(str)); D["sec"]=[SEC.get(c,"?") for c in D.c]; print("trades",D.groupby(["y","lane"]).size().to_dict(),"| sector known",round((D.sec!="?").mean(),2),D.sec.value_counts().to_dict(),"| shorts",round((D.s<0).mean(),2))
sec=np.array([SEC.get(x,"?") for x in n]); members={k:np.flatnonzero(sec==k) for k in set(sec)-{"?"}}; O=[]; B_=[]; memo={}
for r in D.itertuples():
    i,j=int(r.i),int(r.j); e=min(i+1+int(r.h),len(C)-1); B_.append(e); ten=np.exp(G[e]-G[i])-1; lo=max(0,i-719); x=R[lo:i+1,j]; y=g[lo:i+1]; k=np.isfinite(x); ok=k.sum()>100; h=float((x[k]*y[k]).sum()/max((y[k]**2).sum(),1e-12)) if ok else 1.; sw=float(np.sqrt((x[k]**2).sum()/max((y[k]**2).sum(),1e-12))) if ok else 1.
    if i not in memo: memo={i:np.argsort(-v24[i])[:101]}
    top=memo[i]
    def basket(o): z=C[e,o]/C[i,o]-1; z=z[np.isfinite(z)]; return np.clip(z,-.6,2).mean() if len(z)>=4 else None
    q=members.get(r.sec,np.array([],int)); q=q[(q!=j)&(v24[i,q]>=5e6)&np.isfinite(C[i,q])]; q=q[np.argsort(-v24[i,q])][:10]; se=basket(q) if len(q)>=4 else None
    cand=top[top!=j][:100]; M=R[lo:i+1][:,cand]; ne=None
    if ok:
        xx=np.where(k,x,0.); MM=np.nan_to_num(M); co=(MM*xx[:,None]).sum(0)/np.sqrt((MM**2).sum(0)*(xx**2).sum()+1e-18); co[np.isfinite(M).sum(0)<500]=-1; o=cand[np.argsort(-co)[:10]]; ne=basket(o)
    m=np.clip(h,.3,2); hs=np.clip(h,0,3); vv=np.clip(sw,.3,3); tr=G[i]-G[max(0,i-168)]; against=(tr>0)==(r.s<0); w=1. if against else .5; f=r.g-r.cost; S=r.s; F=.0014; FS=.0019
    now=f-S*ten-F; O.append((f,now,f-m*(S*ten+F),f-hs*(S*ten+F),f-vv*(S*ten+F),now if se is None else f-S*se-FS,now if se is None else f-S*(se+ten)/2-(F+FS)/2,now if ne is None else f-S*ne-FS,f-w*m*(S*ten+F),f-(1. if against else 0.)*m*(S*ten+F),h,tr,se is not None))
K=["NONE","NOW","MATCH","HSTAR","SWING","SECTOR","BLEND","NEAR","REGIME","REGIME0"]; D[K+["beta","tr7","has"]]=np.array(O,dtype=float); D["e"]=B_
# anti-cluster: first come (surest unknown here: order of the lanes' own list), same rules at every hour
keep=[]; opn=[]
for r in D.itertuples():
    opn=[q for q in opn if q[0]>r.i]; bad=False
    for e,s,sc,j in opn:
        if s!=r.s: continue
        if r.sec!="?" and sc==r.sec: bad=True; break
        x,y=R[max(0,r.i-719):r.i+1,r.j],R[max(0,r.i-719):r.i+1,j]; k=np.isfinite(x)&np.isfinite(y)
        if k.sum()>300 and np.corrcoef(x[k],y[k])[0,1]>.6: bad=True; break
    keep.append(not bad)
    if not bad: opn.append((r.e,r.s,r.sec,r.j))
D["ANTI"]=np.where(keep,D.MATCH,0.); D["kept"]=keep; D.to_parquet("/home/claude/liq/sh2.parquet"); V=K+["ANTI"]
def fall(x): c=np.r_[0,np.cumsum(x)]; return (np.maximum.accumulate(c)-c).max()
P={}
for y in("2023-24","2025","2026"):
    q=D[D.y==y]; o=q.groupby("e")[V].sum(); print(f"\n{y}: {len(q)} trades")
    for v in V: N=q.kept.sum() if v=="ANTI" else len(q); P[y,v]=(o[v].sum(),fall(o[v].values)); print(f"  {v:8s} profit {100*o[v].sum():6.0f} ({100*q[v].sum()/N:+.2f}% a trade, {N}) | deepest fall {100*P[y,v][1]:4.0f} | profit / fall {o[v].sum()/P[y,v][1]:5.1f}")
D["wk"]=D.t0//604800; W=[z[V].values for _,z in D.sort_values("e").groupby("wk")]; rng=np.random.default_rng(0); nW=len(W); L=np.array([len(z) for z in W]); d_=np.zeros((2000,len(V))); p_=np.zeros((2000,len(V))); N=len(D)
for t in range(2000):
    Q=np.concatenate([W[k] for k in rng.integers(0,nW,nW)]); c=np.vstack([np.zeros(len(V)),np.cumsum(Q,0)]); d_[t]=(np.maximum.accumulate(c)-c).max(0); p_[t]=c[-1]/len(Q)
i0=V.index("NOW"); T_=V[2:]; pv=np.array([(d_[:,V.index(v)]>=d_[:,i0]).mean() for v in T_]); o=np.argsort(pv); ho=np.empty(len(pv)); m=0.
for a_,k in enumerate(o): m=max(m,min(1.,pv[k]*(len(pv)-a_))); ho[k]=m
print("\nVERDICT against NOW")
for v,p,hh in zip(T_,pv,ho):
    k=V.index(v); each=[P[y,v][0]>=P[y,"NOW"][0]-1e-9 and P[y,v][1]<=P[y,"NOW"][1]+1e-9 for y in("2023-24","2025","2026")]; ni=(p_[:,k]-p_[:,i0]>=-.0005).mean(); print(f"  {v:8s} better on both in {sum(each)} of 3 periods {each} | fall smaller in {100*(1-p):.0f}% of reshuffles (corrected p {hh:.3f}), middle change {100*(np.median(d_[:,k]/d_[:,i0])-1):+.0f}% | profit a trade {100*np.median(p_[:,k]-p_[:,i0]):+.3f}%, not lower in {100*ni:.0f}% -> {'WINNER' if all(each) and hh<=.05 and ni>=.95 else 'no'}")
print("\nMIRROR (net a trade: no shield / full shield)"); D["mk"]=[np.exp(G[min((int(i)//168+1)*168,len(G)-1)]-G[int(i)//168*168])-1 for i in D.i]
for nm,col,th in(("the week itself (hindsight)","mk",.05),("the last 7 days (known)","tr7",.05)):
    for t,q in(("up over 5%",D[D[col]>th]),("between",D[D[col].abs()<=th]),("down over 5%",D[D[col]<-th])): print(f"  {nm:28s} {t:13s} "+" | ".join(f"{sd} {len(z)}: {100*z.NONE.mean():+.2f} / {100*z.NOW.mean():+.2f}" for sd,z in(("shorts",q[q.s<0]),("longs",q[q.s>0]))))
b=D.beta; print("strength below 0.3:",round((b<.3).mean(),3),"of trades; quartiles",b.quantile([.25,.5,.75]).round(2).tolist())
