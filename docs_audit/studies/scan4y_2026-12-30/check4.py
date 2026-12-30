"""1) trades recomputed the slow way from the raw files; 2) planted edges: how big must an edge be for the scan to find it"""
import numpy as np,pandas as pd,json; from scan4 import *; U=json.load(open("/home/claude/y4/U.json")); R="/home/claude/y4/raw/"; rng=np.random.default_rng(5)
bad=0;tot=0;worst=0
for m in("2023-08","2024-03","2025-05"):
    T=np.load(M+f"T_{m}.npy"); Y=np.load(M+f"Y_{m}.npy",mmap_mode="r"); X=np.load(M+f"X_{m}.npy",mmap_mode="r"); P=pd.Period(m)
    for _ in range(100):
        j=int(rng.integers(50)); i=int(rng.integers(len(T)-900)); c=U[m][j]; k=pd.read_parquet(R+f"k_{c}_{m}.parquet").sort_values("t"); k=k[k.t>=T[i]].reset_index(drop=True); vol=float(X[i,j,names.index("volatility")]); q=int(rng.choice([1,6])); s=int(rng.integers(2)); z=1-2*s
        if len(k)<865 or not vol>0 or k.t[0]!=T[i] or not np.isfinite(Y[i,j,q,s]): continue
        e=k.o[0]; st=min(max(3*vol,.008),.03); lock=-st; armed=False; best=0; res=None; n=48 if q==1 else 864; f=0.
        for b in range(n):
            o,h,l,x=k.o[b],k.h[b],k.l[b],k.c[b]; f+=(k.fr[b] if b>0 and k.fr[b]==k.fr[b] else 0.); lo,hi,op=(l/e-1,h/e-1,o/e-1) if z>0 else (1-h/e,1-l/e,1-o/e)
            if lo<=lock+1e-12: res=min(lock,op); break
            if q==6 and hi>=.05: res=.05; break
            best=max(best,hi)
            if q==6:
                if armed: lock=max(lock,.8*best,best-9)
                elif best>=.012: armed=True; lock=.003
        if res is None: res=z*(x/e-1)
        d=abs(res-z*f-(.0012 if j<10 else .0019)-float(Y[i,j,q,s])); tot+=1; bad+=d>2e-4; worst=max(worst,d)
print("trades recomputed separately:",tot,"| different:",bad,"| largest gap %.4f%%"%(100*worst),flush=True)
for u in("FULL","LIQUID"):
    J=json.load(open(f"picks_{u}.json")); L=labels(J["broad"]); W=[(int(a),int(b),int(w),int(s)) for a,b,w,s in zip(rng.integers(len(L),size=60),rng.integers(len(L),size=60),rng.integers(13,size=60),rng.integers(2,size=60)) if L[a][0]!=L[b][0]]; col={s:[([],[]) for _ in W] for s in("discover","validate")}
    for s_ in col:
        for m in months(s_):
            te,X,Y=load(m,s_,u); B=conds(X,te,J["thr"],J["broad"])
            for (i,j,w,s),(ys,tt) in zip(W,col[s_]): a,b=np.nonzero(B[:,:,i]&B[:,:,j]); ys.append(np.asarray(Y[a,b,w,s])); tt.append(te[a])
    for e in(.003,.005,.01):
        A=V=n=0; g_=[]
        for q in range(len(W)):
            y,t=(np.concatenate(v) for v in col["discover"][q]); ok=np.isfinite(y); y,t=y[ok].astype(float),t[ok]; y2,t2=(np.concatenate(v) for v in col["validate"][q]); o2=np.isfinite(y2); y2,t2=y2[o2].astype(float),t2[o2]
            if len(y)<300 or len(np.unique(t//WK))<40 or len(y2)<30: continue
            n+=1; r=test(gr(y-y.mean()+e),t); r2=test(gr(y2-y2.mean()+e),t2); g_.append(r[2]); A+=r[3]>J["luck95"]; V+=r[3]>min(z["t"] for z in J["pick"]) and r2[4]*50<=.05
        print(f"{u}: planted net edge {100*e:.1f}% a trade (growth {100*np.median(g_):+.1f}%): beats luck in discovery {A} of {n}, reaches the 50 and passes validation {V} of {n}",flush=True)
