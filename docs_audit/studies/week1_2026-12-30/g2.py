from sim import *; from rm import gen2 as G; t0,P=panel(); k5=pd.read_parquet("k5.parquet"); liq=pd.read_parquet("collect/rec5m_liq.parquet"); book=pd.read_parquet("collect/rec5m_book.parquet"); K={c:{q:g[q].to_numpy("int64" if q=="t" else "float64") for q in("t","o","h","l","c","v","tb")} for c,g in k5.groupby("coin")}; liq=liq[liq.coin.isin(K)]; book=book[book.coin.isin(K)]; upto=int(min(liq.t.max(),book.t.max(),k5.t.max())); born=int(liq.t.min())+3*86400
pr=pd.read_parquet("collect/rec5m_prem.parquet").drop_duplicates(["coin","t"]).pivot(index="t",columns="coin",values="prem"); pr=pr.reindex(np.arange(pr.index.min(),pr.index.max()+1,300)); dv=(pr-pr.rolling(288,min_periods=144).mean())/1e4; ix={t:i for i,t in enumerate(dv.index)}; dvv=dv.to_numpy(); cc={c:i for i,c in enumerate(dv.columns)}
crowd=lambda c,te:(lambda x:None if not np.isfinite(x) else float(x))(dvv[ix[te-300],cc[c]] if c in cc and te-300 in ix else np.nan)
O=pd.DataFrame(G.orders(K,liq,book,upto,{},born,crowd=crowd,cap=None)); D=O[["trigger","coin","te"]].copy(); D["sd"]=D.trigger.map(I.TRIGGERS).astype(float); D["sig"]=vols(D,k5); D=D[D.te<1798614000]
a=pd.read_parquet("sig_liq.parquet"); a=a[(a["var"]=="n3x10")&a.trigger.isin(["SQZ_LONG","SNAP_SHORT"])&(a.te<1798614000)][["trigger","coin","te"]].copy(); a["trigger"]+="|W15"; a["sd"]=np.where(a.trigger.str.contains("LONG"),1.,-1.); a["sig"]=vols(a,k5); D=pd.concat([D,a]).sort_values("te").reset_index(drop=True); D["w1"]=D.te>=1797980400
def spec(n):
    s=I.SHAPES[n]; o=dict(k=s["k"],lo=s["lo"],hi=s["hi"],tp=s["tp"],hold=s["hold"]//60)
    if s.get("ratchet"): o.update(arm=-s["armVol"] if "armVol" in s else s.get("arm",I.ARM),first=s.get("first",I.FIRST_LOCK),keep=s.get("keep",I.KEEP_FRAC),trail=-s["trailVol"] if "trailVol" in s else 9.)
    return o
R={n:run(P,t0,D,spec(n)) for n in("MICRO","MID","RUNNER","LOCK","TRAIL")}; day=D.te//86400
def tt(x,d): g=x.groupby(d).sum(); return g.mean()/g.std()*len(g)**.5 if len(g)>2 else 0
print("entry                before W1 (41 days): n | net % a trade by exit (t by day)                         || W1")
for t in list(I.GEN2)+["SQZ_LONG|W15","SNAP_SHORT|W15"]:
    s=[]
    for w in(False,True):
        q=(D.trigger==t)&(D.w1==w); s.append(f"n {q.sum():3d} "+" ".join(f"{n} {100*R[n].r[q].mean():+.2f}({tt(R[n].r[q].dropna(),day[q]):+.1f})" for n in R))
    print(f"{t:17s}",s[0],"||",s[1])
allq=~D.trigger.str.contains("W15"); 
for n in R: print(n,"all six Gen-2 entries: before",round(100*R[n].r[allq&~D.w1].mean(),3),"W1",round(100*R[n].r[allq&D.w1].mean(),3))
for n in("LOCK","TRAIL"):
    q=D.trigger==list(I.GEN2)[0]; 
    for t in list(I.GEN2):
        q=(D.trigger==t); d=D[q].reset_index(drop=True); r=R[n][q].reset_index(drop=True); e,dd,k=acct(d,r.r.values,r["min"].values); print(f"   $500 at 30% x 20, {t} {n}: ${e:,.0f}, fell {100*dd:.0f}%, {k} trades",end=";")
    print()
# exits on every first-generation signal, paired
E=pd.read_parquet("D.parquet"); E=E[E["var"].isin(["n3x10","n6x10","phys"])&~E.trigger.str.startswith(("FUEL","SPRING"))].drop_duplicates(["coin","te","sd"]).reset_index(drop=True); d=E.te//86400
base=run(P,t0,E,spec("RUNNER")).r
for n in("MICRO","MID","LOCK","TRAIL"): r=run(P,t0,E,spec(n)).r-base; print(f"{n} minus RUNNER on the same {len(E)} signals: before {100*r[~E.w1].mean():+.3f} (t {tt(r[~E.w1].dropna(),d[~E.w1]):+.1f}), W1 {100*r[E.w1].mean():+.3f} (t {tt(r[E.w1].dropna(),d[E.w1]):+.1f})")
