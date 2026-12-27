import sys,os; h_=os.getcwd(); os.chdir("../factory_2026-12-27"); sys.path.insert(0,os.getcwd()); from factory import *; os.chdir(h_); from numba import njit; from scipy.stats import norm
c,o,G=XG(); GT=G["ten"]; COST=.0035
def paths(R):
    """for every trade: hour of entry, its worth per dollar of coin at the end of every hour (costs taken off), its booked result"""
    n=len(R); M=np.full((n,50),np.nan); L=np.zeros(n,int); I=np.zeros(n,int); r=np.zeros(n); J=np.zeros(n,int)
    for k,x in enumerate(R):
        i,j,s,b=int(x[0]),int(x[1]),x[2],int(x[3]); e=o[i+1,j]; p=pd.Series(c[i+1:b+1,j]).ffill().fillna(e).values; g=s*(p/e-1)-s*(np.exp(GT[i+1:b+1]-GT[i])-1)-COST; m=min(len(g),50); M[k,:m]=g[:m]; M[k,m-1]=x[4]; L[k]=m; I[k]=i+1; r[k]=x[4]; J[k]=j
    return I,L,M,r,J
@njit
def ppf_phi(w):                                                                        # phi(PHI^-1(w)) by bisection
    lo,hi=-8.,8.
    for _ in range(50):
        z=(lo+hi)/2; p=.5*(1+math_erf(z/2**.5))
        if p<w: lo=z
        else: hi=z
    return np.exp(-z*z/2)/(2*np.pi)**.5
import math; math_erf=njit(lambda x: math.erf(x))
@njit
def run(t0,hours,goal,K,cap,mult,I,L,M,J,mode,fix):
    """one pot of 1. mode 0 = the goal rule, 1 = a fixed share. Returns the end, the hour, trades, highest margin"""
    cash=1.; on=np.zeros(64,np.int64); d=np.zeros(64); m=0; q=np.searchsorted(I,t0); nt=0; low=1.
    for t in range(t0,t0+hours):
        # trades that start in this hour: sized on the worth at the end of the hour before
        v=cash
        for a in range(m): u=t-1-I[on[a]]; v+=d[a]*M[on[a],u]
        while q<len(I) and I[q]<=t:
            k=q; q+=1; same=False; gross=0.
            for a in range(m): same|=J[on[a]]==J[k]; gross+=2*d[a]
            if same or m>=12: continue
            left=max((t0+hours-t)/hours,1/60.)
            x=mult*goal*ppf_phi(min(max(v/goal,1e-6),1-1e-9))/left**.5/K if mode==0 else fix*v
            x=min(x,max(0.,(cap*v*20-gross)/2))
            if x<=.005*v: continue
            on[m]=k; d[m]=x; m+=1; nt+=1
        v=cash; gross=0.; a=0
        for a in range(m): v+=d[a]*M[on[a],t-I[on[a]]]; gross+=2*d[a]
        if v<=.01*gross or v<=.01: return 0.,t-t0,nt,low
        low=min(low,v)
        if v-.002*gross/2>=goal: return v-.002*gross/2,t-t0,nt,low
        a=0
        while a<m:
            if t-I[on[a]]>=L[on[a]]-1: cash+=d[a]*M[on[a],L[on[a]]-1]; m-=1; on[a]=on[m]; d[a]=d[m]
            else: a+=1
    return v,hours,nt,low
def tests(R,a,b,step=48):
    R=sorted(R,key=lambda x:(x[0],-x[5])); P=paths(R); return P,np.arange((ts(a)-T0)//H+48,(ts(b)-T0)//H-720-60,step)
def swing(P,a,b): I,r=P[0],P[3]; d=pd.Series(r-r.mean()).groupby((I*H+T0)//604800).sum(); return d.std()*(30/7)**.5
def many(P,S,K,cap,mult,goal=5.,mode=0,fix=0,shift=0.,hours=720):
    I,L,M,r,J=P
    if shift: M=M-shift*np.minimum(np.arange(1,51)[None]/L[:,None],1)
    return np.array([run(int(s),hours,goal,K,cap,mult,I,L,M,J,mode,fix) for s in S])
def say(nm,Z,goal=5.):
    e=Z[:,0]; hit=e>=goal*.999; print(f"{nm:52s} reached {goal:g}x: {100*hit.mean():3.0f}% of {len(e)} runs | gone (under 0.2x) {100*(e<.2).mean():3.0f}% | middle {np.median(e):.2f}x | average {e.mean():.2f}x | days to the goal {np.median(Z[hit,1])/24 if hit.any() else 0:.0f} | trades {Z[:,2].mean():.0f}",flush=True)
