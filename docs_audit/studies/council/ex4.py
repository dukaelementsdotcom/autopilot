from ex2 import *
a,b=kof("2022-01-01"),kof("2025-01-01"); K=np.arange(a,b); Lq=liq[:,K]; W=(t0//3600+K)//168; Y=np.load("Y.npy")[K]
def st(mask,r):
    c,k=np.nonzero(mask); x=r[c,k]; u,i=np.unique(W[k],return_inverse=True); s=np.bincount(i,x); m=np.bincount(i); mu=x.mean() if len(x) else np.nan; se=(np.sum((s-mu*m)**2))**.5/max(1,len(x)); return f"{mu*100:+.3f}% t{mu/max(se,1e-12):+4.1f} n{len(x):6d}"
r=[R[0][:,K],R[1][:,K]]; ok=Lq&np.isfinite(r[0])&np.isfinite(r[1]); rng={}
# rolling thresholds: strong NO = bottom q of that voter over all earlier hours (no peeking); use previous half-year fold quantiles
def nomask(s,i,q):
    A=np.nan_to_num(CV[s][i][:,K]); out=np.zeros_like(ok); ed=[0]+[kof(x)-a for x in("2022-07-01","2023-01-01","2023-07-01","2024-01-01","2024-07-01")]+[b-a]
    for j in range(1,len(ed)-1): p=A[:,ed[j-1]:ed[j]][ok[:,ed[j-1]:ed[j]]]; out[:,ed[j]:ed[j+1]]=A[:,ed[j]:ed[j+1]]<np.quantile(p,q)
    return out&ok
if __name__=="__main__":
    for s,nm in((0,"NO to LONG -> short"),(1,"NO to SHORT -> long")):
        print("\n",nm); cnt=np.zeros(ok.shape,np.int8)
        for i,g in enumerate(F):
            if np.nan_to_num(CV[s][i][:,K]).std()==0: continue
            mk=nomask(s,i,.02); cnt+=mk; o=r[1-s]; print(f"  {g:12s} itself {st(mk,r[s])} | OPPOSITE {st(mk,o)} | years",[st(mk&(Y==y)[None],o)[:13] for y in(2022,2023,2024)])
        for n in(1,2,3,4,5): print(f"  at least {n} loud no's: OPPOSITE",st(cnt>=n,r[1-s]),"| years",[st((cnt>=n)&(Y==y)[None],r[1-s])[:13] for y in(2022,2023,2024)])
        np.save(f"cnt{s}.npy",cnt)
