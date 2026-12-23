import sys; sys.path.insert(0,'/home/claude/autopilot/docs_audit/studies/inventions_2026-12-24')
from lib import *; from signals import *; import warnings,collections; warnings.simplefilter("ignore")
end=day(2024,1); names=coins(); b=names.index("BTCUSDT"); N=end*D; P=np.load('/home/claude/inv/prem_explore.npy'); X=load('/home/claude/inv/z',names,N)
o=X["o"]; v=np.nan_to_num(X["v"]); fu=X["fund"]
# last funding time and interval per coin, known at hour t
iv=np.full((N,len(names)),8,"int16"); nxt=np.zeros((N,len(names)),"int16")
for j,s in enumerate(names):
    g=np.load(f'/home/claude/inv/z/{s}.npz')["f"]
    if len(g)<3: continue
    ti=np.round((g[:,0]-T0)/H).astype(int); gap=np.diff(ti,prepend=ti[0]-8); 
    for q in range(1,len(ti)):
        a,b2=ti[q],(ti[q+1] if q+1<len(ti) else N)
        if b2<=0 or a>=N: continue
        iv[max(a,0):min(b2,N),j]=np.clip(gap[q],1,8)
print("share of coin-hours by interval",collections.Counter(iv[day(2023,7)*D::24].ravel().tolist()).most_common(5))
def T(x,w):
    x=np.array(x); w=np.array(w); u=np.unique(w); a=np.array([x[w==k].mean() for k in u]); s=np.array([x[w==k].sum() for k in u]); return f"n {len(x):5d} wk {len(a):3d} mean {100*x.mean():+.2f}% med {100*np.median(x):+.2f} t(mean) {a.mean()/a.std(ddof=1)*len(a)**.5:+.2f} t(sum) {s.mean()/s.std(ddof=1)*len(s)**.5:+.2f} won {100*(x>0).mean():.0f}%" if len(a)>3 else f"n {len(x)}"
cv=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),v]),0); PP=np.nan_to_num(P); E=[]
for t in range(day(2021,1)*D,N-10):
    hr=t%24
    for I in(8,4):
        if hr%I!=I//2: continue
        k=I//2; m=PP[t-k:t].mean(0); j=np.flatnonzero((np.abs(m)>=.002)&(iv[t-1]==I)&(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t])&np.isfinite(o[t+k]))
        for c in j:
            if c==b: continue
            sd=1 if m[c]<0 else -1; x=sd*(o[t+k,c]/o[t,c]-1); h=sd*(o[t+k,b]/o[t,b]-1); mom=o[t,c]/o[t-k,c]-1; after=-sd*(o[t+k+5,c]/o[t+k+1,c]-1) if np.isfinite(o[t+k+5,c]) and np.isfinite(o[t+k+1,c]) else np.nan
            E.append((t,c,I,m[c],sd,x,h,mom*sd,after,cv[t,c]-cv[t-24,c],fu[t+k,c]))
E=np.array(E,float); np.save('/home/claude/inv/tide_explore.npy',E); wk=E[:,0]//168; yr=np.array([2021 if t<day(2022,1)*D else 2022 if t<day(2023,1)*D else 2023 for t in E[:,0]])
sh=lambda nm,q:print(nm.ljust(34),"unhedged",T(E[q,5]-.0025,wk[q]),"| hedged",T(E[q,5]-E[q,6]-.0035,wk[q]))
A=np.abs(E[:,3])
for th in(.002,.003,.004,.006,.01): sh(f"all >= {th}",A>=th)
for I in(8,4): sh(f"interval {I}",(A>=.003)&(E[:,2]==I))
for sd in(1,-1): sh("long (shorts pay)" if sd>0 else "short (longs pay)",(A>=.003)&(E[:,4]==sd))
for y in(2021,2022,2023): sh(str(y),(A>=.003)&(yr==y))
for lo_,hi_ in((-9,-.02),(-.02,0),(0,.02),(.02,9)): sh(f"already moved our way {lo_}..{hi_}",(A>=.003)&(E[:,7]>=lo_)&(E[:,7]<hi_))
q=(A>=.003)&np.isfinite(E[:,8]); print("AFTER the gate (+1h to +5h), other way:",T(E[q,8]-.0025,wk[q])); q=(A>=.006)&np.isfinite(E[:,8]); print("   >=.006",T(E[q,8]-.0025,wk[q]))
print("coins",len(np.unique(E[A>=.003,1])),"top coins",collections.Counter([names[int(c)] for c in E[A>=.003,1]]).most_common(8))
