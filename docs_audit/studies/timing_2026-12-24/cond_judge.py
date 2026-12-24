from cond_wf import *; from scipy.stats import t as Tt
end=idx(2026,12,24); X=data(end); t0=time.time(); Y,nm,e,j=table(X,idx(2023,1,20)); print("rows",Y.shape,round(time.time()-t0),"s"); o,h,l,c=X["o"],X["h"],X["l"],X["c"]; one=np.ones(len(e),np.int64)
Lo,hl,_=play(e,j,one,o,h,l,c,.03,.03,96); Sh,hs,_=play(e,j,-one,o,h,l,c,.03,.03,96); p=wf(Y,e,Lo-Sh,qstart((2024,7),(2026,10)),end); np.savez("/home/claude/inv/cond_judge.npz",p=p,Lo=Lo,Sh=Sh,hl=hl,hs=hs,e=e,j=j)
q=np.where(e>=idx(2025,1,1),p,np.nan); O={}; YR=(2025,2026)
e2=np.minimum(e+1,len(o)-1); L2=play(e2,j,one,o,h,l,c,.03,.03,96)[0]-.0005; S2=play(e2,j,-one,o,h,l,c,.03,.03,96)[0]-.0005
for nm_,pc in(("CONDUCTOR",1),("CONDUCTOR SHARP",.1)):
    B=bar(p,e,pc); t=trade(q,B,e,j,Lo,Sh,(hl,hs),3); rep(nm_+" (3 open)",t,YR); w=t[:,0].astype(int)//2016; s=np.array([t[w==u,3].sum() for u in np.unique(w)]); O[nm_]=(float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1)),t[t[:,0]>=idx(2026,1,1),3].mean()); np.save("/home/claude/inv/"+nm_.replace(" ","_")+".npy",t)
    rep("   longs",t[t[:,2]>0],YR); rep("   shorts",t[t[:,2]<0],YR); rep("   10 open",trade(q,B,e,j,Lo,Sh,(hl,hs),10),YR); rep("   5 min late, worse price",trade(q,B,e,j,L2,S2,(hl,hs),3),YR)
r=0
for i,k in enumerate(sorted(O,key=lambda k:O[k][0])): r=max(r,min(1,O[k][0]*(2-i))); print(k,"p",round(O[k][0],4),"Holm",round(r,4),"PASS" if r<=.05 and O[k][1]>0 else "fail")
