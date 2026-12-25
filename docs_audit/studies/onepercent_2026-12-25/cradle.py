"""who holds a newborn 24 hours after its birth. Before 2025"""
import sys; sys.path.insert(0,"../night2_2026-12-25"); from getme import *; import birth as BB; from look2 import fifths
ds=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%d")
def reads(b):
    t=int(b[0]//H*H)+24*H; P=[f"{D}{b[1]}_{ds(t-60-k)}.npy" for k in(86400,0)]; a=[np.load(p) for p in P if os.path.exists(p)]; a=np.vstack(a) if a else np.zeros((0,7)); a=a[a[:,0]<=t-300]; K=b[2]; v=np.nansum(K[:24,4]); base=[K[23,3]/K[0,0]-1,K[23,3]/np.nanmax(K[:24,1])-1,K[23,3]/K[17,3]-1,np.nansum(K[18:24,4])/max(v,1),np.log(max(v,1)),np.nansum(K[:24,5])/max(v,1),b[3][:24].sum()]
    if len(a)<30 or t-a[:,0].max()>7200: return base+[np.nan]*4
    a=a[np.argsort(a[:,0])]; z=a[-1]; return base+[np.log(z[5]),np.log(z[3]),np.log(z[4]),z[2]/max(v,1)]
if __name__=="__main__":
    B=[b for b in BB.born() if not b[4] and len(b[2])>30]; J=[(b[1],ds(b[0]//H*H+24*H-60-k)) for b in B for k in(0,86400)]
    with ThreadPoolExecutor(32) as p: print("failed",sum(p.map(one,J)))
    B=[b for b in B if b[0]<CUT]; Z=pd.DataFrame([reads(b) for b in B],columns="day1 fromhigh last6 late vol take toll crowd topacc big oi_vol".split()); t=np.array([b[0]+24*H for b in B])
    for ex in((.15,.05,72),(.10,.05,48),(.15,.08,72)):
        r=np.array([(BB.short(b[2],b[3],24,*ex) or (np.nan,))[0] for b in B]); tw=lambda x,y:(lambda q,w:(100*x[q].mean(),w.mean()/w.std()*len(w)**.5))(np.isfinite(x),pd.Series(x[np.isfinite(x)]).groupby(y[np.isfinite(x)]//604800).sum()); print("==",ex,"all %+.2f(%+.1f)"%tw(r,t))
        for f in Z:
            x=Z[f].values; k=np.isfinite(x); u=np.nanpercentile(x,[33,67]); print(f"  {f:9s} n {k.sum():3d} cuts {u.round(3)} thirds "+" ".join("%+.2f(%+.1f)"%tw(r[g],t[g]) for g in (k&(x<=u[0]),k&(x>u[0])&(x<=u[1]),k&(x>u[1]))))
