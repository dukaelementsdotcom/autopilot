"""the live lane's own reading (rm/sheriff.py) against the study's, on past moments shown to it in the price relay's form"""
from shield import *; import datetime as dt
sys.path.insert(0,"/home/claude/autopilot"); from rm import sheriff as SF
X=load(); D=deep(); names=[str(x) for x in X["names"]]; cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); D["surge"]=(cv[D.i,D.j]-cv[D.i-24,D.j])/np.maximum((cv[D.i-24,D.j]-cv[D.i-96,D.j])/3,1); col=SF.model()["columns"]; d=D[(D.t>=ts("2025-01-01"))&np.isfinite(D.crowd)&np.isfinite(D.g0)]; d=d.iloc[np.random.default_rng(5).choice(len(d),500,replace=False)]; ds=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%d"); nn=lambda v:None if v is None or not np.isfinite(v) else float(v); E=[];A=[];same=0;tot=0;P1=[];P2=[]
for q in d.itertuples():
    i,j=q.i,q.j; hour=(i+1)*H+T0; c=X["c"][:,j]; K=[[int(a*H+T0),*(float(X[x][a,j]) for x in"ohlc"),float(X["v"][a,j]/c[a]),float(X["b"][a,j]/c[a])] for a in range(i-94,i+1) if np.isfinite(c[a])]
    m=np.vstack([np.load(f) for b in(86400,0) for f in [f"/home/claude/op/me/{names[j]}_{ds(hour-60-b)}.npy"] if os.path.exists(f)]); M=[[int(r[0]),nn(r[2]),nn(r[5]),nn(r[3]),nn(r[4]),nn(r[6])] for r in m if r[0]<=hour]
    e=SF.events(K,hour); tot+=1; same+=bool(e and abs(e[0]-q.step)<1e-9)
    W={"c7":lambda x:x/c[i-168]-1 if c[i-168]>0 else None,"high":float(np.nanmax(X["h"][max(0,i-720):i+1,j])),**{n:nn(getattr(q,n)) for n in("btc24","btc7","mid24","mid7","ups24","ups72","downs24","downs72")}}; r=SF.readings(K,M,hour,q.step,W); r["midcrowd"]=nn(q.midcrowd); r["relcrowd"]=nn(q.relcrowd); a=[r[n] for n in col]; b=[nn(getattr(q,n)) for n in col]; A.append([np.nan if v is None else v for v in a]); E.append([np.nan if v is None else v for v in b]); P1.append(SF.predict(a)); P2.append(SF.predict(b))
A,E,P1,P2=map(np.array,(A,E,P1,P2)); print("same step",same,"of",tot)
for k,n in enumerate(col):
    f=np.isfinite(A[:,k])&np.isfinite(E[:,k]); err=np.abs(A[f,k]-E[f,k])/(np.std(E[f,k])+1e-12); print(f"  {n:12s} known in both {f.sum()}, only study {(np.isfinite(E[:,k])&~np.isfinite(A[:,k])).sum()}, middle difference {np.median(err):.4f} of its own spread, 95% {np.quantile(err,.95):.3f}")
b1,b2=P1.max(1),P2.max(1); print("best prediction: correlation %.4f, middle difference %.3f%%; wishes of 1%%: study %d, lane %d, both with the same trade %d"%(np.corrcoef(b1,b2)[0,1],100*np.median(abs(b1-b2)),(b2>=.01).sum(),(b1>=.01).sum(),((b1>=.01)&(b2>=.01)&(P1.argmax(1)==P2.argmax(1))).sum()))
