"""before 2025 only: the same fever in other crowds"""
import sys; sys.path[:0]=["/home/claude/autopilot/docs_audit/studies/outside_2026-12-25","/home/claude/autopilot/docs_audit/studies/brandnew_2026-12-24"]; from fever import *
def crowd(u,A,B):
    X=load(); i0=max((ts(A)-T0)//H-24*20,0); i1=min((ts(B)-T0)//H+30,N); C,V=krw(X,f"/home/claude/kr/{u}/")
    if u=="c60": mult=np.array([1e6 if str(s).startswith("1000000") else 1e3 if str(s).startswith("1000") else 1. for s in X["names"]]); V=np.nan_to_num(V*C/mult[None])
    has=np.isfinite(C).sum(0)>200; X={k:(v[i0:i1][:,has] if k!="names" else v[has]) for k,v in X.items()}; C,V=C[i0:i1][:,has],V[i0:i1][:,has]; Pm=np.log(C)-np.log(X["c"]); fx=np.nanmedian(np.where(X["live"],Pm,np.nan),1,keepdims=True); return X,np.nan_to_num(V/np.exp(fx)),i0
if __name__=="__main__":
    A,B="2022-01-15","2025-01-01"; YR=(2022,2023,2024)
    for u,nm in(("u60","UPBIT"),("b60","BITHUMB"),("c60","COINBASE")):
        X,usd,i0=crowd(u,A,B); k=roll(usd,24)/np.maximum(roll(X["v"],24),1); print(nm,"coins",len(X["names"]),"middle share",round(float(np.nanmedian(k[X["live"]&(k>0)])),3))
        for zl in(2.5,3.):
            for shm in(.02,.05,.15):
                on,z,sh=fever(X,usd,3,zl,99.,shm)
                for ex in((.10,.08,24),(.05,.05,24)): rep(f"{nm} fever z>={zl:g} share>={100*shm:g}% {100*ex[0]:.0f}/{100*ex[1]:.0f}",tr(X,i0,on,-1,z,ex,A,B),YR)
