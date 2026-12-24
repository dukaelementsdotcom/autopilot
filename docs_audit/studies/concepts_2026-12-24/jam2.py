"""attempts to break JAMMED DOOR longs"""
from jam import *; import judge as JG
K={s:np.load(f"{F}/k5/{s}.npy",mmap_mode="r") for s in names}
def daily(z,s,delay,on=2.,off=1.,days=3,sd=1,stop=None,cond=None):
    """score read at 00:00 UTC only, traded `delay` 5-minute bars later on real 5-minute prices"""
    E=z["E"]; T=np.flatnonzero((E%288)==0); out=[]; pos={}
    for a in T:
        for j,c in enumerate(names):
            x=s[a,j]; k=K[c]; e=E[a]+delay
            if e+1>=len(k): continue
            px=float(k[e,O]); 
            if j in pos:
                p=pos[j]; seg=np.asarray(k[p[0]:e,Lw if sd>0 else Hh],float); adv=(1-np.nanmin(seg)/p[1]) if sd>0 else (np.nanmax(seg)/p[1]-1)
                if stop and adv>=stop: out.append((p[0],j,-stop-.0014-.0005,adv)); del pos[j]
                elif not np.isfinite(x) or x*sd<off or (e-p[0])>=days*288: out.append((p[0],j,sd*(px/p[1]-1)-.0014,adv)); del pos[j]
            if j not in pos and j!=b and np.isfinite(x) and x*sd>=on and px>0 and (cond is None or cond[a,j]): pos[j]=(e,px)
    return np.array(out)
if __name__=="__main__":
    for nm,p in (("2023-2024",F+"/concepts_explore.npz"),("2025-2026",F+"/concepts_judge.npz")):
        z=np.load(p); LV=z["LV"]; s=np.where(LV,z["door"],np.nan); print("==",nm); t=trades(p); L=t[t[:,1]>0]; x=L[:,3]-.0014; w=L[:,0]//2016
        o=np.argsort(-x); line("longs, best 1% of trades removed",np.delete(x,o[:len(x)//100]),np.delete(w,o[:len(x)//100])); bc=np.array([names[int(j)] for j in L[:,2]]); tot={c:x[bc==c].sum() for c in set(bc)}; top=sorted(tot,key=tot.get)[-3:]; line("longs, 3 best coins removed "+",".join(c[:-4] for c in top),x[~np.isin(bc,top)],w[~np.isin(bc,top)])
        d=np.unique(L[:,0]//288); print("   separate days",len(d),"| average coin over the same hours:",end=" ")
        r=np.nan_to_num(z["R8"]); ix={e:a for a,e in enumerate(z["E"])}; av=[np.prod([1+r[a][LV[a]].mean() for a in range(ix[q[0]],ix[q[0]]+int(q[5]))])-1 for q in L]; line("excess over the average coin, 0.14%",L[:,3]-np.array(av)-.0014,w)
        if "N" in z.files: N,M=z["N"],z["M"]
        else: q=np.load("/home/claude/inv/door_parts.npz"); N,M=q["N"],q["M"]
        lose=np.where(N>0,z["door"]/np.where(N>0,N,1),np.nan)
        # control: equally strong 3-day rise, but the door is NOT narrow
        ctl=np.where(LV&(N<=0)&(M>=1.),2.5,np.where(LV,0,np.nan)); nar=np.where(LV&(N>=1)&(M>=1.),2.5,np.where(LV,0,np.nan))
        for lab,sc in(("CONTROL strong rise, wide door",ctl),("strong rise, narrow door",nar)):
            np.savez("/tmp/c.npz",E=z["E"],LV=LV,R8=z["R8"],door=sc); q=trades("/tmp/c.npz"); q=q[q[:,1]>0]; line(lab,q[:,3]-.0014,q[:,0]//2016)
        for dl,lb in((1,"read 00:00, traded 00:05"),(24,"traded 02:00"),(120,"traded 10:00 (file delay)")):
            q=daily(z,s,dl); line(lb,q[:,2],q[:,0]//2016)
        q=daily(z,s,120,stop=.045); line("traded 10:00, stop 4.5%",q[:,2],q[:,0]//2016); print("      stopped",round(100*(q[:,3]>=.045).mean()),"%")
        q=daily(z,s,120,stop=.10); line("traded 10:00, stop 10%",q[:,2],q[:,0]//2016)
