import numpy as np,pandas as pd,os,glob,sys,json; from scipy.stats import t as Tt; from numba import njit
F="/home/claude/inv"; H=3600; ts=lambda s:int(pd.Timestamp(s).timestamp()); T0=ts("2021-01-01"); N=(ts("2026-12-01")-T0)//H
NOT=set("USDC PAXG XAUT XAU XAG XPT XPD COPPER SPY QQQ AAPL MSFT AMZN GOOGL META TSLA PLTR ORCL DELL GLW ARM RKLB NATGAS BZ CL BTCDOM DEFI FOOTBALL BLUEBIRD SQQQ TQQQ SOXS SOXL UVXY SPCX UNITREE ANTHROPIC OPENAI AAOI AXTI COHR CBRS CRWV LITE NBIS MVLL MUU SNXX INTW CSOPSKHYNIX2L ZHONGJI ZHIPU MINIMAX EWY EWJ STABLE USTC MSTR COIN HOOD CRCL NVDA INTC MU AMD SNDK BMNR SAMSUNG SKHYNIX SKHY SMSN HYUNDAI TSM AVGO NFLX BABA EWT KORU".split())
def load():
    c=f"{F}/brand.npz"
    if os.path.exists(c): z=np.load(c); return {k:z[k] for k in z}
    sys.path.insert(0,"/home/claude/autopilot"); from rm import inventions as I
    sh={x.upper() for v in vars(I).values() if isinstance(v,(tuple,list,set,frozenset)) for x in v if isinstance(x,str)}; nm=[f[:-8] for f in sorted(os.listdir(F+"/z")) if f.endswith("USDT.npz") and f[:-8] not in NOT and f[:-8] not in sh]; X={k:np.full((N,len(nm)),np.nan,"float32") for k in "ohlcvbn"}
    for j,s in enumerate(nm):
        k=np.load(f"{F}/z/{s}USDT.npz")["k"]; i=((k[:,0]-T0)//H).astype(int); q=(i>=0)&(i<N); i=i[q]; k=k[q]
        for a,x in enumerate("ohlcvbn"): X[x][i,j]=k[:,a+1]
    for x in "ohlc": X[x][~(X[x]>0)]=np.nan
    cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); lv=np.zeros(cv.shape,bool); lv[168:]=(cv[168:]-cv[:-168])/7>=2e7; age=np.cumsum(np.isfinite(X["c"]),0); X["live"]=lv&(age>=24*15)&np.isfinite(X["c"])     # known at the close of hour t
    q=X["live"].any(0); X={k:v[:,q] for k,v in X.items()}; X["names"]=np.array(nm)[q]; np.savez(c,**X); return X
@njit
def run(T,J,S,o,h,l,c,tp,sl,hz,mx):
    """signals sorted by hour, strongest first; entry = open of hour T+1"""
    free=np.zeros(o.shape[1],np.int64); out=[]; last=-1; k=0
    for q in range(len(T)):
        t=T[q]; j=J[q]; s=S[q]
        if t!=last: last=t; k=0
        if k>=mx or t<free[j] or t+1+hz>=len(o): continue
        p=o[t+1,j]
        if not p>0: continue
        r=np.nan; b=hz
        for a in range(t+1,t+1+hz):
            if not h[a,j]>0: continue
            if (s>0 and l[a,j]<=p*(1-sl)) or (s<0 and h[a,j]>=p*(1+sl)): r=-sl; b=a-t; break
            if (s>0 and h[a,j]>=p*(1+tp)) or (s<0 and l[a,j]<=p*(1-tp)): r=tp; b=a-t; break
        if r!=r:
            x=c[t+hz,j]
            if not x>0: continue
            r=s*(x/p-1)
        free[j]=t+b; k+=1; out.append((float(t),float(j),float(s),r,float(b)))
    return out
EX=((.03,.03,12),(.05,.05,24))
def trades(X,sig,ex,t0,t1,mx=3):
    """sig = (hour, coin, side, strength)"""
    T,J,S,W=[np.asarray(x) for x in sig]; q=(T>=(ts(t0)-T0)//H)&(T<(ts(t1)-T0)//H-30); T,J,S,W=T[q],J[q],S[q],W[q]; g=np.lexsort((-W,T)); r=run(T[g].astype(np.int64),J[g].astype(np.int64),S[g].astype(np.float64),X["o"],X["h"],X["l"],X["c"],*ex,mx); return np.array(r).reshape(-1,5)
yr=lambda t:pd.to_datetime(t[:,0]*H+T0,unit="s").year.values
def rep(tag,t,years,cost=.0025):
    if len(t)<30: print(f"{tag:46s} n {len(t)}",flush=True); return 0,1,[]
    x=t[:,3]-cost; w=t[:,0]//168; s=pd.Series(x).groupby(w).sum().values; tt=s.mean()/s.std(ddof=1)*len(s)**.5; y=yr(t); ys=[(k,int((y==k).sum()),round(100*x[y==k].mean(),2)) for k in years if (y==k).any()]; L=t[:,2]>0
    print(f"{tag:46s} n {len(t):5d} days {len(np.unique(t[:,0]//24)):4d} won {100*(x>0).mean():.0f}% net {100*x.mean():+.3f}% (0.10% cost {100*(x.mean()+cost-.001):+.3f}) t {tt:+.2f} | long {100*x[L].mean() if L.any() else 0:+.2f} short {100*x[~L].mean() if (~L).any() else 0:+.2f} | {ys}",flush=True); return tt,float(Tt.sf(tt,len(s)-1)),ys
def roll(x,n):
    """sum over the last n rows, this row included"""
    c=np.cumsum(np.nan_to_num(x).astype("float64"),0); r=c.copy(); r[n:]=c[n:]-c[:-n]; r[:n]=np.nan; return r
