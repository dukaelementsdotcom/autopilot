"""every past opening pushed through the live lane's own code on the study's minute prices"""
from door_minutes import *; sys.path.insert(0,"/home/claude/autopilot"); from rm import seoul as SE
E=events(); 
with ThreadPoolExecutor(12) as pool: B=list(pool.map(lambda e:bars(e[0],e[1]),E))
a_=[];b_=[];last={}
for e,b in zip(E,B):
    t,j,x,c=e
    if len(b)<100 or t-last.get(j,-1e12)<=48*3600: continue
    last[j]=t; fr=funding(j); s=short(b,fr,(t//3600+1)*3600,.05,.05,12,.001)
    if not s: continue
    at=int(t//3600+1)*3600; nm=str(X["names"][j]); bb=lambda n,g,a,z:[[k]*5 for k in range(49)] if g=="1H" else [[int(r[0]),*map(float,r[1:5])] for r in b[(b[:,0]>=a)&(b[:,0]<z)]]
    S=SE.fresh(t-9e4); S["waiting"]=[{"ex":"Upbit","c":nm,"seen":int(t),"t0":int(t),"plan":int(t)+60,"won":1500.,"btc":75e6}]; Q={nm:(1.,1.,0.,1e9,0.),"BTC":(5e4,5e4,0.,1e9,0.)}; S["waiting"][0]["won"]*=1 if not nm.startswith("1000") else 1/(1000000 if nm.startswith("1000000") else 1000); S["waiting"][0]["c"]=nm[7:] if nm.startswith("1000000") else nm[4:] if nm.startswith("1000") else nm
    for now in(at+120,at+13*3600): SE.follow(S,Q,now,bb,lambda n,a,z:float(fr[(fr[:,0]>a)&(fr[:,0]<=z),1].sum())); SE.enter(S,Q,now,bb)
    if S["closed"]: a_.append(S["closed"][0]["r"]); b_.append(s[0])
a_,b_=np.array(a_),np.array(b_); print("openings",len(a_),"live code",round(100*a_.mean(),3),"% study",round(100*b_.mean(),3),"% correlation",round(np.corrcoef(a_,b_)[0,1],5),"largest difference %",round(100*abs(a_-b_).max(),3),"same sign",round(np.mean(np.sign(a_)==np.sign(b_)),3))
