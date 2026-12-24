"""THE CONDUCTOR: readings every 30 minutes for every coin, one learner. Everything at row e uses bars < e; entry = open of bar e"""
from lines2 import *
import lightgbm as lgb, time
def roll(x,n):
    c=np.cumsum(np.nan_to_num(np.vstack([np.zeros((1,x.shape[1])),x]).astype("float64")),0); r=np.full(x.shape,np.nan); r[n-1:]=c[n:]-c[:-n]; return r
@njit
def sess(o,h,l,c,v,M,SB):
    N,J=c.shape; F=np.full((5,N,J),np.nan,np.float32)           # position in breaths, highest, lowest, bars since the extreme, against the previous session's average price
    for k in range(J):
        pv=np.nan
        for d in range(N//288):
            for s in range(4):
                a=d*288+SB[s]; b=d*288+SB[s+1]; p=o[a,k]; E=M[a,k]; up=dn=0.; at=a; pq=0.; q=0.
                for t in range(a,b):
                    if h[t,k]>0 and p>0:
                        if h[t,k]/p-1>up: up=h[t,k]/p-1; at=t
                        if 1-l[t,k]/p>dn: dn=1-l[t,k]/p; at=t
                        pq+=c[t,k]*v[t,k]; q+=v[t,k]
                        if E>0: F[0,t,k]=(c[t,k]/p-1)/E; F[1,t,k]=up/E; F[2,t,k]=dn/E
                        F[3,t,k]=t-at
                        if pv>0: F[4,t,k]=c[t,k]/pv-1
                if q>0: pv=pq/q
    return F
@njit
def trapped(c,v,tb,oi,win=864):
    """trapped buyers 0-2% above and trapped sellers 0-2% below the price, as a share of all positions opened in 3 days; every 6th bar"""
    N,J=c.shape; R=np.full((2,N,J),np.nan,np.float32); G=.0025
    for k in range(J):
        f=c[:,k]; first=0.
        for t in range(N):
            if f[t]>0: first=f[t]; break
        if first<=0: continue
        B=np.zeros((2,4000)); at=np.zeros(N,np.int64); am=np.zeros(N); sd=np.zeros(N,np.int64); tot=0.
        for t in range(1,N):
            if t>=win and am[t-win]>0: B[sd[t-win],at[t-win]]-=am[t-win]; tot-=am[t-win]
            if f[t]>0 and oi[t,k]>0 and oi[t-1,k]>0 and v[t,k]>0:
                a=oi[t,k]-oi[t-1,k]
                if a>0 and a<.05*oi[t,k]: b=min(max(int(np.log(f[t]/first)/G)+2000,1),3998); at[t]=b; am[t]=a; sd[t]=0 if tb[t,k]>.5*v[t,k] else 1; B[sd[t],b]+=a; tot+=a
            if t%6==5 and tot>0 and f[t]>0:
                p=min(max(int(np.log(f[t]/first)/G)+2000,10),3988); R[0,t,k]=B[0,p+1:p+9].sum()/tot; R[1,t,k]=B[1,p-8:p].sum()/tot
    return R
def table(X,lo,step=6):
    """rows on a 30-minute grid -> features, names, (e, coin)"""
    o,h,l,c,v,tb,oi=[X[k] for k in("o","h","l","c","v","tb","oi")]; N,J=c.shape; g=np.arange(lo//step*step,N-1,step); i=g-1; lv=X["live"][i]; A={}
    lc=np.log(c); btc=X["names"].index("BTCUSDT"); r1=np.vstack([np.zeros((1,J)),np.diff(lc,axis=0)]); vol=np.sqrt(roll(r1**2,2016)[i]/2016); med=lambda x:np.nanmedian(np.where(lv,x,np.nan),1)[:,None]*np.ones((1,J))
    for n,nm in((3,"15m"),(12,"1h"),(48,"4h"),(288,"24h"),(864,"3d")):
        x=lc[i]-lc[i-n]; m=med(x); A["ret_"+nm]=x/(vol*n**.5); A["own_"+nm]=(x-m)/(vol*n**.5)
        if n<=288: A["mkt_"+nm]=m; A["btc_"+nm]=x[:,[btc]]*np.ones((1,J))
    A["vol"]=vol; v24=np.sqrt(roll(r1**2,288)[i]/288); A["volup"]=v24/vol; A["mvolup"]=med(v24/vol)
    for n,nm in((3,"15m"),(12,"1h"),(48,"4h"),(288,"24h")):
        q=roll(tb,n)[i]/(roll(v,n)[i]+1); A["buy_"+nm]=q; A["obuy_"+nm]=q-med(q)
    vh=roll(v,6)[i]; hab=np.nanmean([np.where(i[:,None]-288*k>=0,roll_v6[np.maximum(i-288*k,0)],np.nan) for k in range(1,8)],0) if (roll_v6:=roll(v,6)) is not None else None; A["busy"]=np.log((vh+1)/(hab+1)); A["mbusy"]=med(A["busy"])
    lo_=np.log(oi)
    for n,nm in((3,"15m"),(12,"1h"),(48,"4h"),(288,"24h")): A["oi_"+nm]=lo_[i]-lo_[i-n]
    A["moi_1h"]=med(A["oi_1h"]); A["moi_4h"]=med(A["oi_4h"]); de=X["b2"]+X["a2"]; ex=(lo_-np.log(de)).astype("float64"); n=4032; ok=np.isfinite(ex); s0=roll(np.where(ok,1.,0),n); s1=roll(np.where(ok,ex,0),n); s2=roll(np.where(ok,ex**2,0),n); mu=s1/s0; sd=np.sqrt(np.maximum(s2/s0-mu**2,1e-9)); A["narrow"]=(ex[i]-mu[i])/sd[i]; A["mnarrow"]=med(A["narrow"]); A["lean2"]=np.log(X["b2"][i]/X["a2"][i]); A["lean2_1h"]=A["lean2"]-np.log(X["b2"][i-12]/X["a2"][i-12])
    d=np.vstack([np.zeros((1,J)),np.diff(oi,axis=0)]); d=np.where(np.isfinite(d)&(d>0),d,0).astype("float64"); a3=roll(d,864)[i]; ent=roll(d*np.nan_to_num(c),864)[i]/(a3+1e-9); A["lose"]=np.clip((lc[i]-np.log(ent))/(vol*288**.5),-3,3); A["door"]=A["lose"]*np.maximum(A["narrow"],0); A["fresh"]=a3/oi[i]
    M=expected(o,h,l,np.array(SS)); F=sess(o,h,l,c,v,M,np.array(SS)); 
    for q,nm in enumerate(("breath","brup","brdn","since","inherit")): A[nm]=F[q][i]
    A["inherit"]=A["inherit"]/(vol*288**.5); b=np.where(lv,A["breath"],np.nan); nl=np.maximum(np.isfinite(b).sum(1),1)[:,None]*np.ones((1,J)); A["crowdup"]=(b>=1.5).sum(1)[:,None]/nl; A["crowddn"]=(b<=-1.5).sum(1)[:,None]/nl
    R=trapped(c,v,tb,oi); A["trapup"]=R[0][i]; A["trapdn"]=R[1][i]
    from numpy.lib.stride_tricks import sliding_window_view as sw
    for n,nm in((288,"1d"),(864,"3d")): 
        hh=np.stack([np.nanmax(h[x-n+1:x+1:1],0) for x in i]); ll=np.stack([np.nanmin(l[x-n+1:x+1],0) for x in i]); A["hi_"+nm]=np.log(hh/c[i])/(vol*n**.5); A["lo_"+nm]=np.log(c[i]/ll)/(vol*n**.5)
    A["tod"]=((g%288)/12)[:,None]*np.ones((1,J)); A["dow"]=((g//288+3)%7)[:,None]*np.ones((1,J)); nm=list(A); e=np.repeat(g[:,None],J,1); k=np.repeat(np.arange(J)[None],len(g),0); q=lv.copy(); q[:,btc]&=True
    Y=np.empty((q.sum(),len(nm)),"float32")
    for z,x in enumerate(nm): Y[:,z]=A[x][q]; A[x]=None
    return Y,nm,e[q],k[q]
def outcomes(X,e,j,T,S,lim):
    one=np.ones(len(e),np.int64); L=play(e,j,one,X["o"],X["h"],X["l"],X["c"],T,S,lim)[0]; s=play(e,j,-one,X["o"],X["h"],X["l"],X["c"],T,S,lim)[0]; return L,s
P=dict(objective="regression",learning_rate=.03,num_leaves=31,min_data_in_leaf=3000,feature_fraction=.5,bagging_fraction=.5,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=2,seed=7)
def fit(Y,y,n=300): q=np.isfinite(y); lim=np.nanpercentile(np.abs(y[q]),99.5); return lgb.train(P,lgb.Dataset(Y[q],np.clip(y[q],-lim,lim)),n)
def picks(e,j,s,sc,per_day,gap=96):
    """the strongest calls as they come: a call is taken when its score beats the bar; the bar is what gave `per_day` calls a day over the 60 days before. one coin at most once per 8 h"""
    o=np.lexsort((-sc,e)); last={}; out=[]
    return o
