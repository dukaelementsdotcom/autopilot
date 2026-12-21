import sys,os,numpy as np,pandas as pd
p="/home/claude/autopilot/docs_audit/studies/fluid3_2026-12-22.py"; src=open(p).read().split("S, Z, FR, F8, rk = X.load(sys.argv[1], 60)")[0]; g={"__name__":"x","__file__":p}; exec(compile(src,"f","exec"),g); X,D,M,longs,held=(g[k] for k in("X","D","M","longs","held"))
T0=int(pd.Timestamp("2017-08-01",tz="UTC").timestamp()); NH=24*943; A,nm=[],[]
for f in sorted(os.listdir(sys.argv[1])):
    q=np.load(f"{sys.argv[1]}/{f}")
    if len(q)<1500: continue
    z=np.full((5,NH),np.nan); ix=((q[:,0]-T0)//3600).astype(int); ok=(ix>=0)&(ix<NH)&(q[:,5]>0); z[:,ix[ok]]=q[ok,1:6].T; A.append(z); nm.append(f[:-4])
A=np.array(A); v=A[:,4].reshape(len(nm),-1,24); dv=np.nansum(v,2); d2=dv.copy(); d2[np.isfinite(v).sum(2)<20]=np.nan; uni=pd.DataFrame(pd.DataFrame(d2.T).rolling(30,min_periods=30).mean().shift(1).values.T).rank(ascending=False).values<=24
Z0=np.zeros_like(A[:,0]); op,cl,fd=D.daily(A[:,0],A[:,3],Z0); G=D.signals(cl,fd); live=uni&np.isfinite(G["trend"])&np.isfinite(G["vol"]); H=held(longs(G,live)+2*M.weights(M.parts(G,dv,np.zeros_like(dv),live),G["vol"],live),.005,op); r=D.port(op,fd,H)[0][75:943]; b=nm.index("BTCUSDT"); r28=G["r28"][b][75:943]; q=np.where(r28>.05,0,np.where(r28<-.05,2,1)); y=pd.to_datetime((T0//86400+np.arange(75,943))*86400,unit="s").year
print("P 2017-20 book without calm shorts:",D.fmt(D.stats(r)),"rising %+.0f flat %+.0f falling %+.0f"%tuple(r[q==k].mean()*36500 for k in range(3)),[(int(k),round(((1+r[y==k]).prod()-1)*100)) for k in np.unique(y)])
