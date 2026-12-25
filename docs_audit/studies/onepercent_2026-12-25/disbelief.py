"""THE DISBELIEF: signals, and trades that never overlap in one coin"""
from look2 import *
def signals(X,lims,a,b,rmax=.7):
    c=f"/home/claude/op/sig_{'_'.join(str(int(100*l)) for l in lims)}_{a}_{b}.pkl"
    if os.path.exists(c): D=pd.read_pickle(c)
    else:
        P=[]
        for l in lims:
            E=[e for e in events(X,l) if ts(a)<=e[0]*H+T0<ts(b)-5*86400 and e[2]>0]; D=hold(X,E); D["i"]=[e[0] for e in E]; D["j"]=[e[1] for e in E]; D["lim"]=l; D["m"]=[e[3] for e in E]; P.append(D)
        D=pd.concat(P).sort_values(["i","lim"],ascending=[True,False]).drop_duplicates(["i","j"]); D.to_pickle(c)
    D=D[np.exp(D.crowd)<rmax].reset_index(drop=True); return D
@njit
def run1(I,J,s,o,h,l,c,fu,tp,sl,hz,cost):
    """one trade a coin at a time; returns result, hours; nan = coin busy"""
    free=np.zeros(o.shape[1],np.int64); out=np.full((len(I),2),np.nan)
    for q in range(len(I)):
        t,j=I[q],J[q]
        if t<free[j] or t+1+hz>=len(o) or not o[t+1,j]>0: continue
        p=o[t+1,j]; f=0.; r=np.nan; a=t+1
        for a in range(t+1,t+1+hz):
            if a>t+1: f-=s*fu[a,j]
            if not h[a,j]>0: continue
            r=s*(c[a,j]/p-1)
            if (s>0 and l[a,j]<=p*(1-sl)) or (s<0 and h[a,j]>=p*(1+sl)): r=-sl; break
            if (s>0 and h[a,j]>=p*(1+tp)) or (s<0 and l[a,j]<=p*(1-tp)): r=tp; break
        free[j]=a; out[q,0]=r+f-cost; out[q,1]=a-t
    return out
def acct(t,R,places,lev=10,tot=.30):
    eq=pk=500.;dd=0;op=[];days=set();n=0
    for a,(r,hh) in zip(t,R):
        if not np.isfinite(r): continue
        for o in sorted(o for o in op if o[0]<=a): eq+=o[1]; op.remove(o); pk=max(pk,eq); dd=max(dd,1-eq/pk)
        if len(op)>=places or eq<5: continue
        op.append((a+hh*H,eq*tot/places*max(lev*r,-1))); n+=1; days.add(a//86400)
    for o in sorted(op): eq+=o[1]; pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return eq,dd,n,len(days)
def line(tag,X,A,D,ex,a,b,s=1,cost=.0025):
    I,J=D.i.values.astype(np.int64),D.j.values.astype(np.int64); R=run1(I,J,float(s),X["o"],X["h"],X["l"],X["c"],A,*ex,cost); t=I*H+T0; k=np.isfinite(R[:,0]); m,tt=tw(R[k,0],t[k]); nd=(ts(b)-ts(a))/86400; hy=pd.Series(R[k,0]).groupby([pd.to_datetime(t[k],unit="s").year,(pd.to_datetime(t[k],unit="s").month>6).astype(int)]).mean(); g=[acct(t,R,p) for p in(1,2,3)]
    print(f"{tag:26s} {ex} n {k.sum()} on {7*len(np.unique(t[k]//86400))/nd:.1f} days a week, won {100*(R[k,0]>0).mean():.0f}%, a trade {m:+.2f}% (t {tt:+.1f}) half-years {[float(round(100*v,1)) for v in hy]} | 30%x10 in 1/2/3 places: "+" ".join(f"${x[0]:,.0f}({100*x[1]:.0f}%)" for x in g),flush=True); return R,t
if __name__=="__main__":
    X=load(); A=fund_panel(X); a,b="2022-01-01","2025-01-01"
    for lims in((.20,),(.15,.20,.30,.45),(.10,.15,.20,.30,.45)):
        for rm in(.6,.7,.8):
            D=signals(X,lims,a,b,rm)
            for ex in((.10,.05,24),(.10,.08,24),(.15,.05,48),(.15,.08,48),(.20,.05,72),(.30,.05,96),(.05,.05,12)): line(f"steps {[int(100*l) for l in lims]} <{rm}",X,A,D,ex,a,b)
    for lims in((.20,),(.15,.20,.30,.45)):
        for rm in(.6,.7,.8): D=signals(X,lims,"2025-01-01","2026-12-01",rm); print("COUNT ONLY 2025-26",lims,rm,len(D),"on %.1f days a week"%(7*len(np.unique(D.i.values//24))/699))
