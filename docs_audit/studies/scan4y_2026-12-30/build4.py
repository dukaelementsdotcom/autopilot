"""month by month: readings and every possible trade, to disk. python build4.py YYYY-MM ..."""
import json,sys,os,time,warnings; import numpy as np,pandas as pd; from numba import njit,prange; warnings.simplefilter("ignore")
Y4="/home/claude/y4/"; R=Y4+"raw/"; U=json.load(open(Y4+"U.json")); OUT=Y4+"m/"; os.makedirs(OUT,exist_ok=True); H=3600
SHAPES=["1 h","4 h","12 h","24 h","MID","RUNNER","LOCK","TRAIL","ADAPT","gap 1 h","gap 4 h","gap 24 h","gap LOCK"]
@njit
def one(o_,h_,l_,c_,cf,j,i,z,st,tp,hold,arm,first,keep,trail):
    """entry at the open of bar i; stop first inside a bar; the stop moves at the close of a bar. returns the result before costs, funding included, or nan when prices end"""
    e=o_[i,j]
    if not e>0: return np.nan
    lock=-st; armed=False; best=0.; last=e; miss=0
    for k in range(hold):
        q=i+k
        if q>=len(o_): return np.nan
        o,h,l,c=o_[q,j],h_[q,j],l_[q,j],c_[q,j]
        if not c>0:
            miss+=1
            if miss>24: return z*(last/e-1)-z*(cf[q,j]-cf[i,j])                      # the coin stopped trading: out at the last price
            continue
        miss=0; lo,hi=(l/e-1,h/e-1) if z>0 else (1-h/e,1-l/e)
        if lo<=lock+1e-12: g=z*(o/e-1); return min(lock,g)-z*(cf[q,j]-cf[i,j])
        if tp>0 and hi>=tp: return tp-z*(cf[q,j]-cf[i,j])
        best=max(best,hi); last=c
        if arm>0:
            if not armed:
                if best>=arm: armed=True; lock=first
            else: lock=max(lock,keep*best,best-trail)
    return z*(last/e-1)-z*(cf[min(i+hold,len(cf)-1),j]-cf[i,j])
@njit(parallel=True)
def alone(o,h,l,c,cf,rows,vol,sh,out,w):
    k,lo_,hi_,tp,hold,arm,first,keep,trail=sh
    for a in prange(len(rows)):
        i=rows[a]
        for j in range(o.shape[1]):
            sg=vol[a,j]
            if not sg>0: continue
            st=min(max(k*sg,lo_),hi_); ar=arm if arm>=0 else -arm*sg; tr=trail if trail>=0 else -trail*sg; t_=tp if tp>=0 else -tp*sg
            for s in(0,1): out[a,j,w,s]=one(o,h,l,c,cf,j,i,1. if s==0 else -1.,st,t_,int(hold),ar,first,keep,tr)
@njit(parallel=True)
def gaps(o,c,cf,BC,BO,BF,rows,hold,lk,out,w):
    for a in prange(len(rows)):
        i=rows[a]
        for j in range(o.shape[1]):
            e=o[i,j]
            if not e>0: continue
            for s in(0,1):
                z=1. if s==0 else -1.; lock=-.03; armed=False; best=0.; g=0.; ok=True; q=i
                for k in range(hold):
                    q=i+k
                    if q>=len(c): ok=False; break
                    x=c[q,j]
                    if x>0: g=z*((x/e-1)-(np.exp(BC[q]-BO[i])-1))
                    if g<=lock: break
                    best=max(best,g)
                    if lk:
                        if g>=.05: break
                        if not armed:
                            if best>=.012: armed=True; lock=.003
                        else: lock=max(lock,.8*best)
                if ok: out[a,j,w,s]=(g-z*((cf[q,j]-cf[i,j])-(BF[q]-BF[i])))/2
