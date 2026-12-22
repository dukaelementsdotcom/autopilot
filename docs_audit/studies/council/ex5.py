import sys; import numpy as np; import ex2 as E; from ex2 import *
W=(t0//3600+np.arange(nh))//168
def wt(mask,r):
    c,k=np.nonzero(mask); x=r[c,k]; u,i=np.unique(W[k],return_inverse=True); s=np.bincount(i,x); n=np.bincount(i); mu=x.mean(); se=(np.sum((s-mu*n)**2))**.5/len(x); return f"{mu*100:+.3f}% t{mu/se:+4.1f} hrs{len(np.unique(k))} wk{len(u)}"
for dl in(1,0):
    o=np.load(f"out{dl}.npz"); E.R=R=np.stack([o["long_r"],o["short_r"]]); E.XT=np.stack([o["long_x"],o["short_x"]]); P=run("tree"); np.save(f"Pt{dl}.npy",P); a,b=kof("2023-01-01"),kof("2025-01-01")
    for s,n in((0,"long"),(1,"short")):
        g=np.zeros_like(liq); g[:,a:b]=True; g&=np.isfinite(P[s]); print("delay",dl,n,[f"top{q}: "+wt(g&(P[s]>np.quantile(P[s][g],1-q/100)),R[s]) for q in(5,1,.2)])
        # best coin only, each hour
        p=np.where(g,P[s],-9); bi=p.argmax(0); bv=p[bi,np.arange(nh)]; ks=np.nonzero(bv>-9)[0]; mk=np.zeros_like(g); kk=ks[bv[ks]>np.quantile(bv[ks],.8)]; mk[bi[kk],kk]=True; print("    one best coin, best 20% of hours:",wt(mk,R[s]))
