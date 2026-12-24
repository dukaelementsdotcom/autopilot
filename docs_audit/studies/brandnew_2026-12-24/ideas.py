from base import *
def oi(X):
    c=f"{F}/brand_oi.npy"
    if os.path.exists(c): return np.load(c)
    O=np.full(X["c"].shape,np.nan,"float32")
    for j,s in enumerate(X["names"]):
        f=f"/home/claude/arb/raw/{s}_m.parquet"
        if os.path.exists(f): d=pd.read_parquet(f,columns=["t","oi"]); i=((d.t.values-T0)//H).astype(int); q=(i>=0)&(i<N)&(d.oi.values>0); O[i[q],j]=d.oi.values[q]
    O=pd.DataFrame(O).ffill(limit=3).values/X["c"]; np.save(c,O); return O        # open contracts (coins), known at the close of the hour
def shift(a,k): b=np.full(a.shape,np.nan,"float32"); (b.__setitem__(slice(k,None),a[:-k]) if k>0 else b.__setitem__(slice(None,k),a[-k:])); return b
def events(M,side,W): i,j=np.nonzero(M); return i,j,side[i,j] if isinstance(side,np.ndarray) else np.full(len(i),side),W[i,j]
def join(*S): return tuple(np.concatenate([s[k] for s in S]) for k in range(4))
def mirror(X,h=4,top=10,gain=.03):
    lc=np.log(X["c"]); now=lc-shift(lc,24); then=lc-shift(lc,24-h); lv=X["live"]; a=np.where(lv,now,np.nan); b=np.where(lv,then,np.nan); out=[]        # change shown now, and h hours from now if the price stands still
    for s in(1,-1):
        A=pd.DataFrame(-s*a).rank(axis=1).values; B=pd.DataFrame(-s*b).rank(axis=1).values; M=(A>top)&(B<=top)&(s*(b-a)>=gain)&(s*b>0); out.append(events(M,s,np.nan_to_num(s*(b-a))))
    return join(*out)
def migration(X,O,step=8,days=90,k=2,tmin=0.):
    """map: price of every coin in the next `step` hours (against the average coin), weighted by the dollars that left coin A"""
    n=N//step; g=np.arange(n)*step+step-1; lc=np.log(X["c"][g]); lo=np.log(O[g]); lv=X["live"][g]; usd=O[g]*X["c"][g]; d=np.full(lo.shape,np.nan); d[1:]=lo[1:]-lo[:-1]; out_=np.nan_to_num(np.where(lv,np.clip(-d,0,.5)*usd,0)); out_/=np.maximum(out_.sum(1,keepdims=True),1); r=np.full(lc.shape,np.nan); r[1:]=lc[1:]-lc[:-1]; r=np.where(lv,r,np.nan); r=r-np.nanmean(r,1,keepdims=True); r=np.clip(r,-.15,.15); W=days*24//step; ev=[]
    for t in range(W+2,n):
        J=np.flatnonzero(lv[t]); 
        if len(J)<20: continue
        A=out_[t-W-1:t-1][:,J]; R=r[t-W:t][:,J]; ok=np.isfinite(R); R0=np.where(ok,R,0); mu=R0.sum(0)/np.maximum(ok.sum(0),1); R0=np.where(ok,R-mu,0); A0=A-A.mean(0); C=A0.T@R0; se=np.sqrt((A0**2).T@(R0**2))+1e-12; Z=C/se; np.fill_diagonal(Z,0); a=out_[t][J]-A.mean(0); sc=a@Z/(np.sqrt((a**2).sum())+1e-12)/1.; o=np.argsort(-np.abs(sc))[:k]
        for q in o:
            if abs(sc[q])>=tmin: ev.append((g[t],J[q],np.sign(sc[q]),abs(sc[q])))
    return tuple(np.array(ev).T)
def loop(X,O,n=24,pc=.95,mode="engine"):
    lc=np.log(X["c"]).astype(float); lo=np.log(O).astype(float); dx=np.zeros_like(lc); dy=np.zeros_like(lc); dx[1:]=np.diff(lc,axis=0); dy[1:]=np.diff(lo,axis=0); bad=~np.isfinite(dx)|~np.isfinite(dy); dx[bad]=0; dy[bad]=0; dy=np.clip(dy,-.2,.2); sx=np.sqrt(roll(dx**2,168)/168)+1e-9; sy=np.sqrt(roll(dy**2,168)/168)+1e-9; x=np.cumsum(dx,0); y=np.cumsum(dy,0)
    s1=roll(x*dy-y*dx,n)/2; x0,y0=shift(x.astype("float64"),n),shift(y.astype("float64"),n); X_,Y_=roll(dx,n),roll(dy,n); A=(s1-(x0*Y_-y0*X_)/2)/(sx*sy*n); mv=X_/(sx*n**.5); mo=Y_/(sy*n**.5); lead=-A*np.sign(mv)*np.sign(mo); lv=X["live"]&np.isfinite(lead)&(roll(bad.astype(float),n)==0); big=lv&(abs(mv)>=1)&(mo>=1)              # price moved and money came in; lead > 0: money first
    out=[]; lo_=np.full(N,np.nan); hi_=np.full(N,np.nan)
    for d in range(60,N//24):
        v=lead[(d-60)*24:d*24][big[(d-60)*24:d*24]]
        if len(v)>300: lo_[d*24:d*24+24],hi_[d*24:d*24+24]=np.percentile(v,(100-100*pc,100*pc))
    if mode in("engine","both"): out.append(events(big&(lead>=hi_[:,None]),np.sign(mv),np.nan_to_num(lead)))
    if mode in("brake","both"): out.append(events(big&(lead<=lo_[:,None]),-np.sign(mv),np.nan_to_num(-lead)))
    return join(*out)
@njit
def _outbreak(n,lc,lv,start,mv,seen):
    """walk each coin: outbreak starts when trades reach `start` x normal; population = median excess of its last 5 finished outbreaks"""
    out=[]
    for j in range(n.shape[1]):
        past=np.full(5,np.nan); m=0; on=False; cum=0.; p0=0.; R=0.; fired=False; prev=0.; top=0.
        for t in range(2,n.shape[0]):
            x=n[t,j]
            if not x==x: on=False; continue
            if not on:
                if x>=start and n[t-1,j]<start: on=True; cum=x-1; p0=lc[t-1,j]; R=x/max(n[t-1,j],.5); fired=False; prev=x; top=x; t0=t
                continue
            cum+=max(x-1,0); 
            if t-t0<=2: R=max(R,x/max(prev,.5))
            top=max(top,x); d=lc[t,j]-p0
            if not fired and lv[t,j] and abs(d)>=mv and m>=3:
                K=np.nanmedian(past); go=(cum>=K*(1-1/max(R,1.05))) if not seen else (x<=.6*top)
                if go: out.append((float(t),float(j),-1. if d>0 else 1.,abs(d))); fired=True
            prev=x
            if x<1.5 or t-t0>72: past[m%5]=cum; m+=1; on=False
    return out
def outbreak(X,start=4.,mv=.05,seen=False):
    n=X["n"].astype(float); b=pd.DataFrame(n).rolling(168,min_periods=72).median().shift(1).values; e=_outbreak(n/np.where(b>0,b,np.nan),np.log(X["c"]).astype(float),X["live"],start,mv,seen); return tuple(np.array(e).T)
def painted(X,n=12,act=2.,z=-1.5,mode="short"):
    v,k=X["v"].astype(float),X["n"].astype(float); la=np.log(np.where(k>0,v/np.maximum(k,1),np.nan)); m1=pd.DataFrame(la).rolling(n,min_periods=n).std().values; ln=np.log(m1+1e-6); D=pd.DataFrame(ln); mu=D.rolling(720,min_periods=240).mean().shift(n).values; sd=D.rolling(720,min_periods=240).std().shift(n).values; Z=(ln-mu)/sd; a=roll(k,n)/n; b=pd.DataFrame(k).rolling(720,min_periods=240).median().shift(n).values; on=X["live"]&(a>=act*b)&(Z<=z); lc=np.log(X["c"])
    if mode=="short": return events(on,-1,np.nan_to_num(-Z))
    r=lc-shift(lc,1); s=np.sqrt(roll(np.nan_to_num(r)**2,168)/168); M=np.zeros_like(on); M[1:]=on[:-1]; M&=(abs(r)>=1.5*s)&X["live"]; sg=np.sign(r); return events(M,sg if mode=="follow" else -sg,np.nan_to_num(abs(r)/s))
