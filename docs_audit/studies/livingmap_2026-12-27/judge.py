from lmap import *; import pickle
D,I,Y=data(); rows,nb,ds=build(D); w,(N,K,f,c,z),bar=pickle.load(open("/home/claude/op/lmap_pick.pkl","rb"))[0]; print("frozen",N,K,f,c,z,round(100*bar,3)); P,HL,Dn=walk(I,Y,rows,nb,ds,N,K,f,c,z); A=("2023-01-01","2025-01-01"); B=("2025-01-01","2026-12-01")
L=np.load("/home/claude/op/d24_ten.npy"); L=np.vstack([L,np.full((len(D)-len(L),6),np.nan)]); L2=np.load("/home/claude/op/d26_ten.npy")
tell("map 2023-24",pick(D,P,"ten",bar,*A,8),*A); R=pick(D,P,"ten",bar,*B,8); tell("MAP 2025 - Nov 2026 (judge)",R,*B); RL=pick(D,L2,"ten",.01,*B,8); tell("today's learner, 1% bar",RL,*B)
lo,hi=0,.05
for _ in range(16): q=(lo+hi)/2; lo,hi=(q,hi) if len(pick(D,L2,"ten",q,*B,8))>len(R) else (lo,q)
tell("learner at the map's number of trades",pick(D,L2,"ten",hi,*B,8),*B)
tt=(D.t>=ts(B[0])).values; print("order of all jumps 2025-26 (rank correlation): map",round(np.nanmean([pd.Series(P[tt,k]).corr(pd.Series(Y[tt,k]),method="spearman") for k in range(6)]),3),"learner",round(np.nanmean([pd.Series(L2[tt,k]).corr(pd.Series(Y[tt,k]),method="spearman") for k in range(6)]),3)); yr=pd.to_datetime(D.t.values[rows],unit="s"); print("half-life by half-year",{f"{a}-{b}":int(v) for (a,b),v in pd.Series(HL).groupby([yr.year,(yr.month-1)//6]).median().items()})
MED=pd.DataFrame(P).rolling(2000,min_periods=500).median().shift(1).values
for nm,l,ab in(("2023-24",L,A),("2025-26",L2,B)):
    ok=P>MED; ps=pick(D,l,"ten",.01,*ab,99); key={(int(i),int(j)):n for n,(i,j) in enumerate(zip(D.i,D.j))}; g=[];b=[]
    for x in ps: n=key[(int(x[0]),int(x[1]))]; k=int(np.nanargmax(l[n])); (g if ok[n,k] else b).append(x)
    tell(f"learner's picks the map agrees with {nm}",g,*ab); tell(f"learner's picks the map refuses {nm}",b,*ab)
    W=lambda r:pd.DataFrame({"w":[(x[0]*H+T0)//604800 for x in r],"y":[x[4] for x in r]}); a_,b_=W(g),W(b); wk=np.union1d(a_.w,b_.w); d0=a_.y.mean()-b_.y.mean(); rng=np.random.default_rng(0); sa=a_.groupby("w").y.agg(["sum","size"]).reindex(wk).fillna(0).values; sb=b_.groupby("w").y.agg(["sum","size"]).reindex(wk).fillna(0).values; bs=[]
    for _ in range(5000): q=rng.integers(0,len(wk),len(wk)); u,v=sa[q].sum(0),sb[q].sum(0); bs.append(u[0]/max(u[1],1)-v[0]/max(v[1],1))
    print(f"   difference {100*d0:+.2f}% p {np.mean(np.array(bs)<=0):.3f}")
    L3=np.where(ok,l,np.nan); L3[~np.isfinite(L3).any(1)]=-9; tell(f"TOGETHER, eight places {nm}",pick(D,L3,"ten",.01,*ab,8),*ab); tell(f"learner alone, eight places {nm}",pick(D,l,"ten",.01,*ab,8),*ab)
mo=pd.to_datetime(D.t,unit="s").dt.strftime("%Y%m")+np.sign(D.step).astype(int).astype(str)
for s in range(5):
    rng=np.random.default_rng(s); o=np.arange(len(D))
    for _,ix in pd.Series(np.arange(len(D))).groupby(mo.values): o[ix.values]=rng.permutation(ix.values)
    PP,_,_=walk(I,Y[o],rows,nb,ds,N,K,f,c,z); lo,hi=-.02,.08
    for _ in range(14): q=(lo+hi)/2; lo,hi=(q,hi) if len(pick(D,PP,"ten",q,*B,8))>len(R) else (lo,q)
    tell(f"placebo {s}, 2025-26, same number",pick(D,PP,"ten",hi,*B,8),*B)
