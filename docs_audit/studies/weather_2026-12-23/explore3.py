from lib import *
W,v=load(CUT); X=q2(rel(table(W,v,every=12)),W); st=1609459200
for h in (1,3): X[f"wf{h}"]=forecast(X,h,st,alpha=A)
X["wfr"]=X.wf1-X.stop; s2=st+365*DAY; tot=0
for side in (1,-1):
    y,ret,_=barrier(W,X,side); a=odds(X,BASE,y,s2); b=odds(X,BASE+["wf1","wf3"],y,s2); ok=np.isfinite(y)&np.isfinite(a)&np.isfinite(b); g=(ll(y,a)-ll(y,b))[ok]; m,lo,hi,p=boot(X.t[ok],g); print("long " if side>0 else "short",ok.sum(),"rows; wins",round(y[ok].mean(),3),"log loss base",round(ll(y,a)[ok].mean(),5),"with weather",round(ll(y,b)[ok].mean(),5),"gain",round(m,5),(round(lo,5),round(hi,5)),"p",p)
    r=(X.wf1-X.lv1)[ok]; q=pd.qcut(r,5,labels=False); print("   forecast against today's volatility, calmest to wildest fifth: win",y[ok].astype(float) is None or [round(y[ok][q==i].mean(),3) for i in range(5)],"ret %",[round(100*ret[ok][q==i].mean(),2) for i in range(5)])
