from split import *
BIG=("ETH","SOL","XRP","DOGE","ADA","AVAX","LINK","LTC","DOT","BCH")
def field(P_,ex,full):
    c=F+f"/field_{int(P_[0]['t'])}_{ex[0]}_{ex[2]}.npy"
    if os.path.exists(c): return np.load(c)
    J=[full.index(b) for b in BIG]; T_=[(p["t"],j) for p in P_ for j in J]
    with ThreadPoolExecutor(12) as pool: list(pool.map(lambda a:bars(*a)[:1],T_))
    FU={j:funding(j) for j in J}; out=[]
    for p in P_:
        if ex not in p: out.append(np.nan); continue
        r=[]
        for j in J:
            b=bars(p["t"],j)
            if len(b)<100: continue
            i=np.searchsorted(b[:,0],p["t"]); k=min(np.searchsorted(b[:,0],p["t"]+p[ex][1]*3600),len(b)-1)
            if i>=len(b): continue
            f=FU[j]; fu=f[(f[:,0]>b[i,0])&(f[:,0]<=b[k,0]),1].sum(); r.append(b[k,1]/b[i,1]-1-.0014-fu)
        out.append(np.mean(r) if r else np.nan)
    np.save(c,np.array(out)); return np.array(out)
def curve(R,places,share,L=10):
    eq=500.;op=[];E=[]
    for t0,h,r in R:
        for o in sorted([o for o in op if o[0]<=t0]): eq+=o[1]*max(L*o[2],-1); op.remove(o); E.append((o[0],eq))
        if len(op)>=places or eq<20: continue
        op.append((t0+h*3600,eq*share,r))
    for o in sorted(op): eq+=o[1]*max(L*o[2],-1); E.append((o[0],eq))
    s=pd.Series([x[1] for x in E],index=[int(x[0]//86400) for x in E]).groupby(level=0).last(); s=s.reindex(range(s.index[0],s.index[-1]+1)).ffill(); lr=np.log(s).diff().dropna(); dd=1-(s/s.cummax()).min(); mo=np.log(s).groupby(s.index//30).last().diff().dropna(); wk=np.log(s).groupby(s.index//7).last().diff().dropna(); return s.iloc[-1],dd,lr.mean()/lr.std()*365**.5,(mo>0).mean(),wk.mean()/wk.std()*len(wk)**.5
if __name__=="__main__":
    full=[str(x) for x in X["names"]]
    for per,(A,B) in {"before 2025":("2022-01-15","2025-01-01"),"2025-26":("2025-01-01","2026-12-01")}.items():
        P_=prices(per,A,B); print("==",per,flush=True)
        for ex in((.10,.08,24),(.15,.08,48)):
            fl=field(P_,ex,full); ok=[a for a,p in enumerate(P_) if ex in p and np.isfinite(fl[a])]; s=np.array([P_[a][ex][0] for a in ok]); bt=np.array([P_[a][ex][2] for a in ok]); fd=fl[ok]; t=[P_[a]["t"] for a in ok]; h=[P_[a][ex][1] for a in ok]
            for nm_,r in(("alone",s),("against Bitcoin",(s+bt)/2),("against the field",(s+fd)/2)):
                w=pd.Series(r).groupby(np.array(t)//604800).sum(); e,dd,sh,mo,tw=curve(list(zip(t,h,r)),5,.06); e3,dd3,*_=curve(list(zip(t,h,r)),3,.10); print(f" {100*ex[0]:g}/{100*ex[1]:g}/{ex[2]} {nm_:18s} per dollar {100*r.mean():+.2f}% sd {100*r.std():.1f} won {100*(r>0).mean():.0f}% weekly t {w.mean()/w.std()*len(w)**.5:+.2f} | 5 places $500 -> ${e:,.0f} fall {100*dd:.0f}% Sharpe {sh:.2f} months up {100*mo:.0f}% | 3 places ${e3:,.0f} fall {100*dd3:.0f}%",flush=True)
