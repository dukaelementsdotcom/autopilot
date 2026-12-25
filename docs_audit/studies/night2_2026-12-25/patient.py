from field2 import *; from numba import njit
def day3(t,j):
    """four days of minutes"""
    s=str(X["names"][j])+"USDT"; d0=dt.datetime.fromtimestamp(t-7200,dt.timezone.utc).date(); return np.vstack([day(s,(d0+dt.timedelta(k)).isoformat()) for k in range(4)])
@njit
def enter(b,i,d,W):
    """limit sell d above the open of minute i; returns (minute, price, limit?)"""
    L=b[i,1]*(1+d)
    for k in range(i,min(i+W,len(b)-1)):
        if b[k,2]>=L*1.0002: return k,max(L,b[k,1] if k>i else L),1
    return -1,0.,0
@njit
def leave(b,i,p,tp,sl,H_):
    for k in range(i+1,min(i+H_,len(b)-61)):
        if b[k,2]>=p*(1+sl): return k,max(p*(1+sl),b[k,1]),2
        if b[k,3]<=p*(1-tp)*.9998: return k,p*(1-tp),0
    k=min(i+H_,len(b)-62); L=b[k,1]                                       # buy back with a limit at the price of the moment, up to an hour, then the market
    for m in range(k,k+60):
        if b[m,2]>=p*(1+sl): return m,max(p*(1+sl),b[m,1]),2
        if m>k and b[m,3]<=L*.9998: return m,L,0
    return k+60,b[k+60,1],1
def trade(b,bt,f,fb,t0,d,W,give_up,tp=.15,sl=.08,H_=2880):
    i=np.searchsorted(b[:,0],t0)
    if i>=len(b)-H_//2 or b[i,0]-t0>300: return None
    if d is None: k,p,lim=i,b[i,1]*(1-.0005),0; ein=.0005
    else:
        k,p,lim=enter(b,i,d,W); ein=.0002
        if k<0:
            if give_up: return None
            k=min(i+W,len(b)-1); p=b[k,1]*(1-.0005); ein=.0005
    m,q,how=leave(b,k,p,tp,sl,H_); q=q*(1+.0005) if how else q; eout=.0005 if how else .0002; a,z_=b[k,0],b[m,0]; fu=f[(f[:,0]>a)&(f[:,0]<=z_),1].sum(); fbx=fb[(fb[:,0]>a)&(fb[:,0]<=z_),1].sum(); x,y=np.searchsorted(bt[:,0],a),min(np.searchsorted(bt[:,0],z_),len(bt)-1)
    if x>=len(bt): return None
    return (a,(z_-a)/3600,(1-q/p-ein-eout+fu+bt[y,1]/bt[x,1]-1-.0006-fbx)/2,lim)
def say(tag,R,nd,all_n):
    t=np.array([x[0] for x in R]); r=np.array([x[2] for x in R]); w=pd.Series(r).groupby((t//604800).astype(int)).sum(); a=curve(sorted([(x[0],x[1],x[2]) for x in R],key=lambda x:x[0]),5,.06); y=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([y.year,(y.month>6).astype(int)]).mean(); print(f"{tag:36s} n {len(R):4d} ({100*len(R)/all_n:.0f}% taken, {100*np.mean([x[3] for x in R]):.0f}% by limit) days {len(np.unique(t//86400)):3d}/{nd} per dollar {100*r.mean():+.3f}% won {100*(r>0).mean():.0f}% t {w.mean()/w.std()*len(w)**.5:+.2f} | $500 -> ${a[0]:,.0f} fall {100*a[1]:.0f}% | half-years {[round(100*v,2) for v in hy]}",flush=True)
if __name__=="__main__":
    full=[str(x) for x in X["names"]]; bi=full.index("BTC"); fb=funding(bi)
    for per,(A,B) in {"before 2025 (choose)":("2022-01-15","2025-01-01"),"2025-26 (information)":("2025-01-01","2026-12-01")}.items():
        P_=[p for p in prices(per,A,B) if p["kind"]=="fever"]; nd=(ts(B)-ts(A))//86400
        with ThreadPoolExecutor(12) as pool: list(pool.map(lambda p:(day3(p["t"],p["j"]),day3(p["t"],bi)) and 0,P_))
        FU={j:funding(j) for j in {p["j"] for p in P_}}; print("==",per,len(P_),flush=True); S={}
        for p in P_:
            b,bt=day3(p["t"],p["j"]),day3(p["t"],bi)
            if len(b)<4000 or len(bt)<4000: continue
            for d,W,g in ((None,0,0),(0.,60,0),(.002,60,0),(.002,180,0),(.005,60,0),(.005,180,0),(.01,180,0),(.002,180,1),(.005,180,1),(.01,180,1),(.02,180,1)):
                x=trade(b,bt,FU[p["j"]],fb,p["t"],d,W,g)
                if x: S.setdefault((d,W,g),[]).append(x)
        n=len(S[(None,0,0)])
        for k,R in S.items(): say("at the market, 0.05% slippage" if k[0] is None else f"limit +{100*k[0]:g}%, {k[1]} min, {'else skip' if k[2] else 'else market'}",R,nd,n)
