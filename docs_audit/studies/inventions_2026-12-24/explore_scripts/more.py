import sys; sys.path.insert(0,'/home/claude/autopilot/docs_audit/studies/inventions_2026-12-24')
from lib import *; from signals import *; import warnings; warnings.simplefilter("ignore")
def T(x,w):
    x=np.array(x,float); w=np.array(w)
    if len(np.unique(w))<4: return f"n {len(x)}"
    u=np.unique(w); a=np.array([x[w==k].mean() for k in u]); s=np.array([x[w==k].sum() for k in u]); return f"n {len(x):5d} wk {len(a):3d} mean {100*x.mean():+.2f}% med {100*np.median(x):+.2f} t(mean) {a.mean()/a.std(ddof=1)*len(a)**.5:+.2f} t(sum) {s.mean()/s.std(ddof=1)*len(s)**.5:+.2f} won {100*(x>0).mean():.0f}%"
def prem(names,N,lowhigh=False):
    P=np.full((3,N,len(names)),np.nan,"float32")
    for j,s in enumerate(names):
        a=np.load(f'/home/claude/inv/p/{s}.npy')
        if len(a): i=((a[:,0]-T0)//H).astype(int); ok=(i>=0)&(i<N); P[0,i[ok],j]=a[ok,4]; P[1,i[ok],j]=a[ok,3]; P[2,i[ok],j]=a[ok,2]
    return P
end=day(2024,1); names=coins(); b=names.index("BTCUSDT"); N=end*D; X=load('/home/claude/inv/z',names,N); P=prem(names,N); o=X["o"]; v=np.nan_to_num(X["v"]); cv=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),v]),0); lo=day(2021,1)*D
print("FALSE DEATH (futures thrown away from spot within the hour, back or not)")
for th in(.01,.02,.04):
    for sd in(1,-1):
        R={h:([],[]) for h in(1,4,24)}
        for t in range(max(lo,30),N-26):
            base=np.nan_to_num(P[0,t-25:t-1]).mean(0); w=(base-P[1,t-1]) if sd>0 else (P[2,t-1]-base); j=np.flatnonzero((w>=th)&(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]))
            for h in R:
                q=j[np.isfinite(o[t+h,j])]; q=q[q!=b]; x=sd*((o[t+h,q]/o[t,q]-1)-(o[t+h,b]/o[t,b]-1))-.0035; R[h][0].extend(x); R[h][1].extend([t//168]*len(q))
        print("thrown DOWN -> buy" if sd>0 else "thrown UP -> short",th,*[f"{h}h {T(*R[h])} |" for h in R],flush=True)
del X,P
# shares: explore = up to Sep 15 2026
cut=day(2026,9,15); sh=[s for s in SHARE]; X=load('/home/claude/inv/z',sh,cut*D); o=X["o"]; v=np.nan_to_num(X["v"]); ix=lambda *a:[sh.index(k+"USDT") for k in a if k+"USDT" in sh]
KR=ix("SAMSUNG","SKHYNIX"); US=ix("MU","SNDK","SOXL","WDC","SMH","DRAM","MRVL","AMD","NVDA","TSM","AVGO","INTC","KORU","EWY","SKHY"); print("Baton",len(KR),len(US))
for lead_end,ex in((6,13),(6,15),(3,15)):
    R=([],[]);G=[]
    for d in range(day(2026,6,3),cut-1):
        if ((T0//86400+d)+3)%7>=5: continue
        a,m,e=d*D,d*D+lead_end,d*D+ex; k=np.nanmean(np.log(o[m,KR]/o[a,KR])); u=np.log(o[m,US]/o[a,US])
        if not np.isfinite(k): continue
        sc=1.0; gap=k-np.nanmean(u); 
        if abs(gap)<.005: continue
        x=np.sign(gap)*np.nanmean(o[e,US]/o[m,US]-1)-.0025; R[0].append(x); R[1].append(d//7); G.append(gap)
    print("baton until",lead_end,"exit",ex,T(*R))
    R=([],[])
    for d in range(day(2026,6,3),cut-1):
        if ((T0//86400+d)+3)%7>=5: continue
        a,m,e=d*D,d*D+lead_end,d*D+ex; k=np.nanmean(np.log(o[m,KR]/o[a,KR]))
        if np.isfinite(k) and abs(k)>=.01: R[0].append(np.sign(k)*np.nanmean(o[e,US]/o[m,US]-1)-.0025); R[1].append(d//7)
    print("   Seoul ran >=1%: follow with the sleepers",T(*R))
print("NIGHT WATCH: fade the night drift (cross-section halves), and overall")
for (s0,s1,ex) in((21,31,38),(21,36,39),(1,12,15)):
    R=([],[])
    for d in range(day(2026,2,2),cut-2):
        w=((T0//86400+d)+3)%7
        if w>=4: continue
        a,m,e=d*D+s0,d*D+s1,d*D+ex; vol=np.nanstd(np.log(o[a-119:a+1]/o[a-120:a]),0)*(s1-s0)**.5; dr=np.log(o[m]/o[a])/(vol+1e-9); dv=v[a-120:a].sum(0)/5; i=np.flatnonzero(np.isfinite(dr)&(dv>=5e6)&np.isfinite(o[e]))
        if len(i)<8: continue
        s=i[np.argsort(dr[i])]; k=max(2,len(i)//4); x=o[e]/o[m]-1; R[0].append((x[s[:k]].mean()-x[s[-k:]].mean())/2-.0025); R[1].append(d//7)
    print((s0,s1,ex),T(*R))
