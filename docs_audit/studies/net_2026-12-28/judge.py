from haul import *; a,b,e_="2025-01-01","2026-12-01","2027-01-01"; X=load(); X={k:X[k] for k in("c","o","h","l","v","names")}; gc.collect(); A=fund_panel(X); G=shields(X,A); D=pd.concat([pd.read_pickle("/home/claude/op/haul24.pkl"),make("/home/claude/op/fac_DRAFT26.pkl",X,A,G,ts(a))],ignore_index=True).sort_values("i",kind="stable").reset_index(drop=True); D.to_pickle("/home/claude/op/haul26.pkl"); print("moments",len(D),"judge years",int((D.t>=ts(a)).sum()),flush=True)
del X["v"]; gc.collect(); W=walk(D,a,e_,5); np.save("/home/claude/op/haul26.npy",W); P_=lambda bar,W=W:pick(D,W,"ten",bar,a,b,8); R=P_(.015); tell("THE LONG HAUL, 1.5% bar",R,a,b)
for bar in(.01,.02,.03): tell(f"  bar {100*bar:g}%",P_(bar),a,b)
r=np.array([x[4] for x in R]); t=np.array([x[0] for x in R])*H+T0; j=np.array([x[1] for x in R]); print("  October and November:",(t>=ts("2026-10-01")).sum(),"trades",round(100*r[t>=ts("2026-10-01")].mean(),2)); print("  costs 0.6%:",round(100*r.mean()-.25,2),"| 1%:",round(100*r.mean()-.65,2)); top=pd.Series(r).groupby(j).sum().nlargest(5); q=~np.isin(j,top.index); print("  without the best five coins",[str(X["names"][k]) for k in top.index],round(100*r[q].mean(),2),"| quarters",[round(100*v,2) for v in pd.Series(r).groupby(pd.to_datetime(t,unit='s').to_period('Q')).mean()])
w=week(R); rng=np.random.default_rng(0); print("  p (sign flips by week)",np.mean([(w.values*rng.choice([-1,1],len(w))).sum()>=w.sum() for _ in range(20000)])); g=pd.Series(np.arange(len(D))).groupby(D.i.values).indices
for s in range(4):
    rng=np.random.default_rng(s); o=np.arange(len(D))
    for ix in g.values(): o[ix]=rng.permutation(ix)
    tell(f"  coins shuffled {s}",P_(.015,W[o]),a,b)
for late in(1,6):
    E=[]
    for x in R:
        k=int(np.nanargmax(W[(D.i.values==x[0])&(D.j.values==x[1])][0])); sd,e=ACTS[k]; I=np.array([x[0]+late],np.int64); z=path(I,np.array([x[1]],np.int64),np.array([float(sd)]),X["o"],X["h"],X["l"],X["c"],A,LX[e][0],LX[e][1],LX[e][2]-late)[0]
        if np.isfinite(z[0]): E.append(z[0]-.0035-sd*(np.exp(G["ten"][int(z[1])]-G["ten"][I[0]])-1))
    print(f"  {late} hours late: {100*np.mean(E):+.2f}% ({len(E)})")
RD,_,RS=pickle.load(open("/home/claude/op/three_lanes.pkl","rb")); versus(R,RS,"Sheriff"); versus(R,RD,"Draft")
for nm,Q,pl in(("Long Haul alone",R,8),("Sheriff + Draft",sorted(RS+RD,key=lambda x:x[0]),12),("all three",sorted(RS+RD+R,key=lambda x:x[0]),20)):
    for L in(10,20): e,dd,_=account(Q,"ten",pl,L/2); print(f"  {nm}, 30% margin in all, {L}x: a month {100*((max(e,1)/500)**(1/23)-1):+.1f}%, deepest fall {100*dd:.0f}%",flush=True)
pickle.dump(R,open("/home/claude/op/haul_trades.pkl","wb")); print("FINISHED")
