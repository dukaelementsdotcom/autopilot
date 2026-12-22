import numpy as np; from ex2 import *
a,b=kof("2022-01-01"),kof("2025-01-01"); K=np.arange(a,b); n=len(F); Lq=liq[:,K]; import datetime as dt
D=(t0//3600+K)//24; W=(t0//3600+K)//168; Y=np.load("Y.npy")[K]
def st(mask,r):
    """mean by coin-hour, t by week"""
    c,k=np.nonzero(mask); x=r[c,k]; w=W[k]; u,i=np.unique(w,return_inverse=True); s=np.bincount(i,x); m=np.bincount(i); mu=x.mean() if len(x) else np.nan; se=(np.sum((s-mu*m)**2))**.5/max(1,len(x)); return f"{mu*100:+.3f}% t{mu/max(se,1e-12):+4.1f} n{len(x):6d} wk{len(u):3d}"
for s,nm in((0,"LONG"),(1,"SHORT")):
    r=R[s][:,K]; ok=Lq&np.isfinite(r); A=np.nan_to_num(CV[s][:,:,K])/sc[s][:,None,None]; B=np.nan_to_num(MV[s][:,K])/ms[s][:,None]; Cs=A.sum(0); Ms=B.sum(0); tot=Cs+Ms
    print("\n"+nm); 
    for q in(.95,.99,.995):
        for l,x in(("coin jury",Cs),("market jury",np.broadcast_to(Ms,Cs.shape)),("both",tot)): th=np.quantile(x[ok],q); mk=ok&(x>th); print(f" top {100-q*100:.1f}% {l:12s}",st(mk,r),"| by year",[st(mk&(Y==y)[None],r)[:13] for y in(2022,2023,2024)])
    print(" market yes(top20%) x coin yes(top5%):",st(ok&(Ms>np.quantile(Ms,.8))[None]&(Cs>np.quantile(Cs[ok],.95)),r)," coin yes, market no:",st(ok&(Ms<np.quantile(Ms,.2))[None]&(Cs>np.quantile(Cs[ok],.95)),r))
    for i,g in enumerate(MK): print(f"   market voter {g:12s} yes {st(ok&(B[i]>np.quantile(B[i],.9))[None],r)}  no {st(ok&(B[i]<np.quantile(B[i],.1))[None],r)}")
    for i,g in enumerate(F):
        if A[i].std()>0: print(f"   coin voter {g:12s} strong yes {st(ok&(A[i]>np.quantile(A[i][ok],.98)),r)}  strong no {st(ok&(A[i]<np.quantile(A[i][ok],.02)),r)}")
