from question import *
B=pickle.load(open(D+"brain.pkl","rb"))["fams"]; P,J,r=load(); r=r[np.abs(P.r24.values[r])>=.10]; t=J.t[r]; coin=J.coin[r]; a=np.flatnonzero(t<T0-3*86400); b=np.flatnonzero((t>=T0)&(t<T1-3*86400)); x=t>=T1; X={f:RF._X(P,r,c) for f,c in B.items()}; print("moments: teach",len(a),"count",len(b),"exam",x.sum())
Q=pd.read_parquet("/home/claude/op/question.parquet").set_index(["t","coin"])
for sd in(1,-1):
    n="long" if sd>0 else "short"; y,ret=RF.barrier(J,r,sd,.10,np.full(len(r),.05),48); aa=a[np.isfinite(ret[a])]; bb=b[np.isfinite(ret[b])]
    V=np.column_stack([lg(HGB(max_iter=150,learning_rate=.05,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=1.,early_stopping=False,random_state=0).fit(z[aa],y[aa]).predict_proba(z)[:,1]) for z in X.values()]); c=LogisticRegression(C=.5,max_iter=500).fit(V[bb],y[bb]); new=c.predict_proba(V)[:,1]; old=Q[f"OLD{sd}p"].reindex(pd.MultiIndex.from_arrays([t,coin])).values.astype(float)
    print(n,"weights",dict(zip(X,[round(float(w),2) for w in c.coef_[0]])))
    for nm,p in(("jump voters",new),("today's voters",np.nan_to_num(old,nan=0)),("no voters, every jump",np.ones(len(r)))):
        v=(t>=T0)&(t<T1-3*86400); lo,hi=np.quantile(p[v],.02),p[v].max()
        if nm[:2]=="no": bar=.5
        else:
            for _ in range(25): m=(lo+hi)/2; lo,hi=(m,hi) if len(pick(t[v],coin[v],p[v],ret[v],m,48,4))>363 else (lo,m)
            bar=(lo+hi)/2
        for lab,s in(("2024",v),("exam",x)): k=pick(t[s],coin[s],p[s],ret[s],bar,48,4); show(f"{n} {nm} {lab}",t[s][k],ret[s][k])