W_=(3.,.008,.03); SPEC=[(*W_,0.,n,0.,0.,-9.,9.) for n in(12,48,144,288)]+[(*W_,.025,576,0.,0.,-9.,9.),(*W_,.05,864,.015,.003,.5,9.),(*W_,.05,864,.012,.003,.8,9.),(*W_,.10,864,-2.,.0015,-9.,-2.),(2.,.005,.03,-5.,288,0.,0.,-9.,9.)]; GAP=[(12,False),(48,False),(288,False),(864,True)]
def month(m,step=3,save=True):
    P=pd.Period(m); cs=U[m]; a,b=(int(pd.Timestamp(P.start_time).timestamp()),int(pd.Timestamp((P+1).start_time).timestamp())); g=np.arange(a-31*86400,b+4*86400,300); D={}; M={}
    for c in cs:
        x=[R+f"k_{c}_{q}.parquet" for q in(P-1,P,P+1)]; x=[pd.read_parquet(f) for f in x if os.path.exists(f)]; D[c]=pd.concat(x).drop_duplicates("t").set_index("t").reindex(g) if x else None
        y=[R+f"m_{c}_{q}.parquet" for q in(P-1,P)]; y=[pd.read_parquet(f) for f in y if os.path.exists(f)]; M[c]=pd.concat(y).drop_duplicates("t",keep="last").sort_values("t") if y else None
    W=lambda k:pd.DataFrame({c:(D[c][k].astype(float) if D[c] is not None else np.nan) for c in cs},index=g); o,h,l,c,v,tb,pr,fr=(W(k) for k in("o","h","l","c","v","tb","pr","fr")); c=c.where(c>0)
    def mt(k,lim=3):                                                                                     # stamped t = known at the end of the bar that starts at t (5 minutes later)
        out={}
        for x in cs:
            q=M[x]
            if q is None: out[x]=pd.Series(np.nan,g); continue
            z=pd.Series(q[k].to_numpy(float),(q.t.to_numpy()+299)//300*300); z=z[~z.index.duplicated(keep="last")]; out[x]=z.where(z>0).reindex(g).ffill(limit=lim)
        return pd.DataFrame(out,index=g)
    ten=cs[:10]; lr=np.log(c); r=lr.diff(); r=r.where(r.abs()<.5); lr=r.fillna(0).cumsum().where(c.notna()); f=(2*tb-v)*c; dv=v*c; n_=len(cs); br=lambda s:pd.DataFrame(np.repeat(np.asarray(s,float)[:,None],n_,1),g,cs); med=lambda n:lr.diff(n).median(axis=1); ro=lambda x,n:x.rolling(n,min_periods=n//2)
    sd=ro(r,288).std(); vol=sd*12**.5; z=lambda x:(x-ro(x,288).mean())/ro(x,288).std(); F={}
    for n,k in((1,"5m"),(3,"15m"),(12,"1h"),(48,"4h"),(288,"24h"),(2016,"7d")): F["move "+k]=lr.diff(n)
    for n,k in((12,"1h"),(48,"4h"),(288,"24h"),(2016,"7d")): F["vs market "+k]=lr.diff(n)-br(med(n))
    F["market 1h"],F["market 24h"]=br(med(12)),br(med(288)); F["BTC 1h"]=br(lr["BTC"].diff(12)) if "BTC" in cs else br(med(12)); F["move 1h in swings"]=lr.diff(12)/vol
    for n,k in((1,"5m"),(6,"30m"),(24,"2h")): F["buyers "+k]=tb.rolling(n).sum()/v.rolling(n).sum()
    F["net buying 1h"]=f.rolling(12).sum()/ro(dv,288).mean(); F["net buying 24h"]=ro(f,288).sum()/ro(dv,288).sum(); F["buying without price 1h"]=z(f.rolling(12).sum())-z(r.rolling(12).sum()); F["volume 15m"]=dv.rolling(3).mean()/ro(dv,288).mean(); F["volume 24h vs month"]=ro(dv,288).mean()/dv.rolling(8064,min_periods=2016).mean(); kl=lambda n:ro(f*r,n).sum()/ro(f**2,n).sum(); F["impact (Kyle) 1h / 24h"]=kl(12)/kl(288)
    oi,tp,ls,tk=(mt(k) for k in("oi","tp","ls","tk"))
    for n,k in((3,"15m"),(12,"1h"),(48,"4h"),(288,"24h")): F["open interest "+k]=np.log(oi/oi.shift(n))
    F["open interest x move 1h"]=F["open interest 1h"]*np.sign(F["move 1h"]); F["crowd long/short"]=np.log(ls); F["crowd 4h"]=np.log(ls/ls.shift(48)); F["crowd vs day"]=z(np.log(ls)); F["big accounts 4h"]=np.log(tp/tp.shift(48)); F["big minus crowd"]=z(np.log(tp))-z(np.log(ls))
    ff=fr.copy(); F["funding last"]=ff.ffill(limit=100).shift(0); F["funding 3 days"]=ff.rolling(864,min_periods=1).sum(); F["premium"]=pr; F["premium vs day"]=pr-ro(pr,288).mean(); F["premium turn 30m"]=pr.rolling(3).mean()-pr.shift(6).rolling(3).mean()
    F["volatility"]=vol; F["volatility 1h / 24h"]=r.rolling(12).std()/sd; F["volatility 24h / week"]=sd/ro(r,2016).std(); r12=lr.diff(12); F["trend quality (Hurst)"]=.5*np.log(ro(r12,288).var()/ro(r,288).var())/np.log(12); hi,lo=ro(h,288).max(),ro(l,288).min(); F["place in day's range"]=(c-lo)/(hi-lo); F["below the 30-day high"]=c/h.rolling(8064,min_periods=2016).max()-1
    names=list(F); rows=np.flatnonzero((g>=a)&(g<b)); rows=rows[(g[rows]//300)%step==0]; X=np.stack([F[k].to_numpy(np.float32)[rows] for k in names],2); X[~np.isfinite(X)]=np.nan; live=(dv.rolling(288).sum()>0).to_numpy()[rows]; X[~live]=np.nan
    CF=np.nan_to_num(fr.to_numpy()).cumsum(0); O,H_,L_,C=(x.to_numpy(float) for x in(o,h,l,c)); V=vol.to_numpy()[rows].copy(); V[~live]=np.nan; Y=np.full((len(rows),n_,len(SHAPES),2),np.nan,np.float32); e=rows+1                       # signal at the close of bar `rows`, entry at the next open
    for w,s in enumerate(SPEC): alone(O,H_,L_,C,CF,e,V,s,Y,w)
    j=[cs.index(x) for x in ten]; lc=np.log(pd.DataFrame(C[:,j]).ffill(limit=24)); lo_=np.log(pd.DataFrame(O[:,j])); bc=lc.diff().mean(axis=1).fillna(0).cumsum().to_numpy(); bo=np.r_[0,bc[:-1]]+np.nan_to_num((lo_-lc.shift(1)).mean(axis=1).to_numpy()); BF=CF[:,j].mean(1)
    for w,(ho,lk) in enumerate(GAP): gaps(O,C,CF,bc,bo,BF,e,ho,lk,Y,len(SPEC)+w)
    Y[~live]=np.nan; cost=np.full(n_,.0019); cost[:10]=.0012; Y[:,:,:len(SPEC)]-=cost[None,:,None,None].astype(np.float32); Y[:,:,len(SPEC):]-=((cost+.0012)/2)[None,:,None,None].astype(np.float32)
    C2=pd.DataFrame(C).ffill(limit=24).to_numpy(); Z=np.full((len(rows),n_,2),np.nan,np.float32)                      # plain moves without any stop, for the ranked books
    for q,k in enumerate((48,288)): x=np.minimum(e+k-1,len(g)-1); Z[:,:,q]=C2[x]/O[e]-1-(CF[x]-CF[e])
    Z[~live]=np.nan
    if save: np.save(OUT+f"Z_{m}.npy",Z); np.save(OUT+f"X_{m}.npy",X); np.save(OUT+f"Y_{m}.npy",Y); np.save(OUT+f"T_{m}.npy",g[rows]+300); json.dump(names,open(OUT+"names.json","w"))
    return names,X,Y,g[rows]+300,live
if __name__=="__main__":
    for m in sys.argv[1:]:
        t=time.time(); n,X,Y,T,live=month(m)
        if m>="2025-11": print(m,"built, nothing shown (Final Exam)",flush=True); continue
        print(m,X.shape,f"live {live.mean():.0%}, positions known {np.isfinite(X[:,:,n.index('open interest 1h')]).mean():.0%}",f"any moment 4 h long {100*np.nanmean(Y[:,:,1,0]):+.2f} short {100*np.nanmean(Y[:,:,1,1]):+.2f} gap {100*np.nanmean(Y[:,:,10,0]):+.2f}",round(time.time()-t),"s",flush=True)
