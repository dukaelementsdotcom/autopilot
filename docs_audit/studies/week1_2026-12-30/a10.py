from sim import *; t0,P=panel(); cs=list(P); C3=pd.DataFrame(np.stack([P[c][:,3] for c in cs],1)).ffill(limit=30).values; mkt=lambda i,j:np.nanmedian(C3[j]/C3[i]-1)
X=T[T["var"]=="BASE"].copy(); X["sd"]=np.where(X.side=="LONG",1,-1); X["mk"]=[100*s*mkt((t-t0)//60,min((e-t0)//60,len(C3)-1)) for t,e,s in zip(X.t,X.exitT,X.sd)]; X["past24"]=[100*s*mkt((t-t0)//60-1440,(t-t0)//60) for t,s in zip(X.t,X.sd)]
print("WHY THE MONEY WENT (base arms). per trade in % of the position; x6 = effect on the account at 30% x 20")
for tr in("FUEL_LONG","FUEL_SHORT","SPRING_LONG","SPRING_SHORT","SQZ_LONG","COOL_LONG","SNAP_SHORT","ISING_SHORT","BOUNCE_LONG"):
    for s in("MICRO","MID","RUNNER"):
        g=X[(X.trig==tr)&(X["shape"]==s)]; n=len(g); cost=(g.g-g.pct).mean()+0; tot=600*np.log1p(np.maximum(6*g.r,-.99)).sum()/600
        inv=-(g.gross-g.half-.0002)-.0005-.0005-g.half-.0002
        print(f"{tr:12s} {s:6s} n {n:3d} | market's own move in its direction {g.mk.mean():+.2f} | coin beyond market {(g.g-g.mk).mean():+.2f} | costs -{cost:.2f} | net {g.pct.mean():+.2f} | costs alone x{np.exp(-6*n*cost/100):.2f} of the account | market's day before {g.past24.mean():+.2f} | stopped {100*(g.how=='stop').mean():.0f}% | about upside down {100*inv.mean():+.2f}")
print("\nWICKED OUT? after a stop, did the price come back to the entry / to the target within the trade's own time?")
for tr in("FUEL_LONG","FUEL_SHORT","SPRING_LONG","SPRING_SHORT","SQZ_LONG","COOL_LONG"):
    for s in("MICRO","MID"):
        g=X[(X.trig==tr)&(X["shape"]==s)&(X.how=="stop")]; b=[];h=[]
        for r in g.itertuples():
            a=P.get(r.coin); 
            if a is None: continue
            i=(r.exitT-t0)//60; e=min((r.t+SH[s]["hold"]*60-t0)//60,len(a)); q=a[i:e]
            if len(q)==0: continue
            hi=np.nanmax(q[:,1]) if r.sd>0 else np.nanmin(q[:,2]); g_=r.sd*(hi/r.entry-1); b.append(g_>=0); h.append(g_>=SH[s]["tp"])
        print(f"  {tr} {s}: {len(b)} stops, back at the entry {np.mean(b):.0%}, reached the target afterwards {np.mean(h):.0%}")
E1=X.drop_duplicates(["trig","coin","t"]); print("\nSAME-TIME CROWDING: share of entries opened in the same 5 minutes as 3 or more others of its trigger family; per trade result by market state"); 
for f in("Fuel","Spring","Hawkes","Cool","Impulse"):
    g=X[(X.fam==f)&(X["shape"]!="MICRO")]; print(" ",f,{k:(len(v),round(v.pct.mean(),2)) for k,v in g.groupby("regime")},"| long",round(g[g.sd>0].pct.mean(),2),"short",round(g[g.sd<0].pct.mean(),2))
print("\nCOPIES: accounts that hold the same trades"); A={a:frozenset(zip(g.coin,g.t)) for a,g in T.groupby("arm")}; 
for s in("RUNNER",): print(" snap short:",{a:len(A[a]) for a in A if a.startswith("SNAP") and a.endswith(s)}, "X6=X15=BASE same:",A["SNAP_SHORT|X6|RUNNER"]==A["SNAP_SHORT|BASE|RUNNER"]==A["SNAP_SHORT|X15|RUNNER"])
g=T[T.arm=="SNAP_SHORT|W15|RUNNER"]; print(g[["coin","hr","pct","mfe","how","mins"]].to_string(index=False)); g=T[T.arm=="SQZ_LONG|W15|RUNNER"]; print("sqz W15 runner per trade",g.pct.round(2).tolist(),"t",round(g.pct.mean()/g.pct.std()*len(g)**.5,2)); g=T[T.arm=="COOL_LONG|BASE|RUNNER"]; print("cool long runner",g.pct.round(2).tolist(),"t",round(g.pct.mean()/g.pct.std()*len(g)**.5,2))
