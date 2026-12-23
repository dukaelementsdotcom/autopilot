"""weather study: features known at t (candles before t only), targets after t, walk-forward ridge"""
import numpy as np, pandas as pd
D="/tmp/sq/wx/"; H=3600; DAY=86400; CUT=1704067200; END=1796083200                 # judge years start Jan 1 2024
def load(end):
    k=pd.read_parquet(D+"k1h.parquet"); k=k[k.t<end]; g=np.arange(k.t.min(),k.t.max()+H,H); W={c:k.pivot(index="t",columns="coin",values=c).reindex(g) for c in "ohlcv"}; v=pd.read_parquet(D+"dvol.parquet"); return W,v[v.t<end]
def table(W,v,every=24,hz=(1,3)):
    o,h,l,c,vol=(W[x] for x in "ohlcv"); pk=(np.log(h/l)**2/(4*np.log(2))); lr=np.log(c).diff(); S=lambda x:x.shift(1)                     # row t = the hour that starts at t; shift(1) = finished hours only
    ro=lambda x,n:S(x).rolling(n,min_periods=int(n*.8)).mean(); F={f"lv{d}":.5*np.log(ro(pk,24*d).clip(lower=1e-9)) for d in (1,3,7,30)}; F["lv6h"]=.5*np.log(ro(pk,6).clip(lower=1e-9))
    F["ret1"]=S(np.log(c)).diff(24); F["neg"]=(-F["ret1"]).clip(lower=0)/np.exp(F["lv7"])/np.sqrt(24); F["abs"]=F["ret1"].abs()/np.exp(F["lv7"])/np.sqrt(24)
    F["vov"]=S(np.sqrt(pk)).rolling(72,min_periods=48).std()/S(np.sqrt(pk)).rolling(72,min_periods=48).mean(); F["volr"]=np.log(ro(vol,24)/ro(vol,24*30)); F["dvol24"]=S(lr).rolling(24,min_periods=20).std()*np.sqrt(24)
    F["cs24"]=S(lr).rolling(24,min_periods=20).std(); F["cs72"]=S(lr).rolling(72,min_periods=60).std(); F["cs168"]=S(lr).rolling(168,min_periods=140).std(); F["cs720"]=S(lr).rolling(720,min_periods=600).std()
    for d in hz: F[f"y{d}"]=.5*np.log(pk.rolling(24*d,min_periods=int(24*d*.95)).mean().shift(-(24*d-1)).clip(lower=1e-9))                          # hours t .. t+24d-1
    idx=o.index[(o.index%(every*H))==0]; X=pd.concat({k:x.loc[idx].stack(future_stack=True) for k,x in F.items()},axis=1).reset_index().rename(columns={"level_1":"coin"}); X=X[X.lv30.notna()]
    for q in ("lv6h","lv1","lv3","lv7","lv30","volr","neg","abs"): X["m_"+q]=X.groupby("t")[q].transform("mean")
    b=X[X.coin=="BTC"].set_index("t"); X["b_lv1"]=X.t.map(b.lv1); X["b_lv7"]=X.t.map(b.lv7); d=v.assign(k=v.t+DAY).set_index("k").dvol; day=X.t//DAY*DAY; X["dv"]=np.log(day.map(d)); X["dv7"]=X.dv-np.log((day-7*DAY).map(d)); X["dvgap"]=X.dv-(X.b_lv7+np.log(100*np.sqrt(8760)))
    wd=((X.t//DAY+3)%7).astype(int); X["wkend"]=(wd>=5)*1.; X["fri"]=(wd==4)*1.; X["sun"]=(wd==6)*1.
    return X.sort_values(["t","coin"]).reset_index(drop=True)
HAR=["lv1","lv7","lv30"]; FULL=["lv6h","lv1","lv3","lv7","lv30","m_lv6h","m_lv1","m_lv3","m_lv7","m_lv30","b_lv1","b_lv7","neg","abs","m_neg","m_abs","vov","volr","m_volr","dv","dv7","dvgap","wkend","fri","sun"]
def walk(X,cols,y,h,start,alpha=30.,step=91,gap=2,years=None):
    """forecast for every row from `start` on; each quarter refit on rows whose outcome ended `gap` days before"""
    out=np.full(len(X),np.nan); t=X.t.values; Z0=X[cols].to_numpy(float); Y=X[y].to_numpy(float)
    for T in range(start,int(t.max())+1,step*DAY):
        te=(t>=T)&(t<T+step*DAY); tr=(t+h*DAY<=T-gap*DAY)&np.isfinite(Y); tr&=(t>=T-years*365*DAY) if years else True
        if tr.sum()<500 or not te.any(): continue
        mu=np.nanmean(Z0[tr],0); sd=np.nanstd(Z0[tr],0); mu=np.nan_to_num(mu); sd=np.where(np.isfinite(sd)&(sd>1e-9),sd,np.inf); f=lambda Z:np.clip(np.nan_to_num((Z-mu)/sd),-5,5)
        A=f(Z0[tr]); my=Y[tr].mean(); w=np.linalg.solve(A.T@A+alpha*np.eye(A.shape[1]),A.T@(Y[tr]-my)); out[te]=f(Z0[te])@w+my
    return out
def boot(day,g,block=10,n=2000,seed=0):
    """day-weighted mean of g, 95% low / high, p(mean<=0); blocks of 10 days"""
    s=pd.Series(g).groupby(np.asarray(day)//DAY//block).agg(["sum","count"]).to_numpy(float); i=np.random.default_rng(seed).integers(0,len(s),(n,len(s))); m=s[i,0].sum(1)/s[i,1].sum(1); return s[:,0].sum()/s[:,1].sum(),np.percentile(m,2.5),np.percentile(m,97.5),(m<=0).mean()
def rel(X):
    """the same readings as changes against the coin's last 7 days, so an old, wilder era does not pull the forecast up"""
    X=X.copy()
    for q in ("lv6h","lv1","lv3","lv30"): X["r_"+q]=X[q]-X.lv7; X["rm_"+q]=X["m_"+q]-X.m_lv7
    X["r_mkt"]=X.m_lv7-X.lv7; X["r_b"]=X.b_lv1-X.b_lv7
    return X
REL=["r_lv6h","r_lv1","r_lv3","r_lv30","rm_lv6h","rm_lv1","rm_lv3","rm_lv30","r_mkt","r_b","neg","abs","m_neg","m_abs","vov","volr","m_volr","dv7","dvgap","wkend","fri","sun"]
def forecast(X,h,start,cols=None,**k):
    X=X.assign(_y=X[f"y{h}"]-X.lv7); return X.lv7.to_numpy()+walk(X,cols or REL,"_y",h,start,**k)
A=3000.                                                                              # frozen after explore: REL, ridge 3000, all past data, refit each quarter
FEE=.0025
def barrier(W,X,side,tgt=.02,hold=48):
    """the Arbiter's own outcome: enter at the open of hour t; stop = 1.25 x daily move (1.5% to 4%), stop first inside an hour; y = target reached first; ret after costs"""
    o,h,l,c=(W[q] for q in "ohlc"); g=o.index.values; ci={k:i for i,k in enumerate(o.columns)}; r=np.searchsorted(g,X.t.values); j=X.coin.map(ci).to_numpy(); O,Hh,L,C=(q.to_numpy() for q in (o,h,l,c)); e=O[r,j]; st=np.clip(1.25*X.dvol24.to_numpy(),.015,.04)
    y=np.zeros(len(X)); ret=np.full(len(X),np.nan); op=np.isfinite(e)&np.isfinite(st)&(r+hold<=len(g)); good=op.copy()
    for k in range(hold):
        q=np.minimum(r+k,len(g)-1); hi,lo=Hh[q,j],L[q,j]; s=op&((lo<=e*(1-st)) if side>0 else (hi>=e*(1+st))); t=op&~s&((hi>=e*(1+tgt)) if side>0 else (lo<=e*(1-tgt))); ret[s]=-st[s]-FEE; ret[t]=tgt-FEE; y[t]=1; op&=~(s|t)
    q=np.minimum(r+hold-1,len(g)-1); ret[op]=side*(C[q,j][op]/e[op]-1)-FEE; good&=np.isfinite(ret); return np.where(good,y,np.nan),ret,st
def odds(X,cols,y,start,step=91,gap=2,C_=.05):
    """walk-forward logistic on the readings, their squares and the products with the stop"""
    from sklearn.linear_model import LogisticRegression as LR
    t=X.t.values; Z=X[cols].to_numpy(float); out=np.full(len(X),np.nan)
    for T in range(start,int(t.max())+1,step*DAY):
        te=(t>=T)&(t<T+step*DAY); tr=(t+2*DAY<=T-gap*DAY)&np.isfinite(y)&np.isfinite(Z).all(1); u=te&np.isfinite(Z).all(1)
        if tr.sum()<3000 or not u.any(): continue
        mu,sd=Z[tr].mean(0),Z[tr].std(0); f=lambda Q:np.clip((Q-mu)/sd,-4,4); g=lambda Q:np.hstack([f(Q),f(Q)**2,f(Q)[:,1:]*f(Q)[:,:1]]); out[u]=LR(C=C_,max_iter=300).fit(g(Z[tr]),y[tr]).predict_proba(g(Z[u]))[:,1]
    return out
def q2(X,W):
    """columns for question 2: what the brain already knows about volatility, and the weather"""
    X=X.assign(stop=np.log(np.clip(1.25*X.dvol24,.015,.04)))
    for a in ("cs24","cs72","cs168","cs720"): X["l_"+a]=np.log(X[a])
    X["l_m24"]=X.groupby("t").l_cs24.transform("mean"); return X
BASE=["stop","l_cs24","l_cs72","l_cs168","l_cs720","l_m24"]
def ll(y,p): p=np.clip(p,1e-3,1-1e-3); return -(y*np.log(p)+(1-y)*np.log(1-p))
def touch_table():
    """chance that a price without direction touches +2% before the stop within 48 hours, by stop and by volatility (simulated once, fat-tailed 1-hour steps with their high and low)"""
    g=np.random.default_rng(0); n=20000; z=g.standard_t(5,(n,48,6))/np.sqrt(5/3)/np.sqrt(6); z=np.clip(z,-6,6); p=np.cumsum(z.reshape(n,288),1); stops=np.linspace(.015,.04,11); sig=np.exp(np.linspace(np.log(.0015),np.log(.04),40)); T=np.zeros((11,40))
    for j,s in enumerate(sig):
        q=p*s; up=np.log(1.02); hit=lambda m:np.where(m.any(1),m.argmax(1),999)
        a=hit(q>=up)
        for i,st in enumerate(stops): T[i,j]=((a<hit(q<=np.log(1-st)))&(a<999)).mean()
    from scipy.interpolate import RegularGridInterpolator as R
    f=R((stops,np.log(sig)),T,bounds_error=False,fill_value=None); return lambda st,ls:np.clip(f(np.column_stack([st,np.clip(ls,np.log(.0015),np.log(.04))])),.01,.99)
lg=lambda p:np.log(p/(1-p))
def book_data(W,end,coins):
    """daily arrays for rm/fluid.book: opens, closes, funding, dollar volume, dollars bought"""
    o,c=W["o"],W["c"]; days=np.arange(o.index[0]//DAY,end//DAY); f=pd.read_parquet(D+"fund1d.parquet"); q=pd.read_parquet(D+"vol1d.parquet"); p=lambda d,k:d.pivot(index="d",columns="coin",values=k).reindex(index=days,columns=coins).to_numpy(float).T
    return days,o.reindex(days*DAY)[coins].to_numpy().T,c.reindex(days*DAY+23*H)[coins].to_numpy().T,p(f,"fr"),np.nan_to_num(p(q,"qv")),np.nan_to_num(p(q,"bq"))
def sized(vol_for_size=None,data=None,ncoins=20):
    """the Arbiter's book (longs + pairs, rm/fluid.py) with another volatility used for position SIZE only; the signals stay the same"""
    import sys; sys.path.insert(0,"../../..") if "../../.." not in sys.path else None
    from rm import fluid as FL
    days,op,cl,fu,dv,bq=data; FL.NCOINS=ncoins
    if vol_for_size is None: return FL.book(cl,fu,dv,bq)[0]
    T,vol,fd=FL.signals(cl,fu); k=np.clip(vol/np.maximum(vol_for_size,.01),.33,3.); k=np.where(np.isfinite(k),k,1.); return FL.book(cl,fu,dv,bq)[0]*k
def account(W_,data,cost=.00125,band=.005):
    days,op,cl,fu,dv,bq=data; n,m=op.shape; ret=np.full((n,m),np.nan); ret[:,:-1]=op[:,1:]/op[:,:-1]-1; W_=np.where(np.isfinite(W_)&np.isfinite(ret),W_,0.); Hh=np.zeros_like(W_)
    for d in range(1,m): Hh[:,d]=np.where((np.abs(W_[:,d]-Hh[:,d-1])>band)|(W_[:,d]==0),W_[:,d],Hh[:,d-1])
    tv=np.abs(np.diff(Hh,axis=1,prepend=0)).sum(0); return np.nansum(Hh*np.nan_to_num(ret),0)-np.nansum(Hh*np.nan_to_num(fu),0)-tv*cost,tv
def describe(r):
    eq=np.cumprod(1+r); dd=(1-eq/np.maximum.accumulate(np.r_[1,eq])[1:]).max(); m=len(r)//30; rv=np.array([r[i*30:(i+1)*30].std() for i in range(m)])*365**.5; return dict(sharpe=r.mean()/r.std()*365**.5,vol=r.std()*365**.5,year=r.mean()*365,fall=dd,wobble=np.std(np.log(rv)),worst=np.sort(r)[:max(1,len(r)//100)].mean())
def session(W,v):
    """entries at 00, 08, 16 UTC with a forecast for exactly the next 8 hours: the daily readings + how lively this time of day usually is (last 28 days, same hours) and the same 8 hours yesterday"""
    X=q2(rel(table(W,v,every=8)),W); pk=np.log(W["h"]/W["l"])**2/(4*np.log(2)); b=pk.rolling(8,min_periods=8).mean(); idx=W["o"].index[W["o"].index%(8*H)==0]; fut=.5*np.log(b.shift(-7).clip(lower=1e-9)).loc[idx]; past=b.shift(1).loc[idx]           # past row t = hours t-8..t-1
    same=.5*np.log(sum(past.shift(3*k-1) for k in range(1,29))/28).clip(lower=-9); yes=.5*np.log(past.shift(2).clip(lower=1e-9)); s=lambda F:F.stack(future_stack=True)
    Q=pd.concat({"yS":s(fut),"same":s(same),"yest":s(yes),"last8":s(.5*np.log(past.clip(lower=1e-9)))},axis=1).reset_index().rename(columns={"level_1":"coin"}); X=X.merge(Q,on=["t","coin"],how="left")
    for q in ("same","yest","last8"): X["s_"+q]=X[q]-X.lv7; X["sm_"+q]=X.groupby("t")["s_"+q].transform("mean")
    X["h8"]=(X.t%DAY==8*H)*1.; X["h16"]=(X.t%DAY==16*H)*1.; X["wk8"]=X.wkend*X.h8; X["wk16"]=X.wkend*X.h16; X["_y"]=X.yS-X.lv7; return X
SREL=REL+["s_same","s_yest","s_last8","sm_same","sm_yest","sm_last8","h8","h16","wk8","wk16"]
def wsession(X,start): return X.lv7.to_numpy()+walk(X,SREL,"_y",1,start,alpha=A)
def lin(X,cols,y,start,step=91,gap=2):
    from sklearn.linear_model import LogisticRegression as LR
    t=X.t.values; Z=X[cols].to_numpy(float); out=np.full(len(X),np.nan); F=np.isfinite(Z).all(1)
    for T in range(start,int(t.max())+1,step*DAY):
        te=(t>=T)&(t<T+step*DAY)&F; tr=(t+2*DAY<=T-gap*DAY)&np.isfinite(y)&F
        if te.any() and tr.sum()>2000: mu,sd=Z[tr].mean(0),Z[tr].std(0)+1e-9; out[te]=LR(C=.01,max_iter=300).fit((Z[tr]-mu)/sd,y[tr]).predict_proba((Z[te]-mu)/sd)[:,1]
    return out
KNOWN8=BASE+["lv6h","lv7","s_same","s_yest","s_last8","h8","h16"]
