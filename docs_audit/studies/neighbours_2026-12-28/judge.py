from near import *; a,b,e_="2025-01-01","2026-12-01","2027-01-01"; X=load(); A=fund_panel(X); G=shields(X,A); J=deep(); P=panel(X,("2025-01-01",)); lo,hi=(ts(a)-T0)//H+24,(ts(b)-T0)//H-100
v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values.astype("float32"); live=(v24>=2e7)&(np.cumsum(np.isfinite(X["c"]),0)>72); del v24; hrs=np.arange(lo,hi); hrs=hrs[((hrs+1)*H+T0)%(12*H)==6*H]; E=[(int(u),int(w),1,0.) for u in hrs for w in np.flatnonzero(live[u])]; del live; gc.collect()
N_=around(table(X,A,G,P,E,J),X,P,0,{}); del X,P,A,G,E; gc.collect(); D=pd.concat([pd.read_pickle("/home/claude/op/nb_ECHO24.pkl"),N_],ignore_index=True); D=D.drop(columns=[c for c in NEW if c in D]).sort_values("i",kind="stable").reset_index(drop=True); del N_; gc.collect(); D.to_pickle("/home/claude/op/nb_SHIFT26.pkl"); print("readings",len(D),"judge years",int((D.t>=ts(a)).sum()),flush=True)
W=walk2(D,"ten",a,e_,seeds=5,cols=CT); np.save("/home/claude/op/nb_SHIFT26.npy",W)
R=pick(D,W,"ten",.005,a,b,8); tell("SECOND SHIFT, 0.5% bar",R,a,b); tell("  1% bar",pick(D,W,"ten",.01,a,b,8),a,b); q=[x[4] for x in R if x[0]*H+T0>=ts("2026-10-01")]; print("  October and November alone:",len(q),"trades",round(100*np.mean(q),2)); print("  with 0.6% costs",round(100*np.mean([x[4] for x in R])-.25,2)); w=week(R)
g=pd.Series(np.arange(len(D))).groupby(D.i.values).indices
for s in range(3):
    rng=np.random.default_rng(s); o=np.arange(len(D))
    for ix in g.values(): o[ix]=rng.permutation(ix)
    tell(f"  coins shuffled {s}",pick(D,W[o],"ten",.005,a,b,8),a,b)
Dd=pd.read_pickle("/home/claude/op/fac_DRAFT26.pkl"); RD=pick(Dd,np.load("/home/claude/op/fac_DRAFTlive.npy"),"ten",.005,a,b,8); del Dd; tell("the Draft as it runs",RD,a,b); JS=np.load("/home/claude/op/d26_ten.npy"); RS=pick(J,JS,"ten",.01,a,b,4); tell("the Sheriff, four places",RS,a,b)
for n2,Z in(("Draft",RD),("Sheriff",RS)): v=week(Z); u=np.union1d(w.index,v.index); same={(z[1],z[0]//24) for z in Z}; print(f"  weeks with the {n2}: {np.corrcoef(w.reindex(u).fillna(0),v.reindex(u).fillna(0))[0,1]:.2f}, same coin same day {100*np.mean([(z[1],z[0]//24) in same for z in R]):.0f}%")
C=sorted(RD+R,key=lambda x:x[0]); Z=sorted(C+RS,key=lambda x:x[0])
def acc(nm,Q,pl,tot,L): e,dd,_=account(Q,"ten",pl,L/2,tot); print(f"{nm:46s} {int(100*tot)}% margin in all, {L}x: a month {100*((max(e,1)/500)**(1/23)-1):+.1f}%, deepest fall {100*dd:.0f}%")
for L in(5,10,20): acc("Draft alone",RD,8,.30,L); acc("second shift alone",R,8,.30,L); acc("Draft + second shift, 16 places",C,16,.30,L); acc("Draft + second shift + Sheriff, 20 places",Z,20,.30,L)
for L in(10,20): acc("all three",Z,20,.60,L)
pickle.dump((RD,R,RS),open("/home/claude/op/three_lanes.pkl","wb")); print("FINISHED")
