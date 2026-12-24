"""is the narrow door the point, or is it only momentum? explore years only"""
from combo import *
z=np.load("/home/claude/inv/concepts_explore.npz"); SS={k:z[k] for k in KEYS}; LV=z["LV"]; E=z["E"]; wk=E//2016; yr=np.where(E<idx(2024,1,1),2023,2024); r=z["R8"]
import os
P="/home/claude/inv/door_parts.npz"
def parts(F,names,E,end):
    D=load(F,names,end); lose=np.full((len(E),len(names)),np.nan); nar=lose.copy(); mom=lose.copy()
    for j,s in enumerate(names):
        d=D[s]; lc=np.log(d["c"]); r12=np.full(len(lc),np.nan); r12[12:]=lc[12:]-lc[:-12]; b=d["b"]; ex=np.log(d["oi"]/(b[:,3]+b[:,6]))
        for a,e in enumerate(E):
            o=d["oi"][e-864:e]; p=np.exp(lc[e-864:e]); do=np.diff(o); add=np.where(np.isfinite(do)&(do>0),do,0); h=np.arange(e-4032,e,72); q=ex[h]; vol=np.nanstd(r12[e-2016:e])*24**.5
            if add.sum()>0 and np.isfinite(q).sum()>30 and np.isfinite(ex[e-12:e]).any(): lose[a,j]=np.clip((lc[e-1]-np.log(np.nansum(add*p[1:])/add.sum()))/vol,-3,3); nar[a,j]=(np.nanmean(ex[e-12:e])-np.nanmean(q))/(np.nanstd(q)+1e-9)
            mom[a,j]=(lc[e-1]-lc[e-865])/(vol*3**.5)
    return lose,nar,mom
if not os.path.exists(P): L,N_,M=parts("/home/claude/inv",coins("/home/claude/inv"),E,idx(2025,1,1)); np.savez(P,L=L,N=N_,M=M)
q=np.load(P); L,N_,M=q["L"],q["N"],q["M"]; rep=lambda nm,s,n=3,k=5:show(nm,held(s,LV,r,k,n),wk,yr,(2023,2024))
rep("plain 3-day momentum",M); rep("losers only, door ignored",L); rep("EXIT DOOR (narrow only)",L*np.maximum(N_,0)); rep("same, WIDE door",L*np.maximum(-N_,0)); rep("narrow door, no direction",np.maximum(N_,0)); rep("momentum x narrow",M*np.maximum(N_,0))
def hyst(sc,lv,r8,k=5,out=12,cost=COST):
    """a coin enters with the k strongest and leaves only when it is no longer among the `out` strongest"""
    T,J=sc.shape; H=np.zeros((T,J)); cur={1:[], -1:[]}
    for a in range(T):
        i=np.flatnonzero(lv[a]&np.isfinite(sc[a])); 
        if len(i)<2*out: H[a]=H[a-1] if a else 0; continue
        o=i[np.argsort(sc[a,i],kind="stable")]
        for sd,rk in((1,o[::-1]),(-1,o)): 
            keep=[c for c in cur[sd] if c in set(rk[:out])]; new=[c for c in rk[:k] if c not in keep]; cur[sd]=(keep+new)[:k] if len(keep)<=k else keep[:k]; H[a,cur[sd]]=sd*.5/k
    g=(H*np.nan_to_num(r8)).sum(1); tn=np.abs(np.diff(np.vstack([np.zeros(J),H]),axis=0)).sum(1); return g-tn*cost/2,g,tn,H
if __name__=="__main__":
    zc_=lambda x:np.array([np.nan_to_num(zx(np.where(l,v,np.nan))) for v,l in zip(x,LV)]); W={k:zc_(SS[k]) for k in KEYS}
    show("EXIT DOOR patient",hyst(SS["door"],LV,r),wk,yr,(2023,2024)); show("plain momentum patient",hyst(M,LV,r),wk,yr,(2023,2024))
    oth=W["reason"]+W["habit"]+W["weight"]
    show("door + 3 witnesses (sum) patient",hyst(np.where(LV,2*W["door"]+oth,np.nan),LV,r),wk,yr,(2023,2024)); show("door + no reason patient",hyst(np.where(LV,W["door"]+W["reason"],np.nan),LV,r),wk,yr,(2023,2024))
    vet=np.where(np.sign(W["door"])*(W["reason"]+W["habit"]+W["weight"])>0,W["door"],0); show("door, witnesses may veto, patient",hyst(np.where(LV,vet,np.nan),LV,r),wk,yr,(2023,2024)); show("door, witnesses may veto, 24h",held(np.where(LV,vet,np.nan),LV,r,5,3),wk,yr,(2023,2024))
