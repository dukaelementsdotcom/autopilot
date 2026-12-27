from factory import *; X=load(); A=fund_panel(X); G=shields(X,A); J=deep(); P=panel(X,("2022-07-01",)); a,b="2023-01-01","2025-01-01"; E=moments(X,P); OUT={}
for nm,e in E.items():
    e=[x for x in e if x[0]*H+T0<ts(b)-4*86400]; D=table(X,A,G,P,e,J); D=D.sort_values("i").reset_index(drop=True); q=(D.t>=ts(a)).values; print(f"\n{nm}: moments {len(D)}, in 2023-24 {q.sum()}, on {7*len(np.unique(D.t[q]//86400))/730:.1f} days a week; without any learner: "+" ".join(f"{'long' if s>0 else 'short'} {int(100*EXS[x][0])}/{int(100*EXS[x][1])} {100*np.nanmean(target(D,k,'ten')[q]):+.2f}" for k,(s,x) in enumerate(ACTS)))
    W=walk2(D,"ten",a,b); 
    for bar in(.005,.01,.015): t=tell(f"  learner bar {100*bar:g}%",pick(D,W,"ten",bar,a,b,8),a,b); OUT[nm]=(t if bar==.01 else OUT.get(nm))
    R=pick(D,W,"ten",.01,a,b,8); S=np.load("/home/claude/op/d24_ten.npy"); JJ=J[J.t<ts(b)].reset_index(drop=True); RS=pick(JJ,S[:len(JJ)],"ten",.01,a,b,8)
    if len(R)>30: w,v=week(R),week(RS); u=np.union1d(w.index,v.index); print("  weeks against the Sheriff's: correlation",round(np.corrcoef(w.reindex(u).fillna(0),v.reindex(u).fillna(0))[0,1],2))
print(OUT)
