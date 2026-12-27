from near import *; WHICH=sys.argv[1]; t0=__import__("time").time(); a,b="2023-01-01","2025-01-01"; X=load(); m=(ts("2025-01-06")-T0)//H; X={k:(v[:m] if getattr(v,"ndim",1)==2 else v) for k,v in X.items()}; gc.collect(); A=fund_panel(X)[:m]; G=shields(X,A); J=deep(); J=J[J.t<ts("2025-01-02")].reset_index(drop=True); P=panel(X,("2022-07-01",)); lo,hi=(ts("2022-07-08")-T0)//H,(ts(b)-T0)//H-100
v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values.astype("float32"); live=(v24>=2e7)&(np.cumsum(np.isfinite(X["c"]),0)>72); del v24; first,W=neighbours(X,lo,hi)
if WHICH=="SHOCKWAVE": E,info=shock(J,first,W,live,lo,hi)
else: hrs=np.arange(lo,hi); hrs=hrs[((hrs+1)*H+T0)%(12*H)==6*H]; E=[(int(u),int(w),1,0.) for u in hrs for w in np.flatnonzero(live[u])]
del live; gc.collect(); D=around(table(X,A,G,P,E,J),X,P,first,W); cols=CT+NEW
if WHICH=="SHOCKWAVE": D=D.merge(info,on=["i","j"],how="left"); cols=cols+SHOCK
D=D.sort_values("i",kind="stable").reset_index(drop=True); del X,P,A,G; gc.collect(); q=(D.t>=ts(a)).values; print(f"\n{WHICH}: moments {len(D)}, in 2023-24 {q.sum()}; without a learner: "+" ".join(f"{'long' if s>0 else 'short'} {int(100*EXS[x][0])}/{int(100*EXS[x][1])} {100*np.nanmean(target(D,k,'ten')[q]):+.2f}" for k,(s,x) in enumerate(ACTS)),"|",round(__import__("time").time()-t0),"s",flush=True)
D.to_pickle(f"/home/claude/op/nb_{WHICH}24.pkl"); Wd=np.load("/home/claude/op/fac_DRAFT24.npy"); Dd=pd.read_pickle("/home/claude/op/fac_DRAFT24.pkl"); RD=pick(Dd,Wd,"ten",.005,a,b,8); del Dd; S=np.load("/home/claude/op/d24_ten.npy"); JJ=J[J.t<ts(b)].reset_index(drop=True); RS=pick(JJ,S[:len(JJ)],"ten",.01,a,b,8)
for nm,cc in(("with neighbours",cols),("without them",CT)):
    w=walk2(D,"ten",a,b,seeds=3,cols=cc); np.save(f"/home/claude/op/nb_{WHICH}24_{'n' if cc is cols else 'o'}.npy",w)
    for bar in(.005,.01): tell(f"  {nm}, bar {100*bar:g}%",pick(D,w,"ten",bar,a,b,8),a,b)
    R=pick(D,w,"ten",.005,a,b,8)
    if len(R)>30:
        x=week(R)
        for n2,Z in(("Sheriff",RS),("Draft",RD)): v=week(Z); u=np.union1d(x.index,v.index); same={(z[1],z[0]//24) for z in Z}; print(f"    weeks with the {n2}: {np.corrcoef(x.reindex(u).fillna(0),v.reindex(u).fillna(0))[0,1]:.2f}, same coin same day {100*np.mean([(z[1],z[0]//24) in same for z in R]):.0f}%",flush=True)
print(round(__import__("time").time()-t0),"s",flush=True)
