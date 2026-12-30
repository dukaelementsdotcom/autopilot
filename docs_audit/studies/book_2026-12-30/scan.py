import numpy as np,json,time; t0=time.time(); D="/home/claude/book/"; Y=np.load(D+"Y.npy",mmap_mode="r"); X=np.load(D+"X.npy"); N=json.load(open(D+"names.json")); g=np.load(D+"g.npz")["g"]; T,C,K=X.shape; day=g//86400; days=np.unique(day); SH=["M15","M60","H60","H240","FLUID"]
three={k for k,n in enumerate(N) if "others" in n or "OKX" in n or "three books" in n}; B=[];lab=[];fam=[];thr=[]
for k,n in enumerate(N):
    x=X[:,:,k]; q=np.nanquantile(x[::3],[.01,.05,.15,.85,.95,.99])
    for s,i,p in(("<=",0,"lowest 1%"),("<=",1,"lowest 5%"),("<=",2,"lowest 15%"),(">=",3,"highest 15%"),(">=",4,"highest 5%"),(">=",5,"highest 1%")): B.append(x<=q[i] if s=="<=" else x>=q[i]); lab.append(f"{n} {p}"); fam.append(k); thr.append((n,s,float(q[i])))
B=np.stack(B,2); P=B.shape[2]; fam=np.array(fam); iu,ju=np.triu_indices(P); ok=(iu==ju)|(fam[iu]!=fam[ju]); iu,ju=iu[ok],ju[ok]; nd=len(days); S=np.zeros((nd,5,2,2,len(iu)),np.float32); M=np.zeros((nd,5,2,2,len(iu)),np.float32)
for a,d in enumerate(days):
    k=day==d; b=B[k].reshape(-1,P).astype(np.float32); y=np.array(Y[k]).reshape(-1,5,2,2); u=b.any(1); b=b[u]; y=y[u]
    for w in range(5):
        for m in(0,1):
            for s in(0,1): z=y[:,w,m,s]; f=np.isfinite(z); bb=b[f]; M[a,w,m,s]=(bb.T@bb)[iu,ju]; S[a,w,m,s]=(bb.T@(bb*np.log1p(np.maximum(6*z[f],-.3))[:,None].astype(np.float32)))[iu,ju]
print("scanned",round(time.time()-t0),"s; conditions",P,"pairs",len(iu),flush=True); n=M.sum(0); dd=(M>0).sum(0); is3=np.isin(fam[iu],list(three))|np.isin(fam[ju],list(three)); need=np.where(is3,12,25); good=(n>=200)&(dd>=need); mean=S.sum(0)/np.maximum(n,1); R=S-0; t=S.sum(0)/np.sqrt((S.astype(float)**2).sum(0)+1e-12); t=np.where(good,t,-99)
h=np.where(np.isin(np.arange(nd),np.flatnonzero(days<days[29])),0,1); half3=np.where(days<days[40],0,1)
def part(sel): return S[sel].sum(0)/np.maximum(M[sel].sum(0),1)
A1,A2=part(h==0),part(h==1); Q1,Q2=part((half3==0)),part(half3==1); lo=np.where(is3,np.minimum(Q1,Q2),np.minimum(A1,A2))
rng=np.random.default_rng(0); E=rng.choice([-1.,1.],(500,nd)).astype(np.float32)
for m,nm in((0,"TAKER"),(1,"MAKER")):
    g_=good[:,m]; tt=t[:,m]; mx=np.full(500,-9.); SS=S[:,:,m].reshape(nd,-1); x=np.flatnonzero(g_.ravel())
    for a in range(0,len(x),40000): F=SS[:,x[a:a+40000]]; mx=np.maximum(mx,(E@(F/np.sqrt((F.astype(float)**2).sum(0)+1e-12).astype(np.float32))).max(1))
    print(f"{nm}: tests {g_.sum()} | growth above 0 {((mean[:,m]>0)&g_).sum()} | above 0 in both halves {((lo[:,m]>0)&g_).sum()} | t>3 {(tt>3).sum()} | best t {tt.max():.2f}, luck middle {np.median(mx):.2f}, 95% {np.quantile(mx,.95):.2f}",flush=True)
    sc=np.where((lo[:,m]>0)&g_,tt,-99).ravel(); c={}; k=0
    for z in np.argsort(-sc)[:20000]:
        w,s,p=np.unravel_index(z,tt.shape); key=tuple(sorted((int(fam[iu[p]]),int(fam[ju[p]]))))
        if any(c.get(q,0)>=2 for q in set(key)): continue
        for q in set(key): c[q]=c.get(q,0)+1
        o=1-m; print(f"  {'long' if s==0 else 'short'} {SH[w]}: {lab[iu[p]]}"+("" if iu[p]==ju[p] else f" + {lab[ju[p]]}")+f" | {int(n[w,m,s,p])} moments {int(dd[w,m,s,p])} days | growth {100*mean[w,m,s,p]:+.2f}% t {tt[w,s,p]:.1f} | worse half {100*lo[w,m,s,p]:+.2f}% | {'taker' if o==0 else 'maker'} {100*mean[w,o,s,p]:+.2f}%"); k+=1
        if k==16: break
np.savez(D+"scan.npz",mean=mean,t=t,n=n,dd=dd,lo=lo,iu=iu,ju=ju,fam=fam); json.dump(dict(lab=lab,thr=thr),open(D+"lab.json","w"))
