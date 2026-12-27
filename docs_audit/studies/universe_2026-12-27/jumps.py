import sys,os; sys.path[:0]=["../onepercent_2026-12-25","../outside_2026-12-25"]; HERE=os.getcwd(); os.chdir("../onepercent_2026-12-25"); from shield import *; os.chdir(HERE); sys.path.insert(0,"/home/claude/autopilot"); import rm.inventions as IV
names=np.array([str(x) for x in load()["names"]]); LAB=set(pd.read_csv("/tmp/aud/lab49.csv").iloc[:,0]); lab=np.array([n in LAB for n in names]); print("coins in the table",len(names),"lab",lab.sum())
D=deep(); L=np.load("/home/claude/op/d24_ten.npy"); L=np.vstack([L,np.full((len(D)-len(L),6),np.nan)]); L2=np.load("/home/claude/op/d26_ten.npy"); isl=lab[D.j.values]; vol=D.vol24.values
def say(n,R,a,b):
    if len(R)<15: print(f"  {n:44s} trades {len(R)}"); return
    r=np.array([x[4] for x in R]); t=np.array([x[0] for x in R])*H+T0; w=pd.Series(r).groupby(t//604800).sum(); nd=(ts(b)-ts(a))/86400; print(f"  {n:44s} trades {len(r):5d} on {7*len(np.unique(t//86400))/nd:.1f} days/week, {len(r)/nd*7:.1f} a week | won {100*(r>0).mean():.0f}% each {100*r.mean():+.2f}% week t {w.mean()/w.std(ddof=1)*len(w)**.5:+.1f} | sum per month {100*r.sum()/nd*30:+.0f}%")
for nm,l,a,b in(("2023-24",L,"2023-01-01","2025-01-01"),("2025 - Nov 2026",L2,"2025-01-01","2026-12-01")):
    q=((D.t>=ts(a))&(D.t<ts(b))).values; print(f"\n{nm}: jumps {q.sum()}, on lab coins {(q&isl).sum()} ({100*(q&isl).sum()/q.sum():.0f}%), coins that jumped {len(np.unique(D.j[q]))}")
    allp=pick(D,l,"ten",.01,a,b,99); say("all picks, lab coins",[x for x in allp if lab[x[1]]],a,b); say("all picks, other coins",[x for x in allp if not lab[x[1]]],a,b)
    P1=l.copy(); P1[~isl]=np.nan; P1[~np.isfinite(P1).any(1)]=-9; P2=l.copy(); P2[isl]=-9
    say("ONE ACCOUNT, lab coins only",pick(D,P1,"ten",.01,a,b,8),a,b); say("ONE ACCOUNT, every coin",pick(D,l,"ten",.01,a,b,8),a,b); say("ONE ACCOUNT, all but the lab coins",pick(D,P2,"ten",.01,a,b,8),a,b)
    key={(int(i),int(j)):n for n,(i,j) in enumerate(zip(D.i,D.j))}; V=np.array([vol[key[(int(x[0]),int(x[1]))]] for x in allp])
    for lo,hi in((2e7,5e7),(5e7,1.5e8),(1.5e8,5e8),(5e8,1e13)): say(f"24 h volume ${lo/1e6:.0f}m - {hi/1e6:.0f}m",[x for x,v in zip(allp,V) if lo<=v<hi],a,b)
Q=IV.quotes(IV.get("tickers")); info={x["symbol"][:-4]:x.get("isRwa")=="YES" for x in IV.get("contracts")}; S=lambda c:c[4:] if c.startswith("1000") else c; labs={S(c) for c in LAB}; sp={c:((q[1]-q[0])/q[0],q[3]) for c,q in Q.items() if not info.get(c,True)}
for nm,f in(("lab",lambda c:S(c) in labs),("other, $20m+ a day",lambda c:S(c) not in labs and sp[c][1]>=2e7),("other, $5-20m",lambda c:S(c) not in labs and 5e6<=sp[c][1]<2e7)): x=[100*sp[c][0] for c in sp if f(c)]; print("spread now",nm,len(x),"coins, middle",round(np.median(x),3),"%, worst tenth",round(np.quantile(x,.9),3),"%")
