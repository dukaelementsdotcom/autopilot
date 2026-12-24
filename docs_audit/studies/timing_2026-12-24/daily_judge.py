from daily import *
from scipy.stats import t as Tt
end=idx(2026,12,24); X=data(end); Y,nm,e,j=table(X,idx(2023,1,20)); q0=np.load("/home/claude/inv/cond_judge.npz"); assert (q0["e"]==e).all(); p=q0["p"]; T=ruler(Y,nm); st=idx(2025,1,1); ix=deadline(p,e,j,st,end); c3=np.full(len(e),.03); np.savez("/home/claude/inv/daily_judge.npz",T=T,ix=ix)
R=results(X,Y,nm,e,j,T,T); t=show("DAILY ONE 2025-2026",ix,p,e,j,*R,(2025,2026)); w=t[:,0]//2016; s=np.array([t[w==u,3].sum() for u in np.unique(w)]); print("   ",acct(t),"| 5x",acct(t,5),"| 20x",acct(t,20),"| p",round(float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1)),4),"avg target",round(100*T[ix].mean(),2))
m=((t[:,0]-st)/288//30.44).astype(int); print("   sum % per month",[int(round(100*t[m==k,3].sum())) for k in range(24)]); d=np.sort(t[:,3])[::-1]; print("   long",round(100*t[t[:,2]>0,3].mean(),3),"short",round(100*t[t[:,2]<0,3].mean(),3)); h=(t[:,0]%288)/12
for a in(0,8,13.5,21): 
    q=(h>=a)&(h<{0:8,8:13.5,13.5:21,21:24}[a]); print("   from",a,"h UTC",int(q.sum()),round(100*t[q,3].mean(),3))
np.save("/home/claude/inv/DAILY.npy",t); t=show("info: fixed 3/3",ix,p,e,j,*results(X,Y,nm,e,j,c3,c3),(2025,2026)); print("   ",acct(t))
