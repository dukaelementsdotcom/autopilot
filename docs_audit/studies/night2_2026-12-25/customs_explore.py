from customs import *
def loadall():
    Y=np.load("/home/claude/inv/customs_Y.npy",mmap_mode="r"); w=np.load("/home/claude/inv/customs.npz"); return Y,[str(x) for x in w["nm"]],w["e"],w["j"],w["L"],w["S"],[str(x) for x in w["names"]],int(w["a0"])
def bars(p,e,pc,days=60):
    d=e//24; ab=np.abs(p); out=np.full(d.max()+1,np.nan); st=np.searchsorted(d,np.arange(d.max()+2))
    for x in np.unique(d[np.isfinite(p)]):
        v=ab[st[max(x-days,0)]:st[x]]; v=v[np.isfinite(v)]
        if len(v)>10000: out[x]=np.percentile(v,100-pc)
    return out[d]
def picks(p,e,j,B,mx,hz=12):
    """strongest first, at most mx at a time, a coin once per hz hours"""
    q=np.flatnonzero(np.abs(p)>=B); q=q[np.lexsort((-np.abs(p[q]),e[q]))]; op=[];last={};out=[]
    for i in q:
        t=e[i]; op=[x for x in op if x>t]
        if len(op)>=mx or t-last.get(j[i],-99)<hz: continue
        op.append(t+hz); last[j[i]]=t; out.append(i)
    return np.array(out,int)
def stat(tag,ix,p,e,j,L,S,a0,cost=.002,extra=""):
    if len(ix)<30: print(f"{tag:46s} n {len(ix)}"); return
    r=np.where(p[ix]>0,L[ix],S[ix]).astype(float)-cost; q=np.isfinite(r); ix,r=ix[q],r[q]; t=e[ix]+a0; w=pd.Series(r).groupby(t//168).sum(); y=pd.to_datetime(t*H+T0,unit="s").year; g=np.log(np.maximum(1+3*r,.01)); wd=len(np.unique(t//24))
    print(f"{tag:46s} n {len(r):5d} days {wd:4d} long {100*(p[ix]>0).mean():.0f}% won {100*(r>0).mean():.0f}% net {100*r.mean():+.2f}% t {w.mean()/w.std(ddof=1)*len(w)**.5:+.2f} growth/trade 30%x10 {100*g.mean():+.2f}% | {[(int(a),round(100*r[y==a].mean(),2)) for a in sorted(set(y))]} {extra}",flush=True)
def table(tag,p,e,j,L,S,a0):
    for pc in(3,1,.3,.1):
        for mx in(1,3): stat(f"{tag} top {pc}% max {mx}",picks(p,e,j,bars(p,e,pc),mx),p,e,j,L,S,a0)
if __name__=="__main__":
    Y,nm,e,j,L,S,names,a0=loadall(); y=((L-S)/2).astype("float32"); qs=quarters((2023,1),(2024,10),a0); end=hr("2025-01-01",a0); own=[i for i,n in enumerate(nm) if n.startswith("own_")]; m=e<end; Y=np.array(Y[:m.sum()]); e,j,L,S,y=[v[:m.sum()] for v in(e,j,L,S,y)]
    for tag,cols in(("BORDERS",list(range(len(nm)))),("own only",own)):
        p=wf(Y,cols,e,y,a0,qs,end); np.save(f"/home/claude/inv/customs_p24_{tag.split()[0]}.npy",p); table(tag,p,e,j,L,S,a0)
