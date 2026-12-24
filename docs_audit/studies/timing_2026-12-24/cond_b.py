"""the live version on 2025-2026 (information only) and the model file for the paper lane"""
from cond_wf import *
end=idx(2026,12,24); X=data(end); Y,nm,e,j=table(X,idx(2023,1,20)); ex=np.load("/home/claude/inv/cond_judge.npz"); Lo,Sh,H_=ex["Lo"],ex["Sh"],(ex["hl"],ex["hs"]); assert (ex["e"]==e).all()
bad=("oi_","moi_"); drop={"narrow","mnarrow","lose","door","fresh","trapup","trapdn","lean2","lean2_1h"}; keep=[i for i,n in enumerate(nm) if not n.startswith(bad) and n not in drop]; Y=Y[:,keep]; nm=[nm[i] for i in keep]
p=wf(Y,e,Lo-Sh,qstart((2024,7),(2026,10)),end,seeds=(1,)); np.savez("/home/claude/inv/cond_b.npz",p=p); q=np.where(e>=idx(2025,1,1),p,np.nan)
for pc in(2,1): 
    t=trade(q,bar(p,e,pc),e,j,Lo,Sh,H_,3); rep(f"LIVE VERSION top {pc}%",t,(2025,2026)); np.save(f"/home/claude/inv/cond_b_{pc}.npy",t)
