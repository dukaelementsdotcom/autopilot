"""events: first hour in 48 h whose 24-hour move is +-20% or more"""
import sys; sys.path.insert(0,"../brandnew_2026-12-24"); from base import *
CUT=ts("2025-01-01")
def events(X,lim=.20,quiet=48):
    c=X["c"]; m=np.full(c.shape,np.nan,"float32"); m[24:]=c[24:]/c[:-24]-1; out=[]
    v24=roll(X["v"],24); age=np.cumsum(np.isfinite(c),0)
    for sg in(1,-1):
        on=(sg*m>=lim)&(v24>=2e7)&(age>72); q=pd.DataFrame(on.astype("float32")).rolling(quiet,min_periods=1).sum().shift(1).values; i,j=np.nonzero(on&~(q>0)); out+=[(int(a),int(b),sg,float(m[a,b])) for a,b in zip(i,j)]
    return sorted(out)
if __name__=="__main__":
    X=load(); E=events(X); t=np.array([e[0] for e in E])*H+T0; s=np.array([e[2] for e in E]); print(len(E))
    for a,b in(("2022-01-01","2025-01-01"),("2025-01-01","2026-12-01")):
        q=(t>=ts(a))&(t<ts(b)); nd=(ts(b)-ts(a))//86400; print(a,"up",(q&(s>0)).sum(),"on",len(np.unique(t[q&(s>0)]//86400)),"days; down",(q&(s<0)).sum(),"on",len(np.unique(t[q&(s<0)]//86400)),"of",nd)
