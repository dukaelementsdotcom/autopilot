import numpy as np; from sqeval import *
a,b=kof("2022-01-01"),kof("2025-01-01"); Y=np.load("Y.npy")
def norm(s):
    with np.errstate(all="ignore"): s=(s-np.nanmean(np.where(liq,s,np.nan),0))/np.nanstd(np.where(liq,s,np.nan),0)
    return np.clip(np.nan_to_num(s),-3,3)
def show(l,o,q=365):
    yr=Y[o[:,0].astype(int)]; r=o[:,1]; print(f"  {l:46s} gross {ann(o[:,2],q):+.2f} net {ann(r,q):+.2f} vol {r.std()*q**.5*100:.0f}% turn/day {o[:,3].mean()*q/365:.2f} chg/day {o[:,4].mean()*q/365:.1f} yr",[round(float(ann(r[yr==y],q)),2) for y in sorted(set(yr))],flush=True)
def votes_h():
    V={}
    for HZ in(24,72):
        S_=np.load(f"sq{HZ}.npy",mmap_mode="r")
        for i,g in enumerate(F):
            if g!="unlocks": V[g]=V.get(g,0)+norm(np.array(S_[i]))
    return {g:v/2 for g,v in V.items()}
vol=np.load("lab24.npz")["vol"]
if __name__=="__main__":
    V=votes_h(); T,Po=V["trend"],V["positioning"]
    for n,s in(("trend",T),("positioning",Po),("trend+positioning",T+Po),("+volatility",T+Po+.5*V["volatility"]),("+volatility+spotflow",T+Po+.5*V["volatility"]+.5*V["spotflow"]),("+rebound",T+Po+.3*V["rebound"])):
        for sm in(0,.5): show(f"{n} smooth {sm}",folio(s,a,b,24,vol=vol,smooth=sm))
    ag=np.where(np.sign(T)==np.sign(Po),T+Po,0); cl=np.where(np.sign(T)!=np.sign(Po),T+Po,0)
    for sm in(0,.5): show(f"only coins where both AGREE sm{sm}",folio(ag,a,b,24,vol=vol,smooth=sm))
    show("only coins where they CLASH: follow trend",folio(np.where(np.sign(T)!=np.sign(Po),T,0),a,b,24,vol=vol)); show("only coins where they CLASH: follow positioning",folio(np.where(np.sign(T)!=np.sign(Po),Po,0),a,b,24,vol=vol))
    for g in F:
        if g in("unlocks","trend","positioning"): continue
        s=T+Po; veto=np.where(np.sign(V[g])*np.sign(s)<0,np.where(np.abs(V[g])>1,0,s),s); show(f"T+P, VETO by loud clash of {g}",folio(veto,a,b,24,vol=vol,smooth=.5))
    # voter form: weight = positive part of trailing 180-day Sharpe of each voter's own squad
    kk=None; ser={}
    for g in V: o=folio(V[g],kof("2022-01-01"),b,24,vol=vol); ser[g]=(o[:,0],o[:,1])
    t=ser["trend"][0].astype(int); M=np.column_stack([ser[g][1] for g in V]); import pandas as pd
    D=pd.DataFrame(M); sh=(D.rolling(180,min_periods=60).mean()/D.rolling(180,min_periods=60).std()*365**.5).shift(1).fillna(0).clip(lower=0).values; s=np.zeros_like(T)
    for j,k in enumerate(t): s[:,k]=sum(sh[j,i]*V[g][:,k] for i,g in enumerate(V))
    for sm in(0,.5): show(f"VOTER FORM (say follows last 180 days) sm{sm}",folio(np.where(s.any(0)[None],s,np.nan),kof("2022-04-01"),b,24,vol=vol,smooth=sm))
