from sim import *; import time,gc; T00=time.time(); k5=pd.read_parquet("k5.parquet"); cs=sorted(k5.coin.unique()); A0,A1=1794441600,int(k5.t.max()); g=np.arange(k5.t.min(),A1+1,300); H_=3600
W=lambda d,c:d.drop_duplicates(["coin","t"],keep="last").pivot(index="t",columns="coin",values=c).reindex(index=g,columns=cs).astype("float64")
def asof(d,c,delay,limit): x=d.drop_duplicates(["coin","t"],keep="last").pivot(index="t",columns="coin",values=c).reindex(columns=cs).astype(float).sort_index(); x.index=x.index+delay-300; ix=x.index.union(g); return x.reindex(ix).ffill(limit=None).reindex(g).where(x.notna().reindex(ix).astype(float).replace(0,np.nan).ffill(limit=limit).reindex(g)==1)      # known from the end of the bar on
c,v,tb,h,l=(W(k5,q) for q in("c","v","tb","h","l")); lr=np.log(c); r=lr.diff(); f=(2*tb-v)*c; dv=v*c; mk=lambda n:lr.diff(n).median(axis=1); br=lambda s:pd.DataFrame(np.repeat(np.asarray(s,float)[:,None],len(cs),1),g,cs); F={}
sd=r.rolling(288,min_periods=144).std(); vol=sd*12**.5
for n,k in((1,"5m"),(3,"15m"),(12,"1h"),(48,"4h"),(288,"24h")): F["move "+k]=lr.diff(n)
for n,k in((12,"1h"),(48,"4h"),(288,"24h")): F["vs market "+k]=lr.diff(n)-br(mk(n))
F["market 1h"],F["market 24h"]=br(mk(12)),br(mk(288)); F["move 1h in swings"]=lr.diff(12)/vol
for n,k in((1,"5m"),(6,"30m"),(24,"2h")): F["buyers "+k]=tb.rolling(n).sum()/v.rolling(n).sum()
F["net buying 1h"]=f.rolling(12).sum()/dv.rolling(288,min_periods=144).mean(); F["net buying 24h"]=f.rolling(288,min_periods=144).sum()/dv.rolling(288,min_periods=144).sum(); z=lambda x:(x-x.rolling(288,min_periods=144).mean())/x.rolling(288,min_periods=144).std(); F["buying without price 1h"]=z(f.rolling(12).sum())-z(r.rolling(12).sum())
F["volume 15m"]=dv.rolling(3).mean()/dv.rolling(288,min_periods=144).mean(); kl=lambda n:(f*r).rolling(n).sum()/(f**2).rolling(n).sum(); F["impact (Kyle) 1h / 24h"]=kl(12)/kl(288)
L=pd.read_parquet("collect/rec5m_liq.parquet"); lS,lL=W(L,"liqS").fillna(0),W(L,"liqL").fillna(0); nr=lambda x:x.shift(12).rolling(2016,min_periods=576).mean().clip(lower=1000)
for s,x in(("shorts",lS),("longs",lL)): F[f"{s} liquidated 5m"]=x/nr(x); F[f"{s} liquidated 30m"]=x.rolling(6).sum()/(6*nr(x))
F["liquidation side 1h"]=(lS-lL).rolling(12).sum()/(lS+lL).rolling(12).sum().where(lambda y:y>20000); a,b=lS.sum(axis=1),lL.sum(axis=1); F["market liquidation side 1h"]=br((a-b).rolling(12).sum()/(a+b).rolling(12).sum()); F["market liquidations 30m"]=br((a+b).rolling(6).mean()/(a+b).shift(12).rolling(2016,min_periods=576).mean())
bk=W(pd.read_parquet("collect/rec5m_book.parquet"),"imb"); F["book 5m"]=bk; F["book 1h"]=bk.rolling(12,min_periods=6).mean(); F["book turn 30m"]=bk-bk.shift(6)
D=pd.read_parquet("collect/rec_depth.parquet"); 
for q,k in(("b1","bids"),("a1","asks")): x=asof(D,q,H_,14); F[f"{k} depth vs day"]=x/x.rolling(288,min_periods=100).mean()
M=pd.read_parquet("x_metrics.parquet"); oi=asof(M,"sum_open_interest",300,3)
for n,k in((3,"15m"),(12,"1h"),(48,"4h"),(288,"24h")): F["open interest "+k]=np.log(oi/oi.shift(n))
F["open interest x move 1h"]=F["open interest 1h"]*np.sign(F["move 1h"]); tp=asof(M,"sum_toptrader_long_short_ratio",300,3); ls=asof(M,"count_long_short_ratio",300,3); F["crowd long/short"]=np.log(ls); F["crowd 4h"]=np.log(ls/ls.shift(48)); F["big accounts 4h"]=np.log(tp/tp.shift(48)); F["big minus crowd"]=z(np.log(tp))-z(np.log(ls))
def f8(d):
    d=d.sort_values(["coin","t"]).copy(); d["iv"]=d.groupby("coin").t.diff().clip(3600,8*3600); d["iv"]=d.groupby("coin").iv.transform("median"); d["f8"]=d.fr*8*3600/d.iv; return asof(d,"f8",0,150)
