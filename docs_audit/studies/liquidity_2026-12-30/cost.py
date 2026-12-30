import pandas as pd,numpy as np; L="/home/claude/liq/"; T=pd.read_parquet(L+"trades.parquet"); D=pd.read_parquet(L+"depth.parquet"); N=pd.read_parquet(L+"now.parquet"); SZ=(200,1100,3000,15000)
def walk(d02,d1,usd,h=0.):
    """average distance from the middle when `usd` walks a book holding d02 dollars within 0.2% and d1 within 1% (evenly spread in between; beyond 1% as thin as before it); h = half the spread"""
    d02=np.where(np.isfinite(d02),d02,d1*.12); d02=np.minimum(d02,d1*.999); a=np.minimum(usd,d02); c=a*(h+.002)/2 if np.isscalar(h) else a*(h+.002)/2; r=usd-a; k=np.maximum(d1-d02,1.); z=.002+r/k*.008; return (c+r*(.002+z)/2)/usd
if __name__=="__main__":
    print("answers",D.ok.value_counts().to_dict()); x=D[(D.t==1798588200)&(D.ok=="ok")].merge(N,on="c"); print("coins with both books",len(x)); m=x[["b1","a1"]].mean(axis=1); m2=x[["b02","a02"]].mean(axis=1)
    print("0.2% level present:",x.b02.notna().mean().round(2)); 
    for s in SZ: q=walk(m2.to_numpy(),m.to_numpy(),s); y=x[f"s{s}"].to_numpy(); k=np.isfinite(y)&np.isfinite(q); big=k&(x.vbg.to_numpy()>1e6); print(f"${s}: Bitget now, middle {100*np.median(y[k]):.3f}% | Binance's book walked {100*np.median(q[k]):.3f}% | ratio Bitget/Binance {np.median(y[k]/q[k]):.2f}, for contracts above $1M {np.median(y[big]/q[big]):.2f}, rank correlation {pd.Series(y[k]).corr(pd.Series(q[k]),method='spearman'):.2f}")
    s=x.spr; print("spread against Binance's 1% depth, rank correlation",s.corr(m,method="spearman").round(2)); d=D[D.t!=1798588200]; print("past moments: 1% depth middle $k",(d[["b1","a1"]].mean(axis=1).median()/1e3).round(),"0.2% level present",d.b02.notna().mean().round(2))
