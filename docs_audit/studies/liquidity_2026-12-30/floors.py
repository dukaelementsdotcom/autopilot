"""python ../liquidity_2026-12-30/floors.py   (run inside fivex_2026-12-28)"""
import os,sys; sys.path.insert(0,os.getcwd()); from run5 import *; import json; CL,OP=c,o; L="/home/claude/liq/"; T=pd.read_parquet(L+"rep.parquet"); FEES=.0026
D=json.load(open(L+"draft.json"))["vol"]; N=pd.read_parquet(L+"now.parquet").set_index("c"); q=pd.Series(D,dtype=float).rename("bn").to_frame().join(N,how="inner"); q=q[q.bn>=2e7]; ra=(q.vbg/q.bn); print(f"coins above $20M on Binance now: {len(q)}, Bitget trades {100*ra.median():.0f}% of Binance's volume (middle half {100*ra.quantile(.25):.0f} to {100*ra.quantile(.75):.0f}%); spread over 0.15% on Bitget: {(q.spr>.0015).mean():.0%}"); BG=25e6/ra.median()
for s in("spr","cs200","cs1100","cs3000","cs15000"): T[s]=T[s].fillna(T[s].median())
wt=lambda x,t:(lambda w:w.mean()/w.std(ddof=1)*len(w)**.5)(x.groupby((t//604800)).sum())
def line(n,d,col="n60",c="cs200"):
    if len(d)<30: print(f"  {n:44s} {len(d)} trades"); return
    x=d[col]-FEES-d[c]; y=pd.to_datetime(d.t0,unit="s").dt.year; r=pd.to_datetime(d.t0,unit="s")>=pd.Timestamp("2026-07-01"); w0=(d.t0//604800).nunique(); print(f"  {n:44s} {len(d):5d} trades | study {100*d.r.mean():+.2f}% | REAL {100*x.mean():+.2f}% (week t {wt(x,d.t0):+.1f}) | 2025 {100*x[y==2025].mean():+.2f} 2026 {100*x[y==2026].mean():+.2f} since Jul {100*x[r].mean():+.2f} | won {100*(x>0).mean():.0f}% | slip {100*d[c].mean():.2f}")
F=[("no floor",lambda d:d.vol>0),("Binance volume >= $25M",lambda d:d.vol>=25e6),("spread <= 0.15%",lambda d:d.spr<=.0015),("OWNER'S FLOOR: $25M and 0.15%",lambda d:(d.vol>=25e6)&(d.spr<=.0015)),("  what it throws out",lambda d:~((d.vol>=25e6)&(d.spr<=.0015))),("$50M and 0.15%",lambda d:(d.vol>=50e6)&(d.spr<=.0015)),("$100M and 0.15%",lambda d:(d.vol>=100e6)&(d.spr<=.0015)),(f"$25M ON BITGET (Binance ${BG/1e6:.0f}M) and 0.15%",lambda d:(d.vol>=BG)&(d.spr<=.0015))]
if "five" not in sys.argv:
    for l,nm in(("draft","THE DRAFT"),("surest","SUREST FIRST")):
        for col,w in(("n60","in 1.5 minutes after the hour, as live"),("n0","if it could be in at the full hour")):
            for c,s in(("cs200","$200"),) if l=="surest" or col=="n0" else (("cs200","$200"),("cs3000","$3,000")): print(f"\n{nm}, {w}, {s} a trade"); [line(n,T[(T.lane==l)&f(T)],col,c) for n,f in F]
# the 5x run: enters about 5.5 minutes after the hour
def pths(d,col,gcol,hcol,c):
    n=len(d); M=np.full((n,50),np.nan); Le=np.zeros(n,int)
    for k,x in enumerate(d.itertuples()):
        i,j,s=int(x.i),int(x.j),x.s; e=OP[i+1,j]*(1+s*getattr(x,gcol)); h=int(getattr(x,hcol)); b=i+1+h; cost=FEES+getattr(x,c); p=pd.Series(CL[i+1:b+1,j]).ffill().fillna(e).values; g=s*(p/e-1)-s*(np.exp(GT[i+1:b+1]-GT[i])-1)-cost; m=min(len(g),50); M[k,:m]=g[:m]; M[k,m-1]=getattr(x,col)-cost; Le[k]=m
    return d.i.values.astype(int)+1,Le,M,M[np.arange(n),Le-1],d.j.values.astype(int)
S0=tests([tuple(x) for x in [(int(r.i),int(r.j),r.s,int(r.b),r.r,r.sure) for r in T.itertuples()]],"2025-01-01","2026-12-01")[1]; T=T.sort_values(["i","sure"],ascending=[True,False]).reset_index(drop=True); y=pd.to_datetime(S0*H+T0,unit="s")
print("\nTHE 5X RUN, 333 runs (reached 5x | left with under 0.2x | middle end)")
def five(n,d,col,g,h,c,cap):
    Z=many(pths(d,col,g,h,c),S0,1.24,cap,1.5)[:,0]; f=lambda z:f"{100*(z>=4.99).mean():3.0f}% | {100*(z<.2).mean():3.0f}% | {np.median(z):.2f}x"; print(f"  {n:64s} {f(Z)}   2026 only: {f(Z[y.year==2026])}")
T["flat"]=.0035-FEES; T["zero"]=0.; T["g_"]=T.gap0
five("as in its study (full hour, flat 0.35%, 20x everywhere)",T,"n0","gap0","h0","flat",.9); five("+ in 1.5 minutes late",T,"n60","gap60","h60","flat",.9); five("+ in 5.5 minutes late, as it really is",T,"n300","gap300","h300","flat",.9)
for c,s in(("cs1100","$1,100"),("cs3000","$3,000")): five(f"+ real books at {s}, and Bitget's leverage (cap)",T,"n300","gap300","h300",c,.6)
for n,f in F[3:4]+F[5:]: five(f"REAL with {n.strip()}",T[f(T)].reset_index(drop=True),"n300","gap300","h300","cs1100",.6)
five("REAL but 1.5 minutes late instead of 5.5, no floor",T,"n60","gap60","h60","cs1100",.6); five("REAL, 1.5 minutes late, owner's floor",T[F[3][1](T)].reset_index(drop=True),"n60","gap60","h60","cs1100",.6)
T.to_parquet(L+"rep2.parquet")

print("\nKEPT AGAINST THROWN OUT (owner's floor), difference a trade, weeks as pieces")
for l in("draft","surest"):
    d=T[T.lane==l].copy(); d["x"]=d.n60-FEES-d.cs200; k=F[3][1](d); w=(d.t0//604800).values; rng=np.random.default_rng(0); u=np.unique(w); ix={v:np.flatnonzero(w==v) for v in u}; xs=d.x.values; ks=k.values; b=[]
    for _ in range(2000): p=np.concatenate([ix[v] for v in rng.choice(u,len(u))]); b.append(xs[p][ks[p]].mean()-xs[p][~ks[p]].mean())
    print(f"  {l}: {100*(xs[ks].mean()-xs[~ks].mean()):+.2f}% (95% range {100*np.quantile(b,.025):+.2f} to {100*np.quantile(b,.975):+.2f}), chance it is not above zero {np.mean(np.array(b)<=0):.3f}")
g=T[T.lane=="draft"].gap60.dropna().values; rng=np.random.default_rng(1); print(f"late fill of the past drafts: middle {100*np.median(g):+.2f}%, mean {100*g.mean():+.2f}%, spread {100*g.std():.2f}%; ten in a row as bad as the live 1.08%: {np.mean([rng.choice(g,10).mean()>=.0108 for _ in range(20000)]):.3f}")

print("\nTHE 5X RUN with the owner's floor on its Draft trades only (looked at after the results above)"); m=(T.lane=="surest")|F[3][1](T); five("REAL, floor on the Draft half only",T[m].reset_index(drop=True),"n300","gap300","h300","cs1100",.6)
x=T.n300-FEES-T.cs1100
for n,k in(("all",x==x),("owner's floor",F[3][1](T)),("floor on the Draft half",m)): print(f"  {n}: {k.sum()} trades, {100*x[k].mean():+.2f}% each 5.5 minutes late at $1,100; 2026 {100*x[k&(T.t0>=1767225600)].mean():+.2f}%")
