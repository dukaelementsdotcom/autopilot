"""round 2. usage: round2.py <z> explore|judge"""
import sys; from lib import *; from signals import *; import warnings; warnings.simplefilter("ignore")
Z,mode=sys.argv[1:3]; C_=.0025; JD=day(2026,9,15); END=day(2026,12)-1
def T(x,w):
    x=np.array(x,float); w=np.array(w); u=np.unique(w)
    if len(u)<4: return f"n {len(x)}"
    s=np.array([x[w==k].sum() for k in u]); return f"n {len(x):4d} wk {len(u):3d} mean {100*x.mean():+.2f}% med {100*np.median(x):+.2f} t {s.mean()/s.std(ddof=1)*len(s)**.5:+.2f} won {100*(x>0).mean():.0f}%"
wd=lambda d:((T0//86400+d)+3)%7
def shares(X,lo,hi):
    o=X["o"]; v=np.nan_to_num(X["v"]); ix=lambda s:[SHARE.index(k+"USDT") for k in s.split() if k+"USDT" in SHARE]; out={}
    KR=ix("SAMSUNG SKHYNIX"); US=ix("MU SNDK SOXL WDC SMH DRAM MRVL AMD NVDA TSM AVGO INTC"); 
    for th in(.005,.01):
        for ex in(25,31):
            x=[];w=[]
            for d in range(max(lo,day(2026,6,3)),hi):
                if wd(d)>=5: continue
                if ex>24 and wd(d)==4: continue                                    # Friday night: Seoul does not open
                a,m,e=d*D+13,d*D+21,d*D+ex; u=np.nanmean(np.log(o[m,US]/o[a,US])); k=np.nanmean(np.log(o[m,KR]/o[a,KR])); g=u-k
                if np.isfinite(g) and abs(g)>=th: x.append(np.sign(g)*np.nanmean(o[e,KR]/o[m,KR]-1)-C_); w.append(d//7)
            out[f"BATON BACK gap>={th} out {ex-24:02d}:00"]=(x,w)
    CR=ix("MSTR COIN CRCL HOOD MARA IREN BMNR HUT CYPH MSTU"); bt=X["btc"]
    for th in(.01,.02):
        for m_,ex in((32,39),(36,39)):
            x=[];w=[]
            for d in range(max(lo,day(2026,3,10)),hi):
                n=1
                if wd(d)>=4: continue                                             # Monday to Thursday nights
                a,m,e=d*D+21,d*D+m_,d*D+ex; R=np.diff(np.log(o[a-240:a+1,CR]),axis=0); B=np.diff(np.log(bt[a-240:a+1])); 
                for q,c in enumerate(CR):
                    r=R[:,q]; ok=np.isfinite(r)
                    if ok.sum()<200 or not np.isfinite(o[[a,m,e],c]).all() or v[a-120:a,c].sum()/5<2e6: continue
                    # sensitivity from 4-hour moves of the last 10 days
                    r4=np.nan_to_num(r).reshape(-1,4).sum(1); b4=B.reshape(-1,4).sum(1); be=(r4*b4).mean()/(b4**2).mean(); g=be*np.log(bt[m]/bt[a])-np.log(o[m,c]/o[a,c])
                    if abs(g)>=th: x.append(np.sign(g)*(o[e,c]/o[m,c]-1)-C_); w.append(d//7)
            out[f"TWO THERMOMETERS gap>={th} from {m_-24:02d}:00"]=(x,w)
    BIG=[i for i in range(len(SHARE))]
    for th in(1.,1.5):
        x=[];w=[]
        for d in range(max(lo,day(2026,3,1)),hi):
            if wd(d)>=4: continue
            a,l,m,e=d*D+13,d*D+19,d*D+20,d*D+32
            if d>=day(2026,11,1): l+=1; m+=1                                       # New York winter time: the close is 21:00 UTC
            m1=m+0; vol=np.nanstd(np.diff(np.log(o[a-240:a+1]),axis=0),0); D1=np.log(o[l]/o[a])/(vol*6**.5+1e-9); L1=np.log(o[m]/o[l]); f=m1+1; dv=v[a-120:a].sum(0)/5
            i=np.flatnonzero((dv>=5e6)&(np.abs(D1)>=th)&(np.sign(L1)==np.sign(D1))&(np.abs(L1)>=vol)&np.isfinite(o[f])&np.isfinite(o[e]))
            for q in i: x.append(-np.sign(L1[q])*(o[e,q]/o[f,q]-1)-C_); w.append(d//7)
        out[f"HOMEWORK ECHO day>={th}"]=(x,w)
    return out
def clock(lo,hi):
    names=coins(); N=hi*D+80; N=min(N,(T1-T0)//H); X=load(Z,names,N); o=X["o"]; v=np.nan_to_num(X["v"]); cf=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),X["fund"]]),0); out={}; ev=[]
    for j,s in enumerate(names):
        g=np.load(f"{Z}/{s}.npz")["f"]
        if len(g)<30: continue
        ti=np.round((g[:,0]-T0)/H).astype(int); gap=np.diff(ti,prepend=ti[0]-8)
        for q in range(10,len(ti)):
            if gap[q]<gap[q-1] and gap[q] in(1,2,4) and np.all(gap[q-3:q]==gap[q-1]) and lo*D<=ti[q]<hi*D: ev.append((ti[q],j,g[q-3:q+1,1].mean(),int(gap[q])))
    for h in(24,72):
        for nm,f in(("all",lambda e:True),("payers pay >=0.1%",lambda e:abs(e[2])>=.001),("shorts pay",lambda e:e[2]<0),("longs pay",lambda e:e[2]>0)):
            x=[];w=[]
            for t,j,fr,g in ev:
                if t+h+1>=N or not f((t,j,fr,g)) or not np.isfinite(o[t+1,j]) or not np.isfinite(o[t+1+h,j]) or v[t-24:t,j].sum()<5e6: continue
                sd=1 if fr<0 else -1; x.append(sd*(o[t+1+h,j]/o[t+1,j]-1-(cf[t+h+2,j]-cf[t+2,j]))-C_); w.append(t//168)
            out[f"CLOCK SPEEDS UP {nm} {h}h"]=(x,w)
    return out
if __name__=="__main__":
    lo,hi=(day(2026,2,1),JD) if mode=="explore" else (JD,END-1); X=load(Z,SHARE,(hi if mode=="explore" else END)*D); X["btc"]=load(Z,["BTCUSDT"],len(X["o"]))["o"][:,0]
    if mode=="explore": hi-=2
    for k,(x,w) in shares(X,lo,hi).items(): print(k.ljust(44),T(x,w))
    for k,(x,w) in clock(*((day(2023,1),day(2025,1)-4) if mode=="explore" else (day(2025,1),day(2026,11,27)))).items(): print(k.ljust(44),T(x,w))