bf=pd.read_parquet("collect/rec_funding.parquet"); fb=asof(bf,"fr",H_,24); fg,fo=(f8(pd.read_parquet(f"x_fund_{x}.parquet")) for x in("bitget","okx")); hl=pd.read_parquet("x_fund_hl.parquet"); fh=asof(hl,"fr",0,36); F["funding"]=fb; F["funding Hyperliquid"]=fh.rolling(24,min_periods=12).mean(); F["funding Hyperliquid - Binance"]=fh.rolling(96,min_periods=24).mean()-fg; F["funding OKX - Bitget"]=fo-fg; q=np.stack([x.to_numpy() for x in(fb,fg,fo,fh)]); import warnings; warnings.simplefilter("ignore"); F["funding spread, 4 exchanges"]=pd.DataFrame(np.nanmax(q,0)-np.nanmin(q,0),g,cs).where(np.isfinite(q).sum(0)>=3)
pr=W(pd.read_parquet("collect/rec5m_prem.parquet"),"prem"); F["premium"]=pr; F["premium vs day"]=pr-pr.rolling(288,min_periods=144).mean(); F["premium turn 30m"]=pr.rolling(3).mean()-pr.shift(6).rolling(3).mean(); ph=asof(hl,"prem",0,36); F["premium Hyperliquid vs day"]=ph-ph.rolling(288,min_periods=144).mean()
t0,P=panel(); m=np.stack([P[x][:,3] for x in cs],1); ti=(g+300-t0)//60-1; ok=(ti>=0)&(ti<len(m)); bg=pd.DataFrame(np.nan,g,cs); bg.loc[ok]=pd.DataFrame(m).ffill(limit=5).to_numpy()[ti[ok]]; bs=np.log(bg/c); F["Bitget futures - Binance spot turn 30m"]=bs-bs.rolling(6).mean().shift(1); F["Bitget futures - Binance spot vs day"]=bs-bs.rolling(288,min_periods=144).mean()
cb=pd.read_parquet("x_cb.parquet"); 
for x in("BTC","ETH"): p=np.log(cb[cb.coin==x].drop_duplicates("t").set_index("t").cb.reindex(g)/c[x]); F[f"Coinbase premium {x}"]=br(p.rolling(6,min_periods=3).mean()-p.rolling(288,min_periods=144).mean())
de=pd.read_parquet("collect/deribit_opt.parquet"); de=de[de.cur=="BTC"].drop_duplicates("t").set_index("t").sort_index(); de.index=de.index+3600-300; dd=lambda k:de[k].reindex(de.index.union(g)).ffill(limit=60).reindex(g); F["options skew 24h"]=br(dd("rr25_7")-dd("rr25_7").shift(288)); F["options volatility 24h"]=br(dd("atm7")-dd("atm7").shift(288)); F["options skew"]=br(dd("rr25_7"))
F["volatility"]=vol; F["volatility 1h / 24h"]=r.rolling(12).std()/sd; r12=lr.diff(12); F["trend quality (Hurst)"]=.5*np.log((r12.rolling(288).var())/(r.rolling(288).var()))/np.log(12); hi,lo=h.rolling(288).max(),l.rolling(288).min(); F["place in day's range"]=(c-lo)/(hi-lo)
hr=pd.Series(((g+300)//3600)%24,g); F={k:x.to_numpy("float32") for k,x in F.items()}; keep=g+300>=A0; G=g[keep]; X=np.stack([x[keep] for x in F.values()],2); X[~np.isfinite(X)]=np.nan; np.save("X.npy",X); json.dump(list(F),open("X.json","w")); V=vol.to_numpy()[keep]; np.save("G.npy",G); print("readings",X.shape,"missing share by reading >20%:",{k:round(float(np.isnan(X[...,i]).mean()),2) for i,k in enumerate(F) if np.isnan(X[...,i]).mean()>.2},round(time.time()-T00),"s",flush=True); del F,X; gc.collect()
# outcomes
fu=pd.read_parquet("x_fund_bitget.parquet"); n=len(m); CF=np.zeros((n,len(cs)),np.float32)
for j,x in enumerate(cs):
    y=fu[fu.coin==x]; i=((y.t.values-t0)//60); q=(i>=0)&(i<n); np.add.at(CF[:,j],i[q],y.fr.values[q].astype(np.float32))
CF=np.cumsum(CF,0); hf=np.array([min(HALF.get(x,HM),.0015) for x in cs]); TEN=[x for x in("BTC","ETH","SOL","XRP","DOGE","ADA","LINK","AVAX","LTC","BNB") if x in cs]; ji=[cs.index(x) for x in TEN]; mf=pd.DataFrame(m).ffill(limit=30).to_numpy(); bl=np.nanmean(np.diff(np.log(mf[:,ji]),axis=0,prepend=np.nan),1); BI=np.cumsum(np.nan_to_num(bl)); BF=CF[:,ji].mean(1); bh=float(hf[ji].mean())
from numba import prange
@njit(parallel=True)
def alone(a,i0,vol,cf,half,sh,out):
    k,lo,hi,tp,hold,arm,first,keep,trail=sh
    for q in prange(len(i0)):
        i=i0[q]; sg=vol[q]
        if i<0 or i+5>=len(a) or not np.isfinite(sg) or not np.isfinite(a[i,0]): continue
        st=min(max(k*sg,lo),hi); ar=arm if arm>=0 else -arm*sg; tr=trail if trail>=0 else -trail*sg
        for s in(0,1):
            z=1. if s==0 else -1.; e=a[i,0]*(1+z*(half+.0002)); o=one(a,i,e,z,st,tp,int(hold),ar,first,keep,tr,half,5)
            if np.isfinite(o[0]): out[q,s]=o[0]-z*(cf[min(i+int(o[2]),len(a)-1)]-cf[i])
@njit(parallel=True)
def gap(cl,op,cf,BI,BF,i0,half,bh,hold,mode,out):
    """coin against the ten: r = half of (coin's side + basket's side), both sides' costs; stop at a 3% gap; mode 1 = LOCK on the gap"""
    cost=(4*.0005+2*(half+.0002)+2*(bh+.0002))/2
    for q in prange(len(i0)):
        i=i0[q]; e=op[i] if 0<=i<len(op) else np.nan
        if not np.isfinite(e) or i<1 or i+hold>=len(op): continue
        for s in(0,1):
            z=1. if s==0 else -1.; best=0.; armed=False; lock=-.03; g=0.
            for k in range(hold):
                c=cl[i+k]
                if np.isfinite(c): g=z*((c/e-1)-(np.exp(BI[i+k]-BI[i-1])-1))
                if g<=lock: break
                best=max(best,g)
                if mode==1:
                    if g>=.05: break
                    if (i+k+1)%5==0:
                        if not armed:
                            if best>=.012: armed=True; lock=.003
                        else: lock=max(lock,.8*best)
            out[q,s]=(g-z*((cf[i+k]-cf[i])-(BF[i+k]-BF[i])))/2-cost
S={}; mk_=lambda s:(s["k"],s["lo"],s["hi"],s["tp"],s["hold"]//60,(-s["armVol"] if "armVol" in s else s.get("arm",I.ARM)) if s.get("ratchet") else 0.,s.get("first",I.FIRST_LOCK),s.get("keep",I.KEEP_FRAC) if s.get("ratchet") else -9.,-s["trailVol"] if "trailVol" in s else 9.)
for n_ in(30,60,120,240): S[f"{n_//60} h" if n_>=60 else "30 min"]=(3.,.008,.03,0.,n_,0.,0.,-9.,9.)
for n_ in("MID","RUNNER","LOCK","TRAIL"): S[n_]=mk_(I.SHAPES[n_])
GP={"gap 1 h":(60,0),"gap 4 h":(240,0),"gap 12 h":(720,0),"gap 24 h":(1440,0),"gap LOCK":(4320,1)}; names=list(S)+list(GP); i0=((G+300+60-t0)//60).astype(np.int64); Y=np.full((len(G),len(cs),len(names),2),np.nan,np.float32)
for j,x in enumerate(cs):
    a=P[x]
    for w,(nm,s) in enumerate(S.items()): o=np.full((len(G),2),np.nan); alone(a,i0,V[:,j],CF[:,j],hf[j],s,o); Y[:,j,w]=o
    for w,(nm,(ho,mo)) in enumerate(GP.items()): o=np.full((len(G),2),np.nan); gap(mf[:,j],a[:,0],CF[:,j],BI,BF,i0,hf[j],bh,ho,mo,o); Y[:,j,len(S)+w]=o
np.save("Y.npy",Y); json.dump(dict(names=names,coins=cs),open("Y.json","w")); print("outcomes",Y.shape,round(time.time()-T00),"s"); 
for w,nm in enumerate(names): print(f"{nm:9s} any coin, any time: long {100*np.nanmean(Y[:,:,w,0]):+.3f}% short {100*np.nanmean(Y[:,:,w,1]):+.3f}% | swing {100*np.nanstd(Y[:,:,w,0]):.2f}% | growth a trade long {100*np.nanmean(np.log1p(np.maximum(6*Y[:,:,w,0],-.95))):+.2f}% short {100*np.nanmean(np.log1p(np.maximum(6*Y[:,:,w,1],-.95))):+.2f}% | missing {np.isnan(Y[:,:,w,0]).mean():.0%}")
