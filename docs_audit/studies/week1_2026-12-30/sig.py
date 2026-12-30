from load import *; from rm import physics as PH; import time,pickle
k5=pd.read_parquet("k5.parquet"); liq=pd.read_parquet("collect/rec5m_liq.parquet"); book=pd.read_parquet("collect/rec5m_book.parquet"); K={c:{q:g[q].to_numpy("int64" if q=="t" else "float64") for q in("t","o","h","l","c","v","tb")} for c,g in k5.groupby("coin")}; upto=int(min(liq.t.max(),book.t.max(),k5.t.max())); born=int(liq.t.min())+3*86400; O=[]
liq=liq[liq.coin.isin(K)]; book=book[book.coin.isin(K)]
for n in(1,2,3,6):
    M=I.features(K,liq,book,upto,n)
    for x in((10.0,) if n in(1,2,3) else(6.0,10.0,15.0)):
        for o in I.scan(M,K,{},born,cap=None,xmin=x): O.append({**{k:o[k] for k in("trigger","coin","te")},"var":f"n{n}x{x:g}",**{f"m_{k}":v for k,v in o["m"].items() if isinstance(v,(int,float))}})
S1=pd.DataFrame(O); S1.to_parquet("sig_liq.parquet"); wk=S1.te>=1797980400; print(S1.assign(w1=wk).groupby(["var","trigger","w1"]).size().unstack([2]))
