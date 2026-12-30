from load import *; from rm import physics as PH; import time,sys
k5=pd.read_parquet("k5.parquet"); liq=pd.read_parquet("collect/rec5m_liq.parquet"); liq=liq[liq.coin.isin(set(k5.coin))]; V=pd.read_parquet("collect/venue5.parquet"); K={c:{q:g[q].to_numpy("int64" if q=="t" else "float64") for q in("t","o","h","l","c","v","tb")} for c,g in k5.groupby("coin")}
N0=PH.N; upto=int(min(liq.t.max(),k5.t.max())); born=int(liq.t.min())+3*86400; fired={}; O=[]; part,parts=int(sys.argv[1]),int(sys.argv[2]); ends=list(range(upto,born,-288*300))[::-1]; ends=[e for i,e in enumerate(ends) if i*parts//len(ends)==part]
t0=time.time()
for e in ends:
    PH.N=N0+288; oi=V if e>=1798100000 else None; M=PH.measure(K,liq[liq.t<=e],None,oi,e); PH.N=N0; T=M["t"]
    for at in range(len(T)-288,len(T)):
        for trig,coin,m in PH.fires(M,at): O.append({"trigger":trig,"coin":coin,"te":int(T[at])+300,"var":"phys",**{f"m_{k}":v for k,v in m.items()}})
    print(pd.to_datetime(e,unit="s"),len(O),round(time.time()-t0),flush=True)
pd.DataFrame(O).to_parquet(f"sig_phy{part}.parquet")
