import sys; import numpy as np; from voters import *
def ann(x,n): return x.mean()/x.std()*n**.5
F=list(COIN); lo=np.log(np.load("out1.npz")["O"])
def folio(sig,a,b,HZ,step=24,off=0,cost=.0006,gross=1.,k=None,vol=None,smooth=0):
    """weights set at the open after hour kk, held to the next set. sig [coin,hour]"""
    kk=np.arange(a+(off-a)%step,min(b,nh)-step-2,step); W=np.zeros(nc); out=[];n=0; prev=np.zeros(nc); sm=np.zeros(nc); tv=0
    for t in kk:
        s=np.where(liq[:,t]&np.isfinite(sig[:,t])&np.isfinite(lo[:,t+1]),sig[:,t],np.nan); g=np.isfinite(s)
        if g.sum()<10: continue
        s=np.where(g,s-np.nanmean(s),0.); 
        if k: o=np.argsort(-np.where(g,s,-9)); w=np.zeros(nc); w[o[:k]]=1; o=np.argsort(np.where(g,s,9)); w[o[:k]]=-1
        else: w=s
        w=w/np.maximum(vol[:,t],.003); w=np.where(g,w,0); w=np.where(w>0,w/max(w[w>0].sum(),1e-9),np.where(w<0,w/max(-w[w<0].sum(),1e-9),0))*gross/2
        sm=smooth*sm+(1-smooth)*w; w=sm.copy(); r=np.nan_to_num(np.expm1(lo[:,t+1+step]-lo[:,t+1])); out.append((t,(w*r).sum()-np.abs(w-prev).sum()*cost,(w*r).sum(),np.abs(w-prev).sum(),(np.abs(w-prev)>.02*gross).sum())); prev=w*(1+r)
    return np.array(out)
if __name__=="__main__":
    a,b=kof("2022-01-01"),kof("2025-01-01")
    for HZ in(24,72):
        S_=np.load(f"sq{HZ}.npy",mmap_mode="r"); L=np.load(f"lab{HZ}.npz"); vol=L["vol"]; print("\nhorizon",HZ); Z_=[]
        for i,g in enumerate(F):
            s=np.array(S_[i]); 
            if not np.isfinite(s).any(): continue
            with np.errstate(all="ignore"): s=(s-np.nanmean(np.where(liq,s,np.nan),0))/np.nanstd(np.where(liq,s,np.nan),0)
            s=np.clip(np.nan_to_num(s),-3,3); s[:,np.arange(nh)%4!=0]=np.nan; o=folio(s,a,b,HZ,vol=vol); 
            if len(o): Z_.append(s); print(f"  {g:12s} gross Sharpe {ann(o[:,2],365):+.2f} net {ann(o[:,1],365):+.2f} turnover {o[:,3].mean():.2f}")
        T=sum(Z_); np.save(f"T{HZ}.npy",T.astype(np.float32))
        for sm in(0,.5,.7,.85): 
            o=folio(T,a,b,HZ,vol=vol,smooth=sm); yr=np.load("Y.npy")[o[:,0].astype(int)]; print(f"  ALL VOTERS smooth {sm}: gross {ann(o[:,2],365):+.2f} net {ann(o[:,1],365):+.2f} vol {o[:,1].std()*365**.5*100:.0f}% turnover {o[:,3].mean():.2f} changes/day {o[:,4].mean():.1f} by year",[round(ann(o[yr==y,1],365),2) for y in(2022,2023,2024)])
        for k in(3,5): o=folio(T,a,b,HZ,vol=vol,k=k,smooth=.5); print(f"  {k}+{k} coins: net {ann(o[:,1],365):+.2f} vol {o[:,1].std()*365**.5*100:.0f}% changes/day {o[:,4].mean():.1f}")
