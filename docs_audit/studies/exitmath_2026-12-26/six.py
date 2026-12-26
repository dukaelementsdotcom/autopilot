src=open("/tmp/sh/exact.py").read().split("R=[]")[0].replace("X=Z.feed(","X={} and Z.feed("); exec(src); import numpy as np,pickle
a0=min(s[0] for s in sig)//M*M; TB={c:{x[0]:x[1] for x in bars(c,a0,now//M*M)} for c in Z.TEN}; out=[]
for t,c,sure in sig:
    t0=t//M*M+M; hour=t//H*H; B=[x for x in bars(c,t0,min(now//M*M,hour+24*H+M))]; n=len(B); sh=np.array([np.mean([TB[k].get(x[0],np.nan)/TB[k][B[0][0]] for k in Z.TEN]) for x in B]); sh=np.where(np.isfinite(sh),sh,1.0)
    fu=np.zeros(n); q=[[(int(y["fundingTime"])//1000,float(y["fundingRate"]),w) for y in I.get("history-fund-rate",symbol=k+"USDT",pageSize=100)] for k,w in [(c,1.)]+[(k,-.1) for k in Z.TEN]]
    for L in q:
        for u,v,w in L:
            if u>t: fu+=w*v*np.array([x[0]>=u for x in B])
    e=B[0][1]; out.append((t,c,.10,.08,24,np.c_[[[x[1]/e,x[2]/e,x[3]/e] for x in B],sh,fu].astype("f8"),n>=1439))
pickle.dump(out,open("/tmp/sh/six.pkl","wb")); print([(x[1],len(x[5]),x[6]) for x in out])
