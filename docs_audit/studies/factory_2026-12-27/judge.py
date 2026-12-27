from factory import *; import gc; a,b="2025-01-01","2026-12-01"; X=load(); A=fund_panel(X); G=shields(X,A); J=deep(); P=panel(X,("2025-01-01",)); lo,hi=(ts(a)-T0)//H+24,(ts(b)-T0)//H-100
v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values.astype("float32"); live=(v24>=2e7)&(np.cumsum(np.isfinite(X["c"]),0)>72); del v24; hrs=np.arange(lo,hi); hrs=hrs[((hrs+1)*H+T0)%(12*H)==0]; E=[(int(u),int(w),1,0.) for u in hrs for w in np.flatnonzero(live[u])]; del live; gc.collect()
N_=table(X,A,G,P,E,J); del P,E,X; gc.collect(); old=pd.read_pickle("/home/claude/op/fac_DRAFT24.pkl"); D=pd.concat([old,N_],ignore_index=True).sort_values("i",kind="stable").reset_index(drop=True); del old,N_; gc.collect(); print("drafts",len(D),"judge years",int((D.t>=ts(a)).sum()),flush=True)
W=walk2(D,"ten",a,b,seeds=1); np.save("/home/claude/op/fac_DRAFT26.npy",W); D.to_pickle("/home/claude/op/fac_DRAFT26.pkl")
R=pick(D,W,"ten",.01,a,b,8); print("\nJUDGE 2025 - Nov 2026"); t=tell("THE DRAFT, 1% bar",R,a,b); tell("  0.5% bar",pick(D,W,"ten",.005,a,b,8),a,b); tell("  1.5% bar",pick(D,W,"ten",.015,a,b,8),a,b); w=week(R); rng=np.random.default_rng(0); print("p (sign flips by week)",np.mean([(w.values*rng.choice([-1,1],len(w))).sum()>=w.sum() for _ in range(20000)]))
S=np.load("/home/claude/op/d26_ten.npy"); RS=pick(J,S,"ten",.01,a,b,8); tell("the Sheriff, same years",RS,a,b); v=week(RS); u=np.union1d(w.index,v.index); same={(x[1],x[0]//24) for x in RS}; print("weeks: correlation",round(np.corrcoef(w.reindex(u).fillna(0),v.reindex(u).fillna(0))[0,1],2),"| same coin on the same day",round(100*np.mean([(x[1],x[0]//24) in same for x in R])),"%")
g=pd.Series(np.arange(len(D))).groupby(D.i.values).indices
for s in range(3):
    rng=np.random.default_rng(s); o=np.arange(len(D)); 
    for ix in g.values(): o[ix]=rng.permutation(ix)
    tell(f"placebo {s}: choice of the coin shuffled",pick(D,W[o],"ten",.01,a,b,8),a,b)
for nm,Q in(("draft alone",R),("Sheriff alone",RS)):
    for L in(5,10): e,dd,_=account(Q,"ten",8,L/2); print(f"{nm} {L}x, eight places: ${e:,.0f} from $500, a month {100*((e/500)**(1/23)-1):+.1f}%, deepest fall {100*dd:.0f}%")
C=sorted(R+RS,key=lambda x:x[0])
for L in(5,10): e,dd,_=account(C,"ten",8,L/2); print(f"BOTH in one account, each its own eight places, {L}x: ${e:,.0f}, a month {100*((e/500)**(1/23)-1):+.1f}%, deepest fall {100*dd:.0f}%")
