"""who holds the move: Binance position records at the event, 2022-2024 only"""
from look1 import *; import datetime as dt
D_="/home/claude/op/me/"
def hold(X,E):
    n=[str(x) for x in X["names"]]; ds=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%d"); R=[]
    for i,j,sg,m in E:
        t=(i+1)*H+T0; P=[f"{D_}{n[j]}_{ds(t-60-b)}.npy" for b in(86400,0)]; a=[np.load(p) for p in P if os.path.exists(p)]; a=np.vstack(a) if a else np.zeros((0,7)); a=a[a[:,0]<=t-300]; a=a[np.argsort(a[:,0])] if len(a) else a
        if len(a)<100 or t-a[-1,0]>3600: R.append([np.nan]*13); continue
        def at(b): k=np.searchsorted(a[:,0],t-b,side="right")-1; return a[max(k,0)]
        z,y,w,v=a[-1],at(86400-300),at(3*H),at(8*H); v24=X["v"][max(i-23,0):i+1,j].sum()
        with np.errstate(all="ignore"): R.append([z[1]/y[1]-1,z[1]/w[1]-1,z[2]/v24,np.log(z[5]),np.log(z[5]/y[5]),np.log(z[4]),np.log(z[4]/y[4]),np.log(z[3]),np.log(z[4]/z[5]),np.log(z[4]/z[5]*y[5]/y[4]),np.log(z[5]/w[5]),np.log(z[4]/w[4]),np.nanmean(np.log(np.clip(a[-36:,6],.05,20)))])
    d=pd.DataFrame(R,columns="oi24 oi3 oi_vol crowd crowd24 big big24 topacc big_crowd big_crowd24 crowd3 big3 taker3".split()); return d.replace([np.inf,-np.inf],np.nan)
def fifths(D,q,S,Lg,t):
    for f in D:
        x=D[f].values[q]; k=np.isfinite(x); u=np.full(len(x),-1); 
        if k.sum()<200: continue
        u[k]=np.minimum((rankdata(x[k])/(k.sum()+1)*5).astype(int),4); print(f"  {f:11s} n {k.sum():4d} short "+" ".join("%+.2f(%+.1f)"%tw(S[q][u==a],t[q][u==a]) for a in range(5))+"  | long "+" ".join("%+.2f(%+.1f)"%tw(Lg[q][u==a],t[q][u==a]) for a in range(5)),flush=True)
if __name__=="__main__":
    X=load(); A=fund_panel(X); E=[e for e in events(X) if ts("2022-01-01")<=e[0]*H+T0<CUT-3*86400]; D=hold(X,E); I=np.array([e[0] for e in E]); J=np.array([e[1] for e in E]); sg=np.array([e[2] for e in E]); t=I*H+T0
    for ex in((.10,.08,24),):
        S=sim(I,J,-np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex); Lg=sim(I,J,np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex)
        for d in(1,-1): print("== after",d*20,"%",ex); fifths(D,sg==d,S,Lg,t)
