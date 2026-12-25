"""the version that can run live: volumes Binance spot + Bitget, prices Bitget, hourly; five places of 6% margin x 10 for both legs together; toll as paid"""
from fever_spot import *
LVL,MINV,PL,SH=.57,5.2e6,5,.06
def signals():
    G,a0,v,v7,usd,kor=world(); W,has=spot(G,a0); w=W+v; w7=roll(w,168)/7; lv=(w7>=MINV)&np.isfinite(G["c"])&kor[None]&has[None]; lv&=np.cumsum(np.isfinite(G["c"]),0)>=360; on,z_,s_=fever({"v":w,"live":lv},usd,3,2.5,99.,LVL); b=[str(s) for s in G["names"]].index("BTC"); on[:,b]=False; on[:400]=False; return G,a0,on,z_,lv,b,usd,w
def book(G,a0,on,z_,b,ex=(.15,.08,48),delay=0,cost=.0016,places=PL,share=SH,L=10,skip=None):
    """cost = a round trip of one leg. Returns trades and the equity by hour (closed trades)"""
    o,h,l,c,U=G["o"],G["h"],G["l"],G["c"],np.nan_to_num(G["u"]); i,j=np.nonzero(on); g=np.lexsort((-z_[i,j],i)); i,j=i[g],j[g]; op=[];last={};T_=[];eq=500.;E=[]
    for a,k in zip(i,j):
        e=a+1+delay
        for q in sorted([q for q in op if q[0]<=e]): eq+=q[2]*max(L*q[1],-1); op.remove(q); E.append((q[0],eq))
        if e+ex[2]+1>=len(o) or a<last.get(k,-9)+24 or any(q[3]==k for q in op) or len(op)>=places or not o[e,k]>0: continue
        p=o[e,k]; r=None; f=0.
        for t in range(e,e+ex[2]):
            if t>e: f+=U[t,k]-U[t,b]                       # the short receives the coin's toll, the long pays Bitcoin's
            if not h[t,k]>0: continue
            if h[t,k]>=p*(1+ex[1]): r=-max(ex[1],o[t,k]/p-1); break
            if l[t,k]<=p*(1-ex[0]): r=ex[0]; break
        n=t-e+1
        if r is None: r=1-c[t,k]/p if c[t,k]>0 else 0.
        x=e+n; bt=o[min(x,len(o)-1),b]/o[e,b]-1; y=(r+bt+f)/2-cost; op.append((x,y,eq*share,k)); last[k]=a; T_.append((e+a0,y,n,k,r,bt,f))
    for q in sorted(op): eq+=q[2]*max(L*q[1],-1); E.append((q[0],eq))
    return np.array(T_),E
def tell(tag,T_,E,lo,hi,e0=500.):
    q=(T_[:,0]*H+T0>=ts(lo))&(T_[:,0]*H+T0<ts(hi)); y=T_[q,1]; t=T_[q,0]; w=pd.Series(y).groupby(t//168).sum(); s=[500.]; [s.append(s[-1]*(1+.6*x)) for x in y]; s=np.array(s); mo=pd.Series(np.log1p(.6*y)).groupby(t//720).sum(); print(f"{tag:34s} {lo[:4]}-{hi[:7]} n {q.sum():4d} days {len(np.unique(t//24)):3d} of {(ts(hi)-ts(lo))//86400} per dollar {100*y.mean():+.3f}% won {100*(y>0).mean():.0f}% weekly t {w.mean()/w.std()*len(w)**.5:+.2f} | $500 -> ${s[-1]:,.0f} fall {100*(1-(s/np.maximum.accumulate(s)).min()):.0f}% months up {100*(mo>0).mean():.0f}%",flush=True)
if __name__=="__main__":
    G,a0,on,z_,lv,b,usd,w=signals(); PR=(("2022-01-20","2025-01-01"),("2025-01-01","2026-12-22"))
    for tag,kw in (("as it would run",{}),("one hour late",dict(delay=1)),("two hours late",dict(delay=2)),("double costs",dict(cost=.0032)),("10/8/24",dict(ex=(.10,.08,24))),("three places of 10%",dict(places=3,share=.10)),("no Bitcoin leg*",None)):
        if kw is None: continue
        T_,E=book(G,a0,on,z_,b,**kw)
        for p in PR: tell(tag,T_,E,*p)
    T_,E=book(G,a0,on,z_,b); print("by year per dollar %",{int(y):round(100*T_[yr(T_)==y,1].mean(),3) for y in np.unique(yr(T_))}); print("halves 2025-26",[round(100*T_[(T_[:,0]*H+T0>=ts(a))&(T_[:,0]*H+T0<ts(c)),1].mean(),3) for a,c in(("2025-01-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01","2026-07-01"),("2026-07-01","2026-12-22"))]); q=T_[:,0]*H+T0>=ts("2025-01-01"); y=np.sort(T_[q,1]); print("2025-26 without the best 10 / 30 trades %",round(100*y[:-10].mean(),3),round(100*y[:-30].mean(),3),"legs: short",round(100*T_[q,4].mean(),2),"bitcoin",round(100*T_[q,5].mean(),2),"toll",round(100*T_[q,6].mean(),2)); np.save("/home/claude/inv/fever_live.npy",T_)
    # placebo: the same number of random coins of the list at the same hours
    rng=np.random.default_rng(3); R=[]
    for k in range(20):
        o2=np.zeros_like(on)
        for a in np.unique(np.nonzero(on)[0]): J=np.flatnonzero(lv[a]); J=J[J!=b]; o2[a,rng.choice(J,min(on[a].sum(),len(J)),replace=False)]=True
        X_,_=book(G,a0,o2,rng.random(z_.shape),b); R.append([100*X_[(X_[:,0]*H+T0<ts("2025-01-01")),1].mean(),100*X_[(X_[:,0]*H+T0>=ts("2025-01-01")),1].mean()])
    R=np.array(R); print("20 times random coins at the same hours: before 2025 mean",R[:,0].mean().round(3),"best",R[:,0].max().round(3),"| 2025-26 mean",R[:,1].mean().round(3),"best",R[:,1].max().round(3))
