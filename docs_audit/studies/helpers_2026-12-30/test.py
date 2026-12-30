"""python ../helpers_2026-12-30/test.py (inside factory_2026-12-27)"""
import os,sys; sys.path.insert(0,os.getcwd()); from factory import *
T=pd.read_parquet("/home/claude/liq/rep2.parquet").merge(pd.read_parquet("/home/claude/liq/pre.parquet"),on=["c","t0"],how="left"); X=load(); A=np.nan_to_num(fund_panel(X)); names=[str(x) for x in X["names"]]; C=pd.DataFrame(X["c"]).ffill().values; bt=names.index("BTC")
d=T[(T.lane=="draft")&(T.vol>=25e6)&(T.spr<=.0015)].assign(x=lambda d:d.n0-.0026-d.cs200); s=T[T.lane=="surest"].assign(x=lambda d:d.n60-.0026-d.cs200); D=pd.concat([d,s]); D=D[D.x.notna()].sort_values("t0").reset_index(drop=True); D["y"]=pd.to_datetime(D.t0,unit="s").dt.year
raw=T.sort_values("t0"); K={}
for r in raw.itertuples(): K.setdefault((r.lane,r.c,r.s),[]).append((r.t0,r.t1,r.n60-.0026-r.cs200))
oth={"draft":"surest","surest":"draft"}; med={l:g[g.y==2025].sure.median() for l,g in D.groupby("lane")}
def fund(i,j):
    a=A[max(0,i-9):i+2,j]; n=np.flatnonzero(a); return a[n[-1]] if len(n) else 0.                                   # paid up to the entry hour itself
D["SURE"]=[r.sure>=med[r.lane] for r in D.itertuples()]
D["AGREE"]=[any(0<=r.t0-a<=86400 for a,_,_ in K.get((oth[r.lane],r.c,r.s),[])) for r in D.itertuples()]
D["COMPANY"]=D.groupby(["lane","t0","s"]).x.transform("size")>=3
D["FUNDING"]=[r.s*fund(int(r.i),int(r.j))<=0 for r in D.itertuples()]
D["BOOK"]=np.where(D.pb.notna()&D.pa.notna(),np.sign(D.pb-D.pa)==D.s,np.nan)
D["FRESH"]=[not any(b<=r.t0 and r.t0-b<=72*3600 and z<0 for l in("draft","surest") for _,b,z in K.get((l,r.c,r.s),[])) for r in D.itertuples()]
D["CALM BTC"]=[r.s*(C[int(r.i),bt]/C[int(r.i)-4,bt]-1)>-.01 for r in D.itertuples()]
H_=["SURE","AGREE","COMPANY","FUNDING","BOOK","FRESH","CALM BTC"]; rng=np.random.default_rng(0)
def cmp(d,k):
    ok=k.notna() if hasattr(k,"notna") else np.ones(len(d),bool); d,k=d[ok],k[ok].astype(bool); a,b=d.x[k],d.x[~k]
    if len(a)<30 or len(b)<30: return len(a),len(b),np.nan,np.nan,1.
    w=(d.t0//604800).values; u=np.unique(w); W=np.searchsorted(u,w); x=d.x.values; kk=k.values; S1,N1,S0,N0=(np.bincount(W,z,len(u)) for z in(x*kk,kk*1.,x*~kk,~kk*1.)); q=rng.integers(0,len(u),(2000,len(u))); z=S1[q].sum(1)/np.maximum(N1[q].sum(1),1)-S0[q].sum(1)/np.maximum(N0[q].sum(1),1); return len(a),len(b),a.mean(),b.mean(),float((z<=0).mean())
for l,g in D.groupby("lane"):
    print(f"\n{l}: {len(g)} trades, {100*g.x.mean():+.2f}% each"); R={}
    for h in H_:
        a=cmp(g[g.y==2025],g[g.y==2025][h]); b=cmp(g[g.y==2026],g[g.y==2026][h]); R[h]=(a,b); f=lambda q:f"good {q[0]:4d} {100*q[2]:+.2f}% / not {q[1]:4d} {100*q[3]:+.2f}% p {q[4]:.3f}"; print(f"  {h:9s} 2025: {f(a)} | 2026: {f(b)}")
    ch=[h for h in H_ if R[h][0][4]<=.05]; o=sorted(ch,key=lambda h:R[h][1][4]); ps=[]; m=0.
    for i,h in enumerate(o): m=max(m,min(1.,R[h][1][4]*(len(o)-i))); ps.append((h,round(m,3)))
    print("  chosen by 2025:",ch,"| confirmed by 2026 (corrected p):",ps); n=g[H_].astype(float).fillna(.5).sum(axis=1)
    for y in(2025,2026): z=g.y==y; print(f"  CONFLUENCE {y}: "+" | ".join(f"{lo}-{hi} good: {int((z&(n>=lo)&(n<hi+1)).sum())} trades {100*g.x[z&(n>=lo)&(n<hi+1)].mean():+.2f}%" for lo,hi in((0,3),(4,4),(5,5),(6,7)))," p of 5+ against less",cmp(g[z],(n[z]>=5))[4])
