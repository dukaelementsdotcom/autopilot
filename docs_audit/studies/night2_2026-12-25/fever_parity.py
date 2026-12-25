"""the live lane's own code (rm/fever.py) on the past: (1) its reading against the study's on hundreds of hours, (2) every order and trade through its own functions, (3) one account under the live rules"""
from patient import *; from fever import fever_data,fever as fv; sys.path.insert(0,"/home/claude/autopilot"); from rm import fever as FV
full=[str(x) for x in X["names"]]; bi=full.index("BTC"); fb=funding(bi)
def base(s): return s[7:] if s.startswith("1000000") else s[4:] if s.startswith("1000") else s
def one(A,B,late=300,hours=260):
    X2,usd,d,i0=fever_data(A,B); on,z,sh=fv(X2,usd,3,2.5,99.,.15); sub=[str(x) for x in X2["names"]]; n=len(X2["v"]); C0,V0=[a[i0:i0+n][:,[full.index(s) for s in sub]] for a in krw(X)]; age=np.cumsum(np.isfinite(X["c"]),0)[i0:i0+n]; jm=[full.index(s) for s in sub]; lo,hi=(ts(A)-T0)//H-i0,(ts(B)-T0)//H-30-i0
    def live(i):
        """what the feed and Upbit would have answered at the end of hour i"""
        P,K={},{}; hour=(i+i0+1)*H+T0; g=range(i-189,i+1)
        for j,s in enumerate(sub):
            if not np.isfinite(X2["c"][i,j]) or np.nansum(X2["v"][i-167:i+1,j])/7<2e7: continue
            f=float(s[:len(s)-len(base(s))] or 1); P[base(s)]={"s":s,"n":int(min(age[i,jm[j]],373)),"k":[[(a+i0)*H+T0,float(X2["c"][a,j]),float(X2["v"][a,j])] for a in g if np.isfinite(X2["c"][a,j])]}
            K[base(s)]={(a+i0)*H+T0:(float(C0[a,j])/f,float(V0[a,j])) for a in g if np.isfinite(C0[a,j])}
        return FV.reading(P,K,hour)
    rng=np.random.default_rng(3); hot=np.unique(np.nonzero(on[lo:hi])[0]+lo); pick=np.r_[rng.choice(hot,hours//2,replace=False),rng.integers(lo,hi,hours//2)]; same=miss=extra=0; dz=[]
    for i in pick:
        R=live(int(i)); L={x[3] for x in R if x[4]}; S_={base(sub[j]) for j in np.flatnonzero(on[i])}; same+=len(L&S_); miss+=len(S_-L); extra+=len(L-S_); zz={x[3]:x[0] for x in R}; dz+=[abs(zz[c]-z[i,sub.index(next(s for s in sub if base(s)==c))]) for c in L&S_]
    print(f"== {A[:4]} on: readings of {len(pick)} hours: same fevers {same}, only study {miss}, only live code {extra}, middle difference in z {np.median(dz):.4f}",flush=True)
    # signals under the live rules: three strongest of an hour, a coin once in 24 hours
    E=[];last={}
    for i in range(lo,hi):
        for j in sorted(np.flatnonzero(on[i]),key=lambda j:-z[i,j])[:3]:
            h=(i+i0+1)*H+T0
            if h-last.get(j,0)>=86400: last[j]=h; E.append((h,jm[j],float(z[i,j])))
    with ThreadPoolExecutor(12) as pool: list(pool.map(lambda e:(day3(e[0]+late,e[1]),day3(e[0]+late,bi)) and 0,E))
    FU={j:funding(j) for j in {e[1] for e in E}}; out=[]; nob=0; old=[]
    for h,j,zz in E:
        b,bt=day3(h+late,j),day3(h+late,bi)
        if len(b)<4000 or len(bt)<4000: continue
        nm=full[j]; tb={"BTC":bt,nm:b}; bars=lambda n,g,a,q:[[int(r[0]),*map(float,r[1:5])] for r in tb[n][np.searchsorted(tb[n][:,0],a):np.searchsorted(tb[n][:,0],q)]]; fund=lambda n,a,q:float((lambda f:f[(f[:,0]>a)&(f[:,0]<=q),1].sum())(fb if n=="BTC" else FU[j]))
        S=FV.fresh(h); S["orders"]=[{"c":nm,"u":nm,"hour":h,"at":h+late,"seen":h+late,"z":zz,"share":.2}]; Q={nm:(1.,1.,0.,1e9,0.),"BTC":(1.,1.,0.,1e9,0.)}
        FV.rest(S,h+late+4*H,bars,{}); FV.follow(S,Q,h+late+55*H,bars,fund,{}); x=trade(b,bt,FU[j],fb,h+late,.002,180,1); 
        if S["closed"]:
            c=S["closed"][0]; out.append((c["at"],(c["exit"]-c["at"])/3600,c["r"],c["how"])); 
            if x: old.append((c["r"],x[2]))
        else: nob+=S["nobody"]
    o=np.array(old); r=np.array([x[2] for x in out]); nd=(ts(B)-ts(A))/86400; print(f"   signals {len(E)}, nobody came {nob}, trades {len(out)}; per dollar live code {100*r.mean():+.3f}% | study {100*o[:,1].mean():+.3f}% correlation {np.corrcoef(o.T)[0,1]:.4f}, difference explained by dearer fees {100*(o[:,1]-o[:,0]).mean():.3f}%",flush=True)
    w=pd.Series(r).groupby((np.array([x[0] for x in out])//604800).astype(int)).sum(); out.sort(); eq=500.;op=[];tk=[]
    for x in out:
        for q in sorted([q for q in op if q[0]<=x[0]]): eq+=q[1]; op.remove(q)
        if len(op)<5: tk.append(x); op.append((x[0]+x[1]*3600,eq*.06*max(10*x[2],-1)))
    for q in op: eq+=q[1]
    c=curve([x[:3] for x in out],5,.06); q=np.array([x[2] for x in tk])*10; t=np.array([x[0] for x in out]); hy=pd.Series(r).groupby([pd.to_datetime(t,unit="s").year,(pd.to_datetime(t,unit="s").month>6).astype(int)]).mean()
    print(f"   account under the live rules: {len(tk)} trades = {7*len(tk)/nd:.1f} a week on {7*len({int(x[0]//86400) for x in tk})/nd:.1f} days a week, won {100*(q>0).mean():.0f}%, on its margin {100*q.mean():+.2f}% a trade, weekly t {w.mean()/w.std()*len(w)**.5:+.2f} | $500 -> ${eq:,.0f}, a month {100*((eq/500)**(30.44/nd)-1):+.1f}%, fall (closed trades) {100*c[1]:.0f}% | half-years {[round(100*v,2) for v in hy]}",flush=True); return len(tk),q.mean()
if __name__=="__main__":
    late=int(sys.argv[1]) if len(sys.argv)>1 else 300; one("2022-01-15","2025-01-01",late,260 if late==300 else 4); one("2025-01-01","2026-12-01",late,260 if late==300 else 4)
