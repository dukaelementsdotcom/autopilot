from customs_explore import *
def fwd(O,e,j,h): o=np.log(O["o"]); x=np.full(len(e),np.nan,"float32"); q=e+1+h<len(o); x[q]=o[e[q]+1+h,j[q]]-o[e[q]+1,j[q]]; return x
def demean(x,e): ok=np.isfinite(x); n=e.max()+1; s=np.bincount(e[ok],x[ok],n)/np.maximum(np.bincount(e[ok],minlength=n),1); return x-s[e]
def opens(a0,names):
    X=load(); full=[str(x) for x in X["names"]]; ix=[full.index(s) for s in names]; return {k:X[k][a0:][:,ix].copy() for k in "ohlc"}
def ic(p,x,e):
    d=pd.DataFrame({"p":p,"x":x,"e":e}).dropna(); d["p"]=d.groupby("e").p.rank(pct=True); d["x"]=d.groupby("e").x.rank(pct=True); g=d.groupby("e"); c=g.apply(lambda q:np.corrcoef(q.p,q.x)[0,1] if len(q)>20 else np.nan); return c
def legs(p,e,j,a0,hour,k,every=24):
    """rows of the k best and k worst at each decision hour"""
    q=np.flatnonzero(np.isfinite(p)&((e+a0)%every==hour)); q=q[np.lexsort((p[q],e[q]))]; u,s,c=np.unique(e[q],return_index=True,return_counts=True); lo=[];hi=[]
    for a,n in zip(s,c):
        if n<4*k+10: continue
        lo.append(q[a:a+k]); hi.append(q[a+n-k:a+n])
    return np.array(hi),np.array(lo)
def pair(tag,hi,lo,RL,RS,e,a0,cost=.002):
    r=(np.nanmean(RL[hi],1)+np.nanmean(RS[lo],1))/2-cost; t=e[hi[:,0]]+a0; ok=np.isfinite(r); r,t=r[ok],t[ok]; w=pd.Series(r).groupby(t//168).sum(); y=pd.to_datetime(t*H+T0,unit="s").year; g=np.log(np.maximum(1+3*r,.01)); print(f"{tag:58s} n {len(r)} days {len(np.unique(t//24))} won {100*(r>0).mean():.0f}% net {100*r.mean():+.3f}% t {w.mean()/w.std(ddof=1)*len(w)**.5:+.2f} growth 30%x10 {100*g.mean():+.2f}% long {100*np.nanmean(RL[hi]):+.2f} short {100*np.nanmean(RS[lo]):+.2f} | {[(int(a),round(100*r[y==a].mean(),2)) for a in sorted(set(y))]}",flush=True)
if __name__=="__main__":
    Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); qs=quarters((2023,1),(2024,10),a0); end=hr("2025-01-01",a0); own=[i for i,n in enumerate(nm) if n.startswith("own_")]; m=int((e<end).sum()); e,j,L,S=e[:m],j[:m],L[:m],S[:m]; f12,f24=fwd(O,e,j,12),fwd(O,e,j,24); R10L,_=outcome(e+1,j,1.,O["o"],O["h"],O["l"],O["c"],.10,.05,24); R10S,_=outcome(e+1,j,-1.,O["o"],O["h"],O["l"],O["c"],.10,.05,24); Y=np.array(Y[:m]); fs=np.expm1(f24),-np.expm1(f24)
    for hz,f in((24,f24),(12,f12)):
        y=np.clip(demean(np.where(e+hz+2<end,f,np.nan),e),-.2,.2).astype("float32")
        for tag,cols in(("BORDERS",list(range(len(nm)))),("own only",own)):
            p=wf(Y,cols,e,y,a0,qs,end,hz=hz); np.save(f"/home/claude/inv/seesaw24_{hz}_{tag.split()[0]}.npy",p); c=ic(p,f24,e); c=c[c.index%24==c.index[0]%24]; print(f"== {tag} target {hz} h: rank correlation with the next 24 h {c.mean():+.4f} (t over days {c.mean()/c.std()*len(c)**.5:+.1f})")
            for hour in(0,8,16):
                for k in(1,3):
                    hi,lo=legs(p,e,j,a0,hour,k); pair(f"{tag} {hz}h target, {hour}:00, {k}+{k}, 24 h no stop",hi,lo,*fs,e,a0); pair(f"{tag} {hz}h target, {hour}:00, {k}+{k}, 10/5/24",hi,lo,R10L,R10S,e,a0)
