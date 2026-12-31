import os,sys; sys.path.insert(0,os.getcwd()); from factory import *
T=pd.read_parquet("/home/claude/liq/rep2.parquet"); d=T[(T.lane=="draft")&(T.vol>=25e6)&(T.spr<=.0015)].assign(g=lambda d:d.g0,h=lambda d:d.h0); s=T[T.lane=="surest"].assign(g=lambda d:d.g60,h=lambda d:d.h60); D=pd.concat([d,s]); D=D[D.g.notna()].sort_values("t0").reset_index(drop=True)
X=load(); A=fund_panel(X); G=shields(X,A)["ten"]; n=[str(x) for x in X["names"]]; C=pd.DataFrame(X["c"]).ffill(limit=48).values; v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values; R=np.diff(np.log(C),axis=0,prepend=np.nan); g=np.r_[np.nan,np.diff(G)]; g[~np.isfinite(g)]=0; O=[]
for r in D.itertuples():
    i,j=int(r.i),int(r.j); b=min(i+1+int(r.h),len(C)-1); ten=np.exp(G[b]-G[i])-1; a=max(0,i-719); x,y=R[a:i+1,j],g[a:i+1]; k=np.isfinite(x)&(np.abs(x)<.5); be=float(np.clip((x[k]*y[k]).sum()/max((y[k]**2).sum(),1e-12),.3,2)) if k.sum()>100 else 1.
    o=[q for q in np.argsort(-v24[i])[:52] if q!=j and np.isfinite(C[i,q])][20:50]; z=C[b,o]/C[i,o]-1; z=z[np.isfinite(z)]; pe=np.clip(z,-.6,2).mean() if len(z)>10 else ten
    f=.0012+r.cs200; O.append((r.g-f,r.g-r.s*ten-f-.0014,r.g-r.s*be*ten-f-.0014*be,r.g-r.s*pe-f-.0019,r.g-r.s*(ten+pe)/2-f-.00165,be))
K=["NONE","NOW","BETA","PEERS","MIX"]; D[K+["be"]]=np.array(O); D["y"]=pd.to_datetime(D.t0,unit="s").dt.year; print("trades",len(D),"middle strength",round(D.be.median(),2),"shorts",round((D.s<0).mean(),2))
def show(q,t):
    print(t,len(q))
    for k in K:
        x=q[k]; e=q.groupby("t1")[k].sum().cumsum(); w=x.groupby(q.t0//604800).sum(); print(f"  {k:6s} mean {100*x.mean():+.2f}% | spread {100*x.std():.2f}% | worst 5% {100*x.quantile(.05):.1f}% | t {w.mean()/w.std()*len(w)**.5:.1f} | total {100*e.iloc[-1]:.0f}, deepest fall {100*(np.maximum.accumulate(np.r_[0,e])-np.r_[0,e]).max():.0f} (in % of one trade's dollars) | losing weeks {100*(w<0).mean():.0f}%")
for l in("draft","surest"):
    for y in(2025,2026): show(D[(D.lane==l)&(D.y==y)],f"{l} {y}")
show(D[D.y==2025],"both 2025"); show(D[D.y==2026],"both 2026")
print("\nRISING AND FALLING MARKETS (the ten large coins over the trade's own week, Monday to Sunday)")
wk=(D.i//168).astype(int); mv={w:np.exp(G[min((w+1)*168,len(G)-1)]-G[w*168])-1 for w in wk.unique()}; D["mk"]=wk.map(mv); 
for t,q in(("up more than 5%",D[D.mk>.05]),("-5% to +5%",D[D.mk.abs()<=.05]),("down more than 5%",D[D.mk<-.05])):
    for sd,z in(("shorts",q[q.s<0]),("longs",q[q.s>0]),("all",q)): print(f"  {t:18s} {sd:6s} {len(z):4d} trades | no shield {100*z.NONE.mean():+.2f}% | shield {100*z.NOW.mean():+.2f}% | strength-matched {100*z.BETA.mean():+.2f}%")
W=D.groupby(wk)[["NONE","NOW","BETA"]].sum(); print("worst weeks, % of one trade's dollars: no shield",(100*W.NONE.nsmallest(5)).round().tolist(),"| shield",(100*W.NOW.nsmallest(5)).round().tolist(),"| matched",(100*W.BETA.nsmallest(5)).round().tolist())
ev=sorted([(r.t0,r.s) for r in D.itertuples()]+[(r.t1,-r.s) for r in D.itertuples()]); net=0;tr=0.;last=None;b=0
from itertools import groupby
for t,gp in groupby(ev,key=lambda e:e[0]): x=sum(z for _,z in gp); tr+=abs(x)
print(f"ONE SHIELD FOR ALL TRADES TOGETHER (long and short trades cancel): turnover {tr/len(ev):.0%} of now, saves about {100*.0014*(1-tr/len(ev)):.3f}% a trade")
u=np.sort(D.t0.unique()); on=[((D.t0<=t)&(D.t1>t)) for t in u[::7]]; ne=np.array([abs(D.s[k].sum()) for k in on]); gr=np.array([k.sum() for k in on]); print("shield needed if netted:",f"{ne.sum()/gr.sum():.0%} of now, so that much less margin")
