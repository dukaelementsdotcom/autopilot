import numpy as np, sys, time; sys.path.insert(0,'/tmp/council'); import sim as S
D_=int(sys.argv[1]) if len(sys.argv)>1 else 1
m,d,z=S.load('matrix.npz'); t0,nh,G=S.grid(m,d); out={}
for n,sd in(("long",1),("short",-1)):
    r,x,h,stp=S.outcome(t0,G,sd,delay=D_); out[n+"_r"],out[n+"_x"],out[n+"_h"]=r,x,h
np.savez("out%d.npz"%D_,t0=t0,nh=nh,row=G["row"],stp=stp,qv=G["qv"],O=G["O"],C=G["C"],**out)
Q=z["Q"]; np.save("Q.npy",Q)
q=G["qv"]; import pandas as pd
rk=(-np.nan_to_num(pd.DataFrame(q.T).rolling(720,min_periods=100).median().values.T,nan=-1)).argsort(0).argsort(0); liq=rk<40; np.save("liq.npy",liq)
yr=((t0+np.arange(nh)*3600)//86400); import datetime as dt; Y=np.array([ (dt.date(1970,1,1)+dt.timedelta(int(a))).year for a in yr]); np.save("Y.npy",Y)
b=m["coins"].index("BTC"); C=G["C"][b]; 
for y in range(2020,2027):
    s=(Y==y)[None,:]&liq
    print(y,*[f"{n}: hit {np.nanmean(out[n+'_h'][s&np.isfinite(out[n+'_r'])]):.3f} ret {np.nanmean(out[n+'_r'][s])*100:+.3f}% win>.12 {np.nanmean((out[n+'_r'][s&np.isfinite(out[n+'_r'])]>.0012)):.3f}" for n in("long","short")], "avg stop %.3f"%np.nanmean(stp[s]))
