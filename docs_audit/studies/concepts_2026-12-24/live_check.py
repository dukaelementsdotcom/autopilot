"""does the door read from our own hourly recorder agree with the one from Binance's archive? also: 8-hourly longs with a fill 30 minutes late"""
from jam import *; import pandas as pd
K={s:np.load(f"{F}/k5/{s}.npy",mmap_mode="r") for s in names}
S="/home/claude/st2/collect/"; dp=pd.read_parquet(S+"rec_depth.parquet"); ox=pd.read_parquet(S+"ex_okx.parquet"); print(dp[dp.coin=="SOL"][["t","b2","a2","b1","a1","n"]].tail(2).to_string()); print(ox[ox.coin=="SOL"].tail(2).to_string())
def live(c,t,ld=14*24):
    """score at unix hour t from hourly rows that were finished before t"""
    k=K[c+"USDT"]; i=(t-T0)//300; px=np.asarray(k[i-ld*12:i][11::12,C_],float); d=dp[(dp.coin==c)&(dp.t>=t-ld*3600)&(dp.t<t)].drop_duplicates("t").set_index("t"); o=ox[(ox.coin==c)&(ox.t>=t-ld*3600)&(ox.t<=t)].drop_duplicates("t").set_index("t"); g=np.arange(t-ld*3600,t,3600)
    oi=o.oi_ccy.reindex(g).ffill(limit=2).values; ou=o.oi_usd.reindex(g).ffill(limit=2).values; de=(d.b2+d.a2).reindex(g).values; ex=np.log(ou/de)
    if np.isfinite(ex).sum()<200 or not np.isfinite(ex[-3:]).any(): return np.nan
    now=ex[-3:][np.isfinite(ex[-3:])][-1]; q=ex[np.isfinite(ex)]; N=(now-q.mean())/(q.std()+1e-9); a=np.diff(oi[-73:]); add=np.where(np.isfinite(a)&(a>0),a,0); p=px[-72:]; r=np.diff(np.log(px)); vol=np.nanstd(r[-168:])*24**.5
    if add.sum()<=0: return np.nan
    return np.clip((np.log(px[-1])-np.log((add*p).sum()/add.sum()))/vol,-3,3)*max(0,N)
z=np.load(F+"/concepts_judge.npz"); s=np.where(z["LV"],z["door"],np.nan); E=z["E"]; A=[];B=[];W=[]
for a in np.flatnonzero(E>=idx(2026,12,9)):
    for j,c in enumerate(names):
        if np.isfinite(s[a,j]) and c!="BTCUSDT" and c[:-4] in set(dp.coin): v=live(c[:-4],int(T0+E[a]*300)); A.append(s[a,j]); B.append(v); W.append((a,c[:-4]))
A=np.array(A);B=np.array(B); q=np.isfinite(B); print("pairs",len(A),"live readable",q.sum(),"correlation",np.corrcoef(A[q],B[q])[0,1].round(2)); print("jams >=2 archive",(A[q]>=2).sum(),"live",(B[q]>=2).sum(),"both",((A[q]>=2)&(B[q]>=2)).sum(),"| live jam where archive >=1:",((A[q]>=1)&(B[q]>=2)).sum())
for nm,p in(("2023-2024",F+"/concepts_explore.npz"),("2025-2026",F+"/concepts_judge.npz")):
    t=trades(p); t=t[t[:,1]>0]; 
    for lag in(1,6,12): 
        x=[]; 
        for q in t: k=K[names[int(q[2])]]; a=int(q[0])+lag; e=a+int(q[5])*96; x.append(k[e,O]/k[a,O]-1-.0014 if e<len(k) else np.nan)
        x=np.array(x,float); ok=np.isfinite(x); line(f"{nm} longs, filled {lag*5} min after",x[ok],t[ok,0]//2016)
