"""one minute grid: book of 3 venues + Binance 1-minute prices. INVENTION YEARS ONLY: Nov 9 - Dec 29 2026"""
import pandas as pd,numpy as np,glob
CO="BTC ETH SOL XRP BNB DOGE HYPE ZEC ADA SUI LINK AVAX".split(); END=int(pd.Timestamp("2026-12-30").timestamp()); A=int(pd.Timestamp("2026-11-09").timestamp()); g=np.arange(A,END,60)
f=sorted(glob.glob("b/days/*.parquet"))+sorted(glob.glob("b/book/2026-12-29/*.parquet")); d=pd.concat([pd.read_parquet(x).astype({"c":str,"venue":str}) for x in f]); d=d[d.t<END].drop_duplicates(["t","c","venue"]); NUM=["mid","bid","ask","spr","b02","a02","b05","a05","b1","a1","b2","a2","cov"]; Z={}
for v in("binance","bybit","okx"):
    x=d[d.venue==v]
    for k in NUM: Z[f"{v}_{k}"]=x.pivot(index="t",columns="c",values=k).reindex(index=g,columns=CO).to_numpy(np.float64)
for k in("o","h","l","c","v","tb"): Z["k_"+k]=np.full((len(g),len(CO)),np.nan)
for j,c in enumerate(CO):
    x=pd.concat([pd.read_parquet(y) for y in sorted(glob.glob(f"k/{c}_*.parquet"))]).drop_duplicates("t").set_index("t").reindex(g)
    for k in("o","h","l","c","v","tb"): Z["k_"+k][:,j]=x[k].to_numpy()
np.savez_compressed("g.npz",g=g,**Z); print(len(g),{v:round(np.isfinite(Z[v+"_mid"]).mean(),3) for v in("binance","bybit","okx")},"prices",np.isfinite(Z["k_c"]).mean())
m=Z["binance_mid"]
for lag in(-1,0,1): print("book mid at t against the minute bar's open shifted",lag,np.nanmedian(np.abs(m/np.roll(Z["k_o"],lag,0)-1),0).round(6)[:4])
c=Z["k_c"];o=Z["k_o"]; import numpy as np
print("position of the snapshot inside its minute (0=open,1=close):",np.nanmedian([(m[:,j]-o[:,j])[abs(c[:,j]/o[:,j]-1)>.001].sum()/(c[:,j]-o[:,j])[abs(c[:,j]/o[:,j]-1)>.001].sum() if False else np.nansum(((m[:,j]-o[:,j])*(c[:,j]-o[:,j])))/np.nansum((c[:,j]-o[:,j])**2) for j in range(12)]).round(2))
