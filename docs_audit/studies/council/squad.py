"""coin jury for a squad: every group learns which coins beat the others over the next h hours (vol-scaled, market removed); walk-forward half-year steps"""
import sys, time; import numpy as np, pandas as pd; from voters import *
z1=np.load("out1.npz"); O=z1["O"]; C_=z1["C"]; stp=z1["stp"]; HZ=int(sys.argv[1]) if len(sys.argv)>1 else 24
dv=np.load("dvol.npy") if False else None
lo=np.log(O); fw=np.full_like(lo,np.nan); fw[:,:nh-HZ-1]=lo[:,1+HZ:]-lo[:,1:nh-HZ]                       # from the next hour's open, HZ hours
vol=pd.DataFrame(np.diff(lo,axis=1,prepend=np.nan).T).ewm(halflife=24*15,min_periods=24*10).std().values.T; y0=np.where(liq,fw/(vol*HZ**.5+1e-9),np.nan); y0=np.clip(y0,-4,4)
hm=np.nanmean(y0,0); rel=y0-hm; np.savez(f"lab{HZ}.npz",fw=fw,vol=vol)
if __name__=="__main__":
    out=np.full((len(COIN),nc,nh),np.nan,np.float32); tt=time.time()
    for fi,(a,b) in enumerate(FOLDS):
        b=min(b,nh); ks=np.arange(24*60,a-HZ-24); ks=ks[ks%6==fi%6]; Cs,Ks=np.nonzero(np.isfinite(rel[:,ks])&(row[:,ks]>=0)); Ks=ks[Ks]; y=rel[Cs,Ks]; Ct,Kt=np.nonzero(row[:,a:b]>=0); Kt=Kt+a
        s=Kt%4==0; Ct,Kt=Ct[s],Kt[s]
        for gi,(g,cl) in enumerate(COIN.items()):
            X=nan(X_coin(Cs,Ks,cl)); has=np.isfinite(X).mean(1)>=.5
            if has.sum()<20000: continue
            M=HGR(max_iter=60,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=2000,l2_regularization=50,max_bins=127,early_stopping=False,random_state=0).fit(X[has],y[has]); XT=nan(X_coin(Ct,Kt,cl)); h=np.isfinite(XT).mean(1)>=.5; p=np.zeros(len(Ct),np.float32); p[h]=M.predict(XT[h]); out[gi,Ct,Kt]=p
    np.save(f"sq{HZ}.npy",out); print(HZ,round(time.time()-tt),"s")
