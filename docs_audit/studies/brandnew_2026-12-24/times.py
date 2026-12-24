from base import *
P=[("TQQQ","QQQ",3),("SQQQ","QQQ",-3),("SOXL","SOXX",3),("SOXS","SOXX",-3),("MUU","MU",2),("INTW","INTC",2),("SNXX","SNDK",2),("MVLL","MRVL",2),("MSTU","MSTR",2),("CSOPSKHYNIX2L","SKHYNIX",2),("KORU","EWY",3),("SOXL","SMH",3),("SOXS","SMH",-3)]
have=lambda s:os.path.exists(f"{F}/z/{s}USDT.npz"); allz=[f[:-8] for f in os.listdir(F+"/z")]
def get(s): k=np.load(f"{F}/z/{s}USDT.npz")["k"]; return pd.DataFrame(k[:,1:6],index=k[:,0].astype(int),columns=list("ohlcv"))
def ref(d,t0,days):
    h=(d.index.values%86400)//H; wd=((d.index.values//86400)+3)%7; q=(h>=17)&(h<20)&(wd<5); return d.c[q].groupby(d.index.values[q]//86400).mean()
rows=[]
for a,b,L in P:
    if not(have(a) and have(b)): print("missing",a if not have(a) else "",b if not have(b) else ""); continue
    A,B=get(a),get(b); T=A.index.intersection(B.index); A,B=A.loc[T],B.loc[T]; ra,rb=ref(A,0,0),ref(B,0,0); day=T.values//86400; h=(T.values%86400)//H; ix=np.searchsorted(ra.index.values,day-(h<20),side="right")-1; rb=rb.reindex(ra.index); ok=(ix>=0)&((h>=20)|(h<13)|(((day+3)%7)>=5)); g=np.where(ok,(A.c.values/ra.values[ix]-1)-L*(B.c.values/rb.values[ix]-1),np.nan); print(a,b,L,"days",len(ra),"from",pd.to_datetime(T[0],unit="s").date(),"$M/day fund",round(A.v.sum()/max(len(ra),1)/1e6,1),"gap: median",round(100*np.nanmedian(abs(g)),2),"95%",round(100*np.nanpercentile(abs(g),95),2)); 
    for G in(.01,.02):
        t=0
        while t<len(T)-14:
            if not abs(g[t])>=G: t+=1; continue
            s=-np.sign(g[t]); p=A.o.values[t+1]; k=t+1
            while k<min(t+12,len(T)-1) and np.isfinite(g[k]) and abs(g[k])>abs(g[t])/4 and np.sign(g[k])==np.sign(g[t]): k+=1
            x=A.o.values[min(k+1,len(T)-1)]; rows.append((T[t],f"{a}",G,s*(x/p-1),-s*L*0+s*L*-(B.o.values[min(k+1,len(T)-1)]/B.o.values[t+1]-1),k-t,abs(g[t]))); t=k+1
R=pd.DataFrame(rows,columns=["t","pair","G","r","parent","hold","gap"]); R.to_parquet(F+"/times.parquet"); mid=np.median(R.t//86400) if len(R) else 0
def show(tag,d):
    if len(d)<8: print(tag,len(d)); return
    day=d.groupby(d.t//86400).r.mean()-.0014; print(f"{tag:26s} n {len(d):4d} days {len(day):3d} won {100*(d.r>.0014).mean():.0f}% net {100*(d.r.mean()-.0014):+.2f}% (0.25%: {100*(d.r.mean()-.0025):+.2f}) by day t {day.mean()/day.std(ddof=1)*len(day)**.5:+.2f} | gap {100*d.gap.mean():.2f}% hold {d.hold.mean():.1f} h | parent's share {100*d.parent.mean():+.2f}%")
