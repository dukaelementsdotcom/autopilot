"""the Exit Door with cheaper trading. Limit order at the last price when the decision falls, filled only if the market trades 0.02% THROUGH it within the next hour; otherwise bought at market an hour later (0.05% fee + 0.02% slippage)"""
import sys; from judge import *; F="/home/claude/inv"; names=coins(F)
K={s:np.load(f"{F}/k5/{s}.npy",mmap_mode="r") for s in names}
def sim(H,E,maker=.0002,taker=.0005,slip=.0002,wait=12,thr=.0002,limit=True):
    """walk the real target positions through 5-minute bars; every change is an order. returns net per decision, share filled by limit, cost per side in bp against the price when decided"""
    T,J=H.shape; net=np.zeros(T); fl=[];pay_=[]
    P=np.stack([np.nan_to_num(np.asarray(K[s][:,C_][np.minimum(E-1,len(K[s])-1)],float)) for s in names],1)
    for a in range(T-1):
        r=np.where((P[a]>0)&(P[a+1]>0),P[a+1]/np.where(P[a]>0,P[a],1)-1,0); net[a]+=(H[a]*r).sum()                  # marked from decision price to decision price
        d=H[a]-(H[a-1] if a else 0)
        for j in np.flatnonzero(np.abs(d)>1e-9):
            p=P[a,j]; e=E[a]; b=np.asarray(K[names[j]][e:e+wait+1],float)
            if p<=0 or not np.isfinite(b).any(): continue
            if limit:
                hit=(np.nanmin(b[:wait,Lw])<=p*(1-thr)) if d[j]>0 else (np.nanmax(b[:wait,Hh])>=p*(1+thr))
                if hit: c=maker; fl.append(1)
                else: q=b[wait,O] if np.isfinite(b[wait,O]) else p; c=np.sign(d[j])*(q/p-1)+taker+slip; fl.append(0)
            else: q=b[1,O] if np.isfinite(b[1,O]) else p; c=np.sign(d[j])*(q/p-1)+taker+slip
            net[a]-=abs(d[j])*c; pay_.append((abs(d[j]),c))
    w=np.array(pay_); return net,np.mean(fl) if fl else 0,1e4*(w[:,0]*w[:,1]).sum()/w[:,0].sum()
def one(path):
    z=np.load(path); return z["E"],np.where(z["LV"],z["door"],np.nan),z["LV"],z["R8"]
for nm,path,Y in(("2023-2024 (explore)",F+"/concepts_explore.npz",(2023,2024)),("2025-2026 (already opened)",F+"/concepts_judge.npz",(2025,2026))):
    E,s,LV,r=one(path); H=patient(s,LV); wk=E//2016; yr=np.where(E<idx(Y[1],1,1),*Y); print(nm)
    for lab,kw in(("market orders",dict(limit=False)),("limit, then market after 1 h",dict())):
        n,f,c=sim(H,E,**kw); S=np.array([n[wk==u].sum() for u in np.unique(wk)]); eq=np.cumsum(n); print(f"   {lab:30s} net {n.mean()*109500:+6.1f}% a year, t {S.mean()/S.std(ddof=1)*len(S)**.5:+.2f}, by year {[round(float(n[yr==y].mean()*109500),1) for y in Y]}, limit filled {100*f:.0f}%, cost a side {c:.1f} bp, deepest fall {100*(np.maximum.accumulate(eq)-eq).max():.0f}%",flush=True)
    # strength: next 24 h of the coin against the average coin, by how extreme the door is
    r24=np.full(r.shape,np.nan); x=np.nan_to_num(r); r24[:-2]=(1+x[:-2])*(1+x[1:-1])*(1+x[2:])-1; m=np.nanmean(np.where(LV,r24,np.nan),1,keepdims=True); rel=(r24-m)*np.sign(s); a=np.abs(s)
    for lo,hi in((0,.25),(.25,.5),(.5,1),(1,2),(2,3),(3,5),(5,99)):
        q=(a>lo)&(a<=hi)&np.isfinite(rel)&LV
        if q.sum()<20: continue
        w=np.repeat(wk[:,None],s.shape[1],1)[q]; v=rel[q]; g=np.array([v[w==u].sum() for u in np.unique(w)]); sh=q&(s<0); lo_=q&(s>0); print(f"   door strength {lo}-{hi}: n {q.sum():5d}, 24 h move the right way {1e4*v.mean():+6.1f} bp (t {g.mean()/g.std(ddof=1)*len(g)**.5:+.1f}) | shorts {1e4*rel[sh].mean():+.0f} longs {1e4*rel[lo_].mean():+.0f}")
