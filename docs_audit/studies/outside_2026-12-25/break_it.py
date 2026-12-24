"""is it only 'everything fell'? the same hours, but every OTHER live coin shorted with the same exits; then real funding, minutes, late entries, slippage"""
from door_minutes import *; from fever import fever_data
P2=load(); O_,H_,L_,C_=P2["o"],P2["h"],P2["l"],P2["c"]; lvv=P2["live"]
def control(t,ex):
    out=np.full(len(t),np.nan); memo={}
    for a,r in enumerate(t):
        i=int(r[0])
        if i not in memo:
            J=np.flatnonzero(lvv[i]); v=[]
            for j in J: x=run(np.array([i]),np.array([j]),np.array([-1.]),O_,H_,L_,C_,*ex,1); v.append(x[0][3] if x else np.nan)
            memo[i]=(J,np.array(v))
        J,v=memo[i]; q=J!=int(r[1]); out[a]=np.nanmean(v[q])
    return out
def wk(x,t): s=pd.Series(x).groupby((t[:,0]//168)).sum().values; return s.mean()/s.std(ddof=1)*len(s)**.5
if __name__=="__main__":
    ex=(.10,.08,24); sub=[str(x) for x in fever_data("2025-01-01","2026-12-01")[0]["names"]]; full_=[str(x) for x in P2["names"]]; MAP=np.array([full_.index(s) for s in sub])
    with ThreadPoolExecutor(12) as pool:
        for nm_ in("FEVER","BELL-SELL"):
            t=np.load(F+f"/{nm_}.npy"); t[:,1]=MAP[t[:,1].astype(int)]; chk=np.array([run(np.array([int(a[0])]),np.array([int(a[1])]),np.array([-1.]),O_,H_,L_,C_,*ex,1)[0][3] for a in t]); assert np.allclose(chk,t[:,3],atol=1e-6),"wrong coins"; c=control(t,ex); d=t[:,3]-c; print(f"== {nm_}: trade {100*(t[:,3].mean()):+.3f}% before costs | shorting all other coins in the same hours {100*np.nanmean(c):+.3f}% | better by {100*np.nanmean(d):+.3f}% weekly t {wk(d,t):+.2f} | 2025 {100*np.nanmean(d[yr(t)==2025]):+.2f} 2026 {100*np.nanmean(d[yr(t)==2026]):+.2f}",flush=True)
            E=[(float(a[0]*H+T0),int(a[1])) for a in t]; B=list(pool.map(lambda e:bars(e[0]+3600,e[1]),E)); FU={j:funding(j) for j in {e[1] for e in E}}
            for tag,dl,slip in(("next hour's open, 0.1% slippage",3600,.001),("5 minutes later",3900,.001),("15 minutes later",4500,.001),("1 hour later",7200,.001),("0.3% slippage",3600,.003)):
                for e2 in((.10,.08,24),(.05,.045,24)) if dl==3600 and slip==.001 else (ex,):
                    r=[];fu=[];T_=[]
                    for (a,j),b in zip(E,B):
                        if len(b)<100: continue
                        s=short(b,FU[j],a+dl,*e2,slip)
                        if s: r.append(s[0]);fu.append(s[1]);T_.append((a-T0)/H)
                    r=np.array(r);T_=np.array(T_)[:,None]; y=pd.to_datetime(T_[:,0]*H+T0,unit="s").year.values; print(f"   {tag:34s} {100*e2[0]:g}/{100*e2[1]:g} n {len(r)} won {100*(r>0).mean():.0f}% net {100*r.mean():+.3f}% (funding {100*np.mean(fu):+.3f}) weekly t {wk(r,T_):+.2f} | 2025 {100*r[y==2025].mean():+.2f} 2026 {100*r[y==2026].mean():+.2f}",flush=True)
