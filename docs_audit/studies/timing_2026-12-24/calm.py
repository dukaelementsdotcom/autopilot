from remedy import *
z=np.load("/home/claude/inv/cond_ex.npz"); Y,e,j,nm=z["Y"],z["e"],z["j"],[str(x) for x in z["nm"]]; w=np.load("/home/claude/inv/cond_wf24.npz"); X=data(idx(2025,1,1)); o,h,l,c=X["o"],X["h"],X["l"],X["c"]; one=np.ones(len(e),np.int64); chk=e>=idx(2024,1,1); p0=np.where(chk,w["p"],np.nan); fr=np.nan_to_num(Y[:,nm.index("busy")])>1.; M=walk(p0,bar(w["p"],e,1),e,j,X,strike=96,skip=fr); busyd=set((M[:,0]//288).astype(int)); silent=np.array([(x//288) not in busyd for x in e]); calm=Y[:,nm.index("mvolup")]<=1.; print("Conductor days",len(busyd),"silent rows share",round(silent[chk].mean(),2),"calm rows share",round(calm[chk].mean(),2))
def shortbar(p,e,pc,days): return bar_n(p,e,pc,days)
def bar_n(p,e,pc,days):
    d=e//288; u=np.unique(d); B=np.full(u.max()+1,np.nan); st=np.searchsorted(d,np.arange(u.max()+2)); ab=np.abs(p)
    for x in u:
        v=ab[st[max(x-days,0)]:st[x]]; v=v[np.isfinite(v)]
        if len(v)>3000: B[x]=np.percentile(v,100-pc)
    return B[d]
g=np.argsort(e,kind="stable"); assert (np.diff(e)>=0).all()
def demean(v): 
    u,i=np.unique(e,return_inverse=True); ok=np.isfinite(v); s=np.bincount(i[ok],v[ok],len(u)); n=np.bincount(i[ok],minlength=len(u)); return v-(s/np.maximum(n,1))[i]
Q=qstart((2023,10),(2024,10)); end=idx(2025,1,1); 
for T,S in((.015,.015),(.01,.02)):
    Lo=play(e,j,one,o,h,l,c,T,S,96)[0]; Sh=play(e,j,-one,o,h,l,c,T,S,96)[0]; D=Lo-Sh
    for form in("A whole result","B choice of coin"):
        y=np.where(calm,D if form[0]=="A" else demean(np.where(np.isfinite(D),D,np.nan)),np.nan); p=wf(Y,e,y,Q,end,seeds=(1,)); np.save(f"/home/claude/inv/calm_{form[0]}_{int(T*1000)}.npy",p)
        for pc in(1,.3): t=walk(np.where(chk&silent&calm,p,np.nan),bar_n(np.where(calm,p,np.nan),e,pc,14),e,j,X,mx=3,strike=96,T=T,S=S); rep(f"{form} +{100*T:g}/-{100*S:g} top {pc}%",t,(2024,))
for pc in(1,.3): t=walk(np.where(chk&silent,w["p"],np.nan),bar_n(w["p"],e,pc,5),e,j,X,mx=3,strike=96,skip=fr); rep(f"C Conductor, 5-day bar, top {pc}%",t,(2024,))
