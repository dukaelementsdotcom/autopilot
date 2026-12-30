from sim import *; import pickle
t0,P=panel(); k5=pd.read_parquet("k5.parquet"); a=pd.read_parquet("sig_liq.parquet"); b=pd.concat([pd.read_parquet(f"sig_phy{i}.parquet") for i in(0,1)]).sort_values("te"); last={}; keep=[]
for r in b.itertuples():
    k=(r.coin,r.trigger); ok=r.te-last.get(k,-1e12)>=7200; keep.append(ok)
    if ok: last[k]=r.te
D=pd.concat([a,b[keep]]).reset_index(drop=True); D["sd"]=D.trigger.map(I.TRIGGERS).astype(float); D["sig"]=vols(D,k5); D=D[D.te<1798614000-0].reset_index(drop=True); D["w1"]=D.te>=1797980400
# raw drift: signal's coin after h minutes from the entry minute, and the middle coin's
cs=list(P); C3=np.stack([P[c][:,3] for c in cs],1); med={}
idx=((D.te+60-t0)//60).astype(int).values; ci=np.array([cs.index(c) if c in P else -1 for c in D.coin])
ff=pd.DataFrame(C3).ffill(limit=30).values
for h in(5,15,30,60,240,1440):
    j=idx+h; ok=(j<len(ff))&(ci>=0); x=np.full(len(D),np.nan); y=x.copy(); x[ok]=ff[j[ok],ci[ok]]/ff[idx[ok],ci[ok]]-1; y[ok]=np.nanmedian(ff[j[ok]]/ff[idx[ok]]-1,1); D[f"d{h}"]=100*D.sd*x; D[f"m{h}"]=100*D.sd*(x-y)
for h in(60,1440): j=np.maximum(idx-h,0); D[f"past{h}"]=100*D.sd*(ff[idx,ci]/ff[j,ci]-1); D[f"mkt{h}"]=100*D.sd*np.nanmedian(ff[idx]/ff[j]-1,1)
for s,sh in SH.items(): r=run(P,t0,D,sh); D[f"{s}_r"]=100*r.r; D[f"{s}_mfe"]=100*r.mfe; D[f"{s}_mae"]=100*r.mae; D[f"{s}_min"]=r["min"]; D[f"{s}_how"]=r.how
D.to_parquet("D.parquet")
