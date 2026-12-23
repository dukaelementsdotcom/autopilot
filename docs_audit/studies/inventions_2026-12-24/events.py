"""ideas 1 (ghost hours), 7 (toll gate), 10 (sleeper). usage: events.py <data> explore|judge"""
import sys; from lib import *; from signals import *
def tt(x,wk):
    """mean per trade %, trades, weeks, weekly t (one number per week)"""
    x=np.array(x,float); wk=np.array(wk)
    if len(x)<5: return dict(n=len(x))
    w=np.array([x[wk==k].mean() for k in np.unique(wk)]); return dict(n=len(x),weeks=len(w),mean=round(100*x.mean(),3),wkmean=round(100*w.mean(),3),t=round(float(w.mean()/(w.std(ddof=1)/len(w)**.5)),2),won=round(100*float((x>0).mean()),1))
def ghost(X,lo,hi,exit_h=(3,24,30),entry=21,cost=.0025):
    """weekend books: anchor = the open of Saturday 01:00 UTC (US after-hours over), measured on Sunday at entry-1:00, filled at the open of `entry`:00, closed at the open of Monday `exit`"""
    o=X["o"]; v=X["v"]; out=[]
    for d in range(lo,hi):
        if ((T0//86400+d)+3)%7!=5: continue                                                  # Saturday
        a=d*D+1; m=d*D+24+entry-1; e=m+1
        if m+30>=len(o): break
        r=np.log(o[1:]/o[:-1]); wkv=np.nanstd(r[d*D-120:d*D],0)*48**.5; dv=np.nansum(v[d*D-120:d*D],0)/5; dr=np.log(o[m]/o[a]); ok=np.isfinite(dr)&(dv>=5e6)&np.isfinite(o[e])&np.isfinite(o[d*D-167])
        i=np.flatnonzero(ok)
        if len(i)<8: continue
        z=dr[i]/(wkv[i]+1e-9); k=max(2,int(round(.25*len(i)))); s=np.argsort(z); L=i[s[:k]]; S_=i[s[-k:]]; q=dict(day=d,n=len(i),drift=round(100*float(np.mean(np.abs(dr[i]))),2))
        for h in exit_h:
            x=o[d*D+48+h-0]/o[e]-1; q[h]=float((np.nanmean(x[L])-np.nanmean(x[S_]))/2-cost); 
            q[f"L{h}"]=float(np.nanmean(x[L])); q[f"S{h}"]=float(-np.nanmean(x[S_])); q[f"all{h}"]=float(-np.nanmean(np.sign(dr[i])*x[i])-cost)
        out.append(q)
    return out
def toll(X,lo,hi,btc,th=.003,hold_h=(1,4,7),cost=.0025,hc=.001):
    fu=X["fund"]; o=X["o"]; v=X["v"]; R={h:([],[]) for h in hold_h}; A={h:([],[]) for h in hold_h}; side=[]
    for t in range(lo*D,hi*D):
        j=np.flatnonzero(np.abs(fu[t])>=th)
        for c in j:
            if c==btc or t<168 or np.nansum(v[t-24:t,c])<5e6 or not np.isfinite(o[t,c]): continue
            sd=1 if fu[t,c]>0 else -1                                                         # longs paid -> they come back buying -> long; shorts paid -> they come back selling -> short
            for h in hold_h:
                if t+h>=len(o) or not np.isfinite(o[t+h,c]): continue
                x=sd*((o[t+h,c]/o[t,c]-1)-(o[t+h,btc]/o[t,btc]-1))-np.nansum(fu[t+1:t+h+1,c])*sd-cost-hc
                (R if sd<0 else A)[h][0].append(x); (R if sd<0 else A)[h][1].append(t//168)
    return R,A
def sleeper(X,lo,hi,btc,holds=(1,3,7),cost=.0025,hc=.001):
    o=X["o"]; v=X["v"]; nd=len(o)//D; dv=np.nansum(v[:nd*D].reshape(nd,D,-1),1); have=np.isfinite(X["c"][:nd*D]).reshape(nd,D,-1).sum(1); age=np.cumsum(have>=20,0); c=X["c"]; R={h:([],[]) for h in holds}; m7=np.array([dv[max(0,d-7):d].mean(0) if d else dv[0]*0 for d in range(nd)])
    for d in range(max(lo,62),hi):
        y=dv[d-1]; b=m7[d-1]; low=np.array([(m7[d-61:d-1]<b[None,:]).mean(0)])[0]; j=np.flatnonzero((age[d-1]>=75)&(low<=.10)&(y>=10*b)&(y>=1e7))
        for k in j:
            e=d*D+1; rr=np.log(c[d*D-1,k]/c[d*D-25,k])-np.log(c[d*D-1,btc]/c[d*D-25,btc])
            if not np.isfinite(rr) or not np.isfinite(o[e,k]): continue
            for h in holds:
                if e+h*D>=len(o) or not np.isfinite(o[e+h*D,k]): continue
                x=np.sign(rr)*((o[e+h*D,k]/o[e,k]-1)-(o[e+h*D,btc]/o[e,btc]-1)-np.nansum(X["fund"][e+1:e+h*D+1,k]))-cost-hc; R[h][0].append(x); R[h][1].append(d//7)
    return R
if __name__=="__main__":
    Z,mode=sys.argv[1:3]
    names=[s for s in SHARE]; sat=[d for d in range(day(2026,1),day(2026,12)) if ((T0//86400+d)+3)%7==5]
    cut=sat[int(len(sat)*.6)]                                                                   # first 60% of the 2026 weekends
    if mode=="explore":
        X=load(Z,names,cut*D); g=ghost(X,day(2026,1),cut); print("GHOST weekends",len(g),"until day",cut,"n",[q["n"] for q in g])
        for h in(3,24,30):
            w=np.array([q[h] for q in g]); a=np.array([q[f"all{h}"] for q in g]); print(h,"book mean %",round(100*w.mean(),3),"t",round(w.mean()/w.std(ddof=1)*len(w)**.5,2),"won",round((w>0).mean(),2),"| all coins faded",round(100*a.mean(),3),"t",round(a.mean()/a.std(ddof=1)*len(a)**.5,2),"| long leg",round(100*np.mean([q[f"L{h}"] for q in g]),2),"short leg",round(100*np.mean([q[f"S{h}"] for q in g]),2),"mean drift",round(np.mean([q["drift"] for q in g]),2))
        end=day(2024,1); names=coins(); X=load(Z,names,end*D); b=names.index("BTCUSDT"); lo=day(2021,1)
        R,A=toll(X,lo,end,b); [print("TOLL shorts paid",h,tt(*R[h]),"| longs paid",tt(*A[h])) for h in R]
        R=sleeper(X,lo,end,b); [print("SLEEPER",h,"d",tt(*R[h])) for h in R]
