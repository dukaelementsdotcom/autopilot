from factory import *; import gc; WHICH=sys.argv[1]; X=load(); X={k:(v[:(ts('2025-01-06')-T0)//H] if getattr(v,'ndim',1)==2 else v) for k,v in X.items()}; gc.collect(); A=fund_panel(X)[:len(X["c"])]; G=shields(X,A); J=deep(); J=J[J.t<ts("2025-01-02")].reset_index(drop=True); P=panel(X,("2022-07-01",)); a,b="2023-01-01","2025-01-01"; hi=(ts(b)-T0)//H-100; lo=(ts("2022-07-08")-T0)//H; E={}
v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values.astype("float32"); age=np.cumsum(np.isfinite(X["c"]),0); live=(v24>=2e7)&(age>72)
if WHICH=="DAY": E["SECOND DAY"]=sorted({(int(i)+24,int(j)):(int(i)+24,int(j),1 if s>0 else -1,float(s)) for i,j,s in zip(J.i,J.j,J.step) if abs(s)>=.149 and lo<=i<hi and live[int(i)+24,int(j)]}.values())
if WHICH=="SHOCK":
  f=pd.DataFrame(np.nan_to_num(A)).rolling(24,min_periods=1).sum().values; on=(np.abs(f)>=.003)&live; q=pd.DataFrame(on.astype("float32")).rolling(48,min_periods=1).sum().shift(1).values; i,j=np.nonzero(on&~(q>0)); E["TOLL SHOCK"]=[(int(u),int(w),1 if f[u,w]>0 else -1,float(f[u,w])) for u,w in zip(i,j) if lo<=u<hi]
if WHICH=="DRAFT":
  hrs=np.arange(lo,hi); hrs=hrs[((hrs+1)*H+T0)%(12*H)==0]; E["THE DRAFT"]=[(int(u),int(w),1,0.) for u in hrs for w in np.flatnonzero(live[u])]
del live,age,v24; gc.collect()
for nm,e in E.items():
    t0=__import__("time").time(); D=table(X,A,G,P,e,J).sort_values("i",kind="stable").reset_index(drop=True); q=(D.t>=ts(a)).values; print(f"\n{nm}: moments {len(D)}, in 2023-24 {q.sum()}; without any learner: "+" ".join(f"{'long' if s>0 else 'short'} {int(100*EXS[x][0])}/{int(100*EXS[x][1])} {100*np.nanmean(target(D,k,'ten')[q]):+.2f}" for k,(s,x) in enumerate(ACTS)),flush=True)
    W=walk2(D,"ten",a,b,seeds=1 if nm=="THE DRAFT" else 3); D.to_pickle(f"/home/claude/op/fac_{nm.split()[-1]}24.pkl"); np.save(f"/home/claude/op/fac_{nm.split()[-1]}24.npy",W)
    for bar in(.005,.01,.015): tell(f"  learner bar {100*bar:g}%",pick(D,W,"ten",bar,a,b,8),a,b)
    R=pick(D,W,"ten",.01,a,b,8); S=np.load("/home/claude/op/d24_ten.npy"); JJ=J[J.t<ts(b)].reset_index(drop=True); RS=pick(JJ,S[:len(JJ)],"ten",.01,a,b,8)
    if len(R)>30: w,v=week(R),week(RS); u=np.union1d(w.index,v.index); same={(x[1],x[0]//24) for x in RS}; print("  weeks against the Sheriff's: correlation",round(np.corrcoef(w.reindex(u).fillna(0),v.reindex(u).fillna(0))[0,1],2),"| trades in a coin the Sheriff traded that day",round(100*np.mean([(x[1],x[0]//24) in same for x in R])),"% |",round(__import__("time").time()-t0),"s",flush=True)
