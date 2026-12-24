"""the Wide Door exam, opened once"""
import sys,glob,os; sys.path[:0]=["/home/claude/autopilot/docs_audit/studies/concepts_2026-12-24"]; import numpy as np; from scipy.stats import t as Tt
from concepts import idx; F="/home/claude/inv/wide/"; G0=idx(2025,1,1); END=idx(2026,12,1)
def load():
    fs=sorted(glob.glob(F+"*.npz")); Z=[np.load(f) for f in fs]; nm=[os.path.basename(f)[:-9] for f in fs]; n=(END-G0)//96+10; SC=np.stack([z["sc"][:n] for z in Z],1); LV=np.stack([z["lv"][:n] for z in Z],1); PX=np.full((n,len(Z)),np.nan); K=[]
    for q,z in enumerate(Z): k=z["k"]; K.append(k); PX[:,q]=k[np.arange(n)*96+1,0]
    return nm,SC,LV,PX,K
def trades(SC,LV,PX,K,on=2.,off=1.,mx=9):
    out=[]; T=(END-G0)//96
    for j in range(SC.shape[1]):
        s=np.where(LV[:,j],SC[:,j],np.nan); a=0
        while a<T:
            if np.isfinite(s[a]) and s[a]>=on and PX[a,j]>0:
                b=a+1
                while b<len(s)-1 and b-a<mx and np.isfinite(s[b]) and s[b]>=off: b+=1
                px=PX[b,j] if PX[b,j]>0 else K[j][:b*96+2,3][K[j][:b*96+2,3]>0][-1]; seg=K[j][a*96+1:b*96+1]
                with np.errstate(all="ignore"): out.append((G0+a*96,j,px/PX[a,j]-1,b-a,1-np.nanmin(seg[:,2])/PX[a,j],np.nanmax(seg[:,1])/PX[a,j]-1,s[a]))
                a=b
                if a<T and np.isfinite(s[a]) and s[a]>=on and b<len(s)-1 and False: continue
            else: a+=1
    return np.array(out)
def line(nm,x,w):
    u=np.unique(w); s=np.array([x[w==k].sum() for k in u]); t=s.mean()/s.std(ddof=1)*len(s)**.5; print(f"{nm:40s} n {len(x):5d} mean {100*x.mean():+.2f}% median {100*np.median(x):+.2f}% won {100*(x>0).mean():.0f}% weekly t {t:+.2f} p {Tt.sf(t,len(s)-1):.4f}",flush=True); return t
if __name__=="__main__":
    nm,SC,LV,PX,K=load(); t=trades(SC,LV,PX,K); e=t[:,0].astype(int); w=e//2016; a=(e-G0)//96; R=np.full(PX.shape,np.nan); R[:-1]=PX[1:]/PX[:-1]-1; R[~LV]=np.nan; av=np.nan_to_num(np.nanmean(np.clip(R,-1,1),1)); cu=np.r_[0,np.cumsum(np.log1p(av))]; m=np.exp(cu[a+t[:,3].astype(int)]-cu[a])-1
    print("coins",len(nm),"with a trade",len(np.unique(t[:,1])),"trades",len(t),"mean hold h",round(8*t[:,3].mean(),1),"separate days",len(np.unique(e//288)),"of",(END-G0)//288)
    line("THE WIDE DOOR, after 0.25%",t[:,2]-.0025,w); line("  after 0.14%",t[:,2]-.0014,w); line("  above the average live new coin, 0.25%",t[:,2]-m-.0025,w)
    for y in(2025,2026): q=(e>=idx(y,1,1))&(e<idx(y+1,1,1)); line(f"  {y}",t[q,2]-.0025,w[q])
    x=t[:,2]-.0025; o=np.argsort(-x)[len(x)//100:]; line("  without the best 1% of trades",x[o],w[o]); print("  dips of 9% or more against us before the exit",round(100*(t[:,4]>=.09).mean()),"%  4.5% or more",round(100*(t[:,4]>=.045).mean()),"% | rises of 1% or more first",round(100*(t[:,5]>=.01).mean()),"%")
    np.savez("/home/claude/inv/WIDE.npz",t=t,nm=np.array(nm),av=av)
