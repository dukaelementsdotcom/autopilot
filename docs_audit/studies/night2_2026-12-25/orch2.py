from orchestra import *
def smooth(p,e,j,J,hl,step=24):
    """rank within the hour, then an average over the same clock hour of the days before (half-life hl days); a coin not seen for a day starts fresh"""
    d=pd.DataFrame({"e":e,"p":p}); rk=(d.groupby("e").p.rank(pct=True)-.5).values.astype("float32"); 
    if hl<=0: return rk
    a=1-.5**(1/hl); M=np.full((24,J),np.nan,"float32"); last=np.full((24,J),-10**6); out=np.full(len(p),np.nan,"float32")
    for u in np.unique(e):
        pass
    st=np.flatnonzero(np.r_[True,e[1:]!=e[:-1]]); st=np.r_[st,len(e)]
    for x,yv in zip(st[:-1],st[1:]):
        t=e[x]; h=t%24; jj=j[x:yv]; v=rk[x:yv]; m=M[h,jj]; ok=(t-last[h,jj]<=48)&np.isfinite(m); nv=np.where(ok,(1-a)*np.where(ok,m,0)+a*v,v); nv=np.where(np.isfinite(v),nv,np.nan); M[h,jj]=nv; last[h,jj]=t; out[x:yv]=nv
    return out
if __name__=="__main__":
    Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); n=len(O["o"]); U=fundpanel(names,a0,n); qs=quarters((2023,1),(2024,10),a0); end=hr("2025-01-01",a0); m=int((e<end).sum()); e,j=e[:m],j[:m]; vol=np.maximum(Y[:m,nm.index("own_vol")]*24**.5,.015); Y=np.array(Y[:m]); al=list(range(len(nm))); R={}
    f24=fwd(O,e,j,24)
    for hz in(24,48,72,168):
        g=f"/home/claude/inv/orch24_h{hz}.npy"
        if os.path.exists(g): p=np.load(g)
        else: f=fwd(O,e,j,hz); y=np.clip(demean(np.where(e+hz+2<end,f,np.nan),e)/(vol*(hz/24)**.5),-3,3).astype("float32"); p=wf(Y,al,e,y,a0,qs,end,hz=hz); np.save(g,p)
        R[hz]=smooth(p,e,j,len(names),0); c=ic(p,f24,e); print(f"== target {hz} h: rank correlation with the next day {c.mean():+.4f}",flush=True)
        for hl in(0,2): 
            for stay in(.4,.6): rep_(f"target {hz}h, memory {hl}d, stay {stay}",basket(smooth(p,e,j,len(names),hl),e,j,a0,O,U,0,.2,stay))
    for tag,w in(("24+72",{24:1,72:1}),("all four",{24:1,48:1,72:1,168:1})):
        b=sum(R[k]*v for k,v in w.items()); 
        for hl in(0,2,4):
            for fr,stay in((.2,.4),(.2,.6),(.1,.4)): rep_(f"mix {tag}, memory {hl}d, {fr}/{stay}",basket(smooth(b,e,j,len(names),hl),e,j,a0,O,U,0,fr,stay))
