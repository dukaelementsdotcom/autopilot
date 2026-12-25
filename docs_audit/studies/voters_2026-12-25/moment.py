from rebound import *
H_,L_=[P.pivot(index="t",columns="coin",values=c).astype(float).reindex(ix).values for c in("_hi","_lo")]
def one(i,j,tp,sl,h=72):
    e=o[i,j]; hi,lo,c=H_[i:i+h,j]/e-1,L_[i:i+h,j]/e-1,cl[i:i+h,j]/e-1
    if len(c)<h or not np.isfinite(c[-1]): return None
    a=np.flatnonzero(lo<=-sl); b=np.flatnonzero(hi>=tp); a=a[0] if len(a) else 999; b=b[0] if len(b) else 999
    if a==b==999: return c[-1]-.0025,c[-1],h,np.nanmin(lo)
    return (-sl-.0025,-sl,a+1,np.nanmin(lo[:a+1])) if a<=b else (tp-.0025,tp,b+1,np.nanmin(lo[:b+1]))
def go(hot,tp,sl,lo,hi):
    out=[]; free=[]; busy={}; dip=PR.values<=.2; n=np.isfinite(PR.values).sum(1); wide=(dip.sum(1)>=.5*n)&(n>=10)
    for i in np.flatnonzero(wide&hot):
        if T[i]<lo or T[i]+72*3600>=hi: continue
        free=[f for f in free if f>i]
        js=np.flatnonzero(dip[i]); 
        for j in js[np.argsort(rel[i,js])]:
            if len(free)>=4: break
            if busy.get(j,-1)>i or not np.isfinite(o[i,j]): continue
            x=one(i,j,tp,sl)
            if x: out.append((T[i],coins[j],*x)); free.append(i+x[2]); busy[j]=i+x[2]
    return pd.DataFrame(out,columns=["t","coin","net","raw","h","worst"])
h1=np.nanmax(PS.values,axis=1); hot,cold=h1>=.8,h1<.8; best=None
for tp,sl in((.05,.03),(.10,.05),(.08,.08),(9,.99)):
    w=say2(f"2020-24 +{tp} -{sl}",go(hot,tp,sl,0,T1)); best=(w,tp,sl) if best is None or w>best[0] else best
_,tp,sl=best; print("CHOSEN",best); say2("EXAM 2025 - Nov 2026",go(hot,tp,sl,T1,9e18)); say2("placebo: dips without fresh cash 2020-24",go(cold,tp,sl,0,T1)); say2("placebo: dips without fresh cash 2025-26",go(cold,tp,sl,T1,9e18))
