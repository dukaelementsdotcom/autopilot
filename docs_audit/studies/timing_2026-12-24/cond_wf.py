"""walk forward: a new model every quarter, trained on everything before it (8 h gap); the bar = a high percentile of the scores of the last 90 days (all made before the call); trades one by one with at most `mx` open at a time"""
from cond import *
def qstart(a,b):
    out=[];y,m=a
    while (y,m)<=b: out.append(idx(y,m)); m+=3; y,m=(y+1,1) if m>12 else (y,m)
    return out
def wf(Y,e,y,Q,end,seeds=(1,2,3)):
    p=np.full(len(e),np.nan)
    for a,b in zip(Q,Q[1:]+[end]):
        tr=e<a-97; te=(e>=a)&(e<b); q=tr&np.isfinite(y); lim=np.nanpercentile(np.abs(y[q]),99.5); D=lgb.Dataset(Y[q],np.clip(y[q],-lim,lim),free_raw_data=False); p[te]=np.mean([lgb.train({**P,"seed":s},D,300).predict(Y[te]) for s in seeds],0); print("  quarter from",time.strftime("%Y-%m",time.gmtime(T0+a*300)),"trained on",int(q.sum()),flush=True)
    return p
def bar(p,e,pc,days=90):
    """for every day the percentile of |score| over the `days` before that day"""
    d=e//288; u=np.unique(d); B=np.full(u.max()+1,np.nan); o=np.argsort(d,kind="stable"); ds=d[o]; ab=np.abs(p[o])
    for x in u:
        a,b=np.searchsorted(ds,x-days),np.searchsorted(ds,x); v=ab[a:b]; v=v[np.isfinite(v)]
        if len(v)>20000: B[x]=np.percentile(v,100-pc)
    return B[d]
def trade(p,B,e,j,L,S,held,mx,gap=96):
    """in time order, strongest first; at most mx open; a coin at most once per 8 h"""
    q=np.flatnonzero((np.abs(p)>=B)&np.isfinite(L)&np.isfinite(S)); q=q[np.lexsort((-np.abs(p[q]),e[q]))]; op=[]; last={}; out=[]
    for i in q:
        op=[x for x in op if x>e[i]]
        if len(op)>=mx or e[i]-last.get(j[i],-9999)<gap: continue
        sd=1 if p[i]>0 else -1; r=L[i] if sd>0 else S[i]; h=held[0 if sd>0 else 1][i]; op.append(e[i]+h); last[j[i]]=e[i]; out.append((e[i],j[i],sd,r,h))
    return np.array(out)
def rep(tag,t,Y_):
    if len(t)<20: print(tag,len(t)); return
    e,r=t[:,0].astype(int),t[:,3]; a=tw(r,e); d=dayt(r,e); y=[(v,int(((e>=idx(v,1))&(e<idx(v+1,1))).sum()),round(100*float(r[(e>=idx(v,1))&(e<idx(v+1,1))].mean()),2)) for v in Y_ if ((e>=idx(v,1))&(e<idx(v+1,1))).any()]
    print(f"{tag:34s} trades {len(t):5d} on {d[0]:3d} days, long {100*(t[:,2]>0).mean():.0f}%, won {100*(r>0).mean():.0f}%, net {100*r.mean():+.3f}% a trade, wk-t {a[2]:+.2f}, day-mean {100*d[1]:+.2f}% (t {d[2]:+.2f}), held {t[:,4].mean()/12:.1f} h, {y}",flush=True)
if __name__=="__main__":
    z=np.load("/home/claude/inv/cond_ex.npz"); Y,e,j=z["Y"],z["e"],z["j"]; end=idx(2025,1,1); X=data(end); o,h,l,c=X["o"],X["h"],X["l"],X["c"]; one=np.ones(len(e),np.int64); Lo,hl,_=play(e,j,one,o,h,l,c,.03,.03,96); Sh,hs,_=play(e,j,-one,o,h,l,c,.03,.03,96)
    p=wf(Y,e,Lo-Sh,qstart((2023,10),(2024,10)),end); np.savez("/home/claude/inv/cond_wf24.npz",p=p,Lo=Lo,Sh=Sh,hl=hl,hs=hs); chk=e>=idx(2024,1,1)
    for pc in(1,.5,.2,.1):
        B=bar(p,e,pc)
        for mx in(3,10,99): t=trade(np.where(chk,p,np.nan),B,e,j,Lo,Sh,(hl,hs),mx); rep(f"top {pc}%, at most {mx} open",t,(2024,))
