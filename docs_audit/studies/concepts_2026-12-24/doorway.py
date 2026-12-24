"""two combinations through the door, explore years only"""
from door import *
DP="/home/claude/inv/dev.npy"
def deviation(F,names,E,LV,end):
    lc=np.stack([np.log(ff(np.load(f"{F}/k5/{s}.npy",mmap_mode="r")[:end][:,C_].astype(float),3)) for s in names],1); out=np.full(LV.shape,np.nan)
    for a,e in enumerate(E):
        g=lc[e-1-12*np.arange(336,-1,-1)]; X=np.diff(g,axis=0); J=np.flatnonzero(np.isfinite(X).all(0)&LV[a])
        if len(J)<12: continue
        X=X[:,J]; Z=(X-X.mean(0))/(X.std(0)+1e-12); cr=Z.T@Z/336; np.fill_diagonal(cr,-9)
        for q,j in enumerate(J): ch=X[:,np.argsort(-cr[q])[:6]].mean(1); be=(X[:,q]*ch).mean()/(ch**2).mean(); u=X[:,q]-be*ch; out[a,j]=u[-8:].sum()/(u[:-8].std()*8**.5+1e-12)
    return out
if not os.path.exists(DP): np.save(DP,deviation("/home/claude/inv",coins("/home/claude/inv"),E,LV,idx(2025,1,1)))
zc_=lambda x:np.array([np.nan_to_num(zx(np.where(l,v,np.nan))) for v,l in zip(x,LV)]); W={k:zc_(SS[k]) for k in KEYS}
dev=np.load(DP); w=lambda x:np.where(LV,x,np.nan); N1=np.clip(N_,-3,3)
if __name__=="__main__":
    Y=(2023,2024); o=W["habit"]+W["weight"]+W["reason"]
    for nm,s in (("choir deviation alone (follow)",dev),("DOOR DECIDES: narrow goes on, wide returns",dev*N1),("   narrow part only",dev*np.maximum(N1,0)),("   wide part only (returns)",dev*np.minimum(N1,0)),("WITNESSES IN THE DOORWAY",o*np.maximum(N1,0)),("DOOR DECIDES + EXIT DOOR",None)):
        if s is None: s=zc_(w(dev*N1))+W["door"]
        show(nm+" 24h",held(w(s),LV,r,5,3),wk,yr,Y); show(nm+" patient",hyst(w(s),LV,r),wk,yr,Y)
