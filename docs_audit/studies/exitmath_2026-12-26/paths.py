import sys; sys.path[:0]=["../onepercent_2026-12-25","../outside_2026-12-25"]; import os; os.chdir("../onepercent_2026-12-25"); from minutes import *; import minutes as MM
names=[str(x) for x in load()["names"]]; MM.FT=FT={s:DM.funding(names.index(s)) for s in BIG}; Z=pickle.load(open("/home/claude/op/min_300.pkl","rb")); out=[]; N=2880
for x,z in Z:
    t,j,s=int(x[0]),int(x[1]),x[2]
    if s>0: continue
    tp,sl,hz=EXS[next(e for (ss,e) in [ACTS[x[6]]])]; t0=(t+1)*H+T0+300; ds=days(t0,4 if hz==48 else 3); b=np.vstack([DM.day(names[j]+"USDT",d) for d in ds]); i=np.searchsorted(b[:,0],t0); n=min(int(((t+1)*H+T0+hz*3600-b[i,0])//60)+1,len(b)-i,N); q=b[i:i+n]; z0=int(pd.Timestamp(ds[0]).timestamp()); M=np.vstack([tenday(d) for d in ds]); m=np.clip(((q[:,0]-z0)//60).astype(int),0,len(M)-1); sh=np.nanmean(M[m]/M[m[0]],1)
    f=DM.funding(j); fu=np.array([f[(f[:,0]>q[0,0])&(f[:,0]<=u),1].sum() for u in q[::60,0]]).repeat(60)[:n]; ft=np.zeros(len(q[::60]))
    for bb in BIG: g=FT[bb]; ft+=np.array([g[(g[:,0]>q[0,0])&(g[:,0]<=u),1].sum() for u in q[::60,0]])/10
    out.append((t*H+T0,names[j],tp,sl,hz,np.c_[q[:,1:4]/q[0,1],sh,fu-ft.repeat(60)[:n]].astype("f8"),float(sum(z))))
pickle.dump(out,open("/home/claude/op/exit_paths.pkl","wb")); print(len(out),"shorts")
