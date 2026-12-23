import sys; sys.path.insert(0,'/home/claude/autopilot/docs_audit/studies/inventions_2026-12-24')
from lib import *; from signals import *; import warnings; warnings.simplefilter("ignore")
end=day(2024,1); names=coins(); b=names.index("BTCUSDT"); X=load('/home/claude/inv/z',names,end*D); N=end*D
P=np.full((N,len(names)),np.nan,"float32")
for j,s in enumerate(names):
    a=np.load(f'/home/claude/inv/p/{s}.npy')
    if len(a): i=((a[:,0]-T0)//H).astype(int); ok=(i>=0)&(i<N); P[i[ok],j]=a[ok,4]
np.save('/home/claude/inv/prem_explore.npy',P)
o=X["o"]; v=np.nan_to_num(X["v"]); cv=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),v]),0); fu=X["fund"]; cf_=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),fu]),0)
m4=np.array([np.nan_to_num(P[t-4:t]).mean(0) if t>=4 else P[0]*0 for t in range(N)])
def T(x,w):
    x=np.array(x); w=np.array(w); a=np.array([x[w==k].mean() for k in np.unique(w)]); return f"n {len(x):5d} wk {len(a):3d} mean {100*x.mean():+.2f}% med {100*np.median(x):+.2f} wkt {a.mean()/a.std(ddof=1)*len(a)**.5:+.2f} won {100*(x>0).mean():.0f}%" if len(a)>3 else f"n {len(x)}"
lo=day(2021,1)*D
for sgn,nm in((-1,"SHORTS will pay -> long"),(1,"LONGS will pay -> short")):
  for th in(.0015,.003,.006):
    for mod in range(0,8,1):
        L=[t for t in range(lo,N-30) if t%8==mod]; R={h:([],[]) for h in(4,8,24)}
        for t in L:
            j=np.flatnonzero((sgn*m4[t]>=th)&(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]))
            for h in R:
                q=j[np.isfinite(o[t+h,j])]; q=q[q!=b]
                x=-sgn*((o[t+h,q]/o[t,q]-1)-(o[t+h,b]/o[t,b]-1)-(cf_[t+h+1,q]-cf_[t+1,q]))-.0035; R[h][0].extend(x); R[h][1].extend([t//168]*len(q))
        print(nm,th,"hours to gate",(8-mod)%8 or 8,"|",*[f"{h}h: {T(*R[h])} |" for h in R],flush=True)
