from cond import *
end=idx(2025,1,1); X=data(end); t=time.time(); Y,nm,e,j=table(X,idx(2023,1,20)); print("rows",Y.shape,"seconds",round(time.time()-t)); np.savez("/home/claude/inv/cond_ex.npz",Y=Y,e=e,j=j,nm=np.array(nm))
tr=e<idx(2024,1,1)-96; te=e>=idx(2024,1,1); print("train",tr.sum(),"check",te.sum())
def report(tag,sc,s,res,e,j):
    for pc in(5,1,.2,.05):
        b=np.nanpercentile(sc,100-pc); q=(sc>=b)&np.isfinite(res)
        # one coin at most once per 8 h
        o=np.flatnonzero(q); o=o[np.lexsort((j[o],e[o]))]; last={}; k=[]
        for i in o:
            if e[i]-last.get(j[i],-999)>=96: last[j[i]]=e[i]; k.append(i)
        k=np.array(k); a=tw(res[k],e[k]); d=dayt(res[k],e[k]); print(f"   {tag} top {pc}%: trades {a[0]:5d} ({a[0]/366:.1f} a day, {d[0]} days) long {100*(s[k]>0).mean():.0f}% net {100*a[1]:+.3f}% won {100*a[3]:.0f}% wk-t {a[2]:+.2f} day-mean {100*d[1]:+.2f}%",flush=True)
for T,S,lim in((.015,.015,96),(.01,.02,96),(.03,.03,96)):
    L,Sh=outcomes(X,e,j,T,S,lim); m1=fit(Y[tr],L[tr]-Sh[tr]); p=m1.predict(Y[te]); s=np.where(p>0,1,-1); res=np.where(p>0,L[te],Sh[te]); ok=np.isfinite(res); print(f"exits +{100*T:g}/-{100*S:g}: average trade {100*np.nanmean(np.r_[L[te],Sh[te]]):+.3f}%  correlation of forecast {np.corrcoef(p[ok],(L-Sh)[te][ok])[0,1]:+.3f}"); report("",np.abs(p),s,res,e[te],j[te]); imp=np.argsort(-m1.feature_importance("gain"))[:12]; print("   uses most:",", ".join(nm[i] for i in imp))
