"""DOOR + FEVER on one account, minute prices, real funding, 0.1% slippage, 5 minutes late. Practical stops for 10x shown beside the frozen ones"""
from door_minutes import *; from fever import fever_data
def prep(a,b,fev):
    sub=[str(x) for x in fever_data(a,b)[0]["names"]]; full_=[str(x) for x in X["names"]]; t=fev.copy(); t[:,1]=[full_.index(sub[int(k)]) for k in t[:,1]]; return t
def account(R,mx,L,share=.3):
    eq=pk=500.;dd=0;op=[];n=0;days=set()
    for t0,t1,r,k in sorted(R):
        for o in sorted([o for o in op if o[0]<=t0]): eq+=o[1]*max(L*o[2],-1); op.remove(o); pk=max(pk,eq); dd=max(dd,1-eq/pk)
        if len(op)>=mx or eq<20: continue
        op.append((t1,eq*share,r)); n+=1; days.add(int(t0//86400))
    for o in sorted(op): eq+=o[1]*max(L*o[2],-1); pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return eq,dd,n,len(days)
if __name__=="__main__":
    from fever import *; from fever import fever as fv
    for per,(A,B) in {"before 2025":("2022-01-15","2025-01-01"),"2025-2026 (unseen)":("2025-01-01","2026-12-01")}.items():
        X2,usd,d,i0=fever_data(A,B); on,z,s_=fv(X2,usd,3,2.5,99.,.15); t=tr(X2,i0,on,-1,z,(.10,.08,24),A,B); t=prep(A,B,t); EVs=[(e[0],e[1],"door",(e[0]//3600+1)*3600+300) for e in events() if ts(A)<=e[0]<ts(B)]+[(a[0]*H+T0,int(a[1]),"fever",a[0]*H+T0+3900) for a in t]
        with ThreadPoolExecutor(12) as pool: BB=list(pool.map(lambda e:bars(e[3],e[1]),EVs))
        FU={j:funding(j) for j in {e[1] for e in EVs}}; print("==",per,flush=True)
        for ex in((.10,.08,24),(.10,.07,24),(.10,.045,24),(.05,.045,12)):
            R=[];K=[]
            for e,b in zip(EVs,BB):
                if len(b)<100: continue
                s=short(b,FU[e[1]],e[3],*ex,.001)
                if s: R.append((e[3],e[3]+s[2]*3600,s[0],e[2])); K.append(e[2])
            K=np.array(K); r=np.array([x[2] for x in R]); T_=np.array([x[0] for x in R]); w=pd.Series(r).groupby((T_//604800)).sum(); dd_={k:len({int(x//86400) for x in T_[K==k]}) for k in("door","fever")}; al=len({int(x//86400) for x in T_}); print(f" {100*ex[0]:g}/{100*ex[1]:g}/{ex[2]}: door n {(K=='door').sum()} {100*r[K=='door'].mean():+.2f}% | fever n {(K=='fever').sum()} {100*r[K=='fever'].mean():+.2f}% | both won {100*(r>0).mean():.0f}% {100*r.mean():+.2f}% weekly t {w.mean()/w.std(ddof=1)*len(w)**.5:+.2f} | days door {dd_['door']} fever {dd_['fever']} either {al} of {(ts(B)-ts(A))//86400}",flush=True)
            for mx in(1,3): eq,dd,n,dn=account(R,mx,10); print(f"      30% x 10, at most {mx} open: $500 -> ${eq:,.0f}, deepest fall {100*dd:.0f}%, {n} trades on {dn} days")
