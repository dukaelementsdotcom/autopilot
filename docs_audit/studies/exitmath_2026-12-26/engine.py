import numpy as np,pickle,pandas as pd,itertools; from numba import njit
@njit(cache=True)
def play(P,k,g,a,tp,sl):
    """one short: P = minutes x (open, high, low, shield, tolls), prices against the signal's; returns net on a FULL trade, minutes held, share filled, how (0 time 1 stop 2 target 3 clock)"""
    n=len(P); e=np.ones(3); at=np.full(3,-1); at[0]=0; parts=3 if a>0 else 1; w=1/parts; lo=1.0; tl=0; how=0; x=P[n-1,0]*1.0005; m=n-1; avg=1.0; q=1
    for i in range(n-1):
        o,h,l=P[i,0],P[i,1],P[i,2]
        if a>0:
            for z in range(1,3):
                if at[z]<0 and 1+z*a<1+sl-1e-9 and h>=1+z*a: at[z]=i; e[z]=max(o,1+z*a); q+=1; avg=(avg*(q-1)+e[z])/q
        if h>=1+sl: x=max(o,1+sl)*1.001; m=i; how=1; break
        if tp>0 and l<=avg*(1-tp)*.9998: x=avg*(1-tp); m=i; how=2; break
        if l<lo: lo=l; tl=i
        if k>0 and lo<=avg*(1-g) and i-tl>=max(15,k*tl): x=P[i+1,0]*1.0005; m=i+1; how=3; break
    r=0.0
    for z in range(parts):
        if at[z]>=0: r+=w*(-(x/e[z]-1)+P[m,4]-P[at[z],4]+P[m,3]/P[at[z],3]-1-.0035)
    return r,m,q*w,how
KS,GS,AS,TPS,SLS=(0,.5,1,2,4),(.01,.025),(0,.02,.04),(.025,.05,.10,0),(.08,.12)
GRID=[(k,g,a,tp,sl) for k,g,a,tp,sl in itertools.product(KS,GS,AS,TPS,SLS) if k>0 or g==GS[0]]
def wt(r,t): w=pd.Series(r).groupby(np.asarray(t)//604800).sum(); return w.mean()/w.std(ddof=1)*len(w)**.5
def run(X,c): return np.array([play(x[5],*c) for x in X])
