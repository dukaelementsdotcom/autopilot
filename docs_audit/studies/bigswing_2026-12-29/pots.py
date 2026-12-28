from ring import *
@njit
def pots(h,q,P,W,A,B,n_,hz,top,tp,harsh,cost,ruin,share):
    n=len(h); cash=1.; on=np.zeros(8,np.int64); d=np.zeros(8); m=0; k=0; T=int(h[-1]-h[0])+hz+2; eq=np.ones(T); nt=0; won=0; s=0.; dead=0; R=np.full(n,np.nan)
    for x in range(T):
        t=h[0]+x; i=0
        while i<m:
            u=t-h[on[i]]-1; p=P[on[i],u]-cost; lo=W[on[i],u]-cost if harsh else p; e=False
            if lo<=-ruin: p=-1/6.; e=True; dead+=1
            elif u>=hz-1 or p>=tp: e=True
            if e: cash+=d[i]*p; R[on[i]]=p; nt+=1; won+=p>0; s+=p; m-=1; on[i]=on[m]; d[i]=d[m]
            else: i+=1
        v=cash
        for i in range(m): v+=d[i]*(P[on[i],t-h[on[i]]-1]-cost)
        while k<n and h[k]<=t:
            if h[k]==t and m<n_ and q[k]>=top:
                same=False
                for i in range(m): same|=(A[on[i]]==A[k])|(B[on[i]]==B[k])|(A[on[i]]==B[k])|(B[on[i]]==A[k])
                if not same: on[m]=k; d[m]=6*v*share; m+=1
            k+=1
        eq[x]=v
    return eq,nt,won,s,dead,R
def run6(Z,n=6,hz=72,top=.75,tp=.10,harsh=False,cost=0.,ruin=.142,share=None): return pots(Z["h"],Z["q"],Z["P"],Z["W"],Z["a"],Z["b"],n,hz,top,tp or 9.,harsh,cost,ruin,share or 1/n)
if __name__=="__main__":
    for tag in("24","26"):
        Z=pickle.load(open(f"/home/claude/op/ring{tag}.pkl","rb")); print("\n####","2023-24" if tag=="24" else "2025 to Nov 2026")
        def L(nm,**k): out=run6(Z,**k); s=stats(Z,out); dead=s["gone"]; s["gone"]=0; line(nm+f" [{dead} pots lost]",s); return out
        out=L("SIX POTS, target 10%"); f=np.isfinite(out[5]); y=pd.to_datetime(Z["h"][f]*H+T0,unit="s"); print("   years",{int(k):round(100*v.mean(),2) for k,v in pd.Series(out[5][f]).groupby(y.year)},"quarters",[round(100*v,1) for v in pd.Series(out[5][f],index=y).groupby(y.to_period("Q")).mean()]); r=np.sort(out[5][f]); print("   without the ten best",round(100*r[:-10].mean(),2))
        L("  worst prices of the hour",harsh=True); L("  0.25% more costs",cost=.0025); L("  let it run, no target",tp=None); L("  let it run, worst prices",tp=None,harsh=True); L("  hold 24 h",hz=24); L("  hold 12 h",hz=12); L("  best half instead of quarter",top=.5)
